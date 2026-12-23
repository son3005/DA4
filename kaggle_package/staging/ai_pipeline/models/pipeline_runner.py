"""
GLPO New Pipeline Runner (End-to-End Orchestrator)
===================================================
Thư mục: ai_pipeline/models/pipeline_runner.py

Chức năng:
    Orchestrator nối toàn bộ 5 bước của kiến trúc mới:
        Bước 1: Dựng đồ thị HeteroData 4 loại nút (Task, Resource, Shift, Project)
        Bước 2: Tải/Huấn luyện HGT Masked Autoencoder Pretrainer (Phase 0)
        Bước 3: Suy luận HGT dự đoán Duration Factor, Expected Delay, Uncertainty Sigma
        Bước 4: Chạy mô phỏng Monte Carlo CPM (Tùy chọn số vòng 1000/5000/10000)
        Bước 5: Lập lịch tối ưu CP-SAT xuất tập phương án Pareto Frontier
"""

import os
import sys
import json
import torch
import argparse
import pandas as pd
from typing import Dict, List, Tuple, Any, Optional

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# Path resolution
script_dir = os.path.dirname(os.path.abspath(__file__))
cand = os.path.abspath(os.path.join(script_dir, "..", ".."))

if os.path.exists(os.path.join("/app", "checkpoints")) or os.path.exists(os.path.join("/app", "ai_pipeline")):
    project_root = "/app"
elif os.path.exists(os.path.join(cand, "ai_pipeline")) and cand != "/":
    project_root = cand
elif os.path.exists(os.path.join(os.getcwd(), "ai_pipeline")):
    project_root = os.getcwd()
else:
    project_root = os.getcwd()

if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ai_pipeline.models.hetero_graph_builder import HeteroGraphBuilder
from ai_pipeline.models.hgt_model import HGTTaskPredictor
from ai_pipeline.models.pretrainer import HGTPretrainer
from ai_pipeline.models.monte_carlo_cpm import MonteCarloCPMEngine
from ai_pipeline.models.cpsat_pareto_solver import CPSATParetoSolver
from ai_pipeline.models.config import PipelineConfig


def resolve_data_root(project_root: str, data_dir: Optional[str] = None) -> str:
    """
    Xác định thư mục dữ liệu dự án (mỗi dự án là một thư mục con).

    Thứ tự ưu tiên:
      1. ``data_dir`` nếu được truyền vào
      2. ``ai_pipeline/data/processed_v2`` (Dataset v2 — Phase R5)
      3. ``ai_pipeline/data/processed`` (v1, tương thích ngược)
      4. trả về đường dẫn processed_v2 (để thông báo lỗi rõ ràng nếu chưa có dữ liệu)
    """
    if data_dir:
        return data_dir
    for name in ('processed_v2', 'processed'):
        cand = os.path.join(project_root, 'ai_pipeline', 'data', name)
        if os.path.isdir(cand):
            return cand
    return os.path.join(project_root, 'ai_pipeline', 'data', 'processed_v2')


def get_lopo_normalization_params(
    project_id: str,
    project_root: str,
    data_dir: Optional[str] = None,
) -> Tuple[float, float]:
    """
    Mean/std của ``duration_factor`` trên các dự án KHÁC ``project_id`` (LOPO).

    SỬA (Phase R5): bản cũ chỉ đọc 5 dự án cố định trong ``processed/`` (v1) và trả về
    hằng số fallback (1.1272, 0.0768) — sai khi chạy trên Dataset v2, nơi nhãn là
    single-draw với sd ≈ 0.0755. Nay:
      - đọc từ ``resolve_data_root`` (auto: processed_v2 nếu có)
      - dùng TẤT CẢ dự án khác ``project_id`` thay vì danh sách cứng
      - fallback (1.0, 0.075) có cảnh báo, không còn số cứng không giải thích
    """
    root = resolve_data_root(project_root, data_dir)
    pids = []
    if os.path.isdir(root):
        pids = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))
    others = [p for p in pids if p != project_id] or pids

    dfacs = []
    for p in others:
        labels_path = os.path.join(root, p, 'labels.csv')
        if os.path.exists(labels_path):
            try:
                df = pd.read_csv(labels_path)
                if 'duration_factor' in df.columns:
                    dfacs.extend(df['duration_factor'].dropna().tolist())
            except Exception:
                pass
    if not dfacs:
        print(f"[WARN] Không đọc được duration_factor trong '{root}' — dùng fallback (1.0, 0.075).")
        return 1.0, 0.075
    import numpy as np
    return float(np.mean(dfacs)), float(np.std(dfacs)) + 1e-6


class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        import numpy as np
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, (np.integer, np.int64, np.int32)):
            return int(obj)
        if isinstance(obj, (np.floating, np.float64, np.float32)):
            return float(obj)
        return super().default(obj)


def run_new_pipeline(
    project_id: str = "C2011-07",
    mc_iterations: Optional[int] = None,
    pareto_sort_by: str = "makespan_hours",
    pareto_count: Optional[int] = None,
    target_deadline: Optional[str] = None,
    penalty_per_day: float = 0.0,
    bonus_per_day: float = 0.0,
    output_json: Optional[str] = None,
    config: Optional[PipelineConfig] = None,
    data_dir: Optional[str] = None
) -> Dict[str, Any]:
    """
    Chạy quy trình pipeline hoàn chỉnh từ đầu đến cuối (End-to-End).

    Quy trình 5 bước:
        - Bước 1: Dựng đồ thị đa hình HeteroGraph từ dữ liệu CSV.
        - Bước 2: Khởi tạo/Tải HGT Pretrainer (nếu chưa có sẽ tự động train).
        - Bước 3: Đưa đồ thị qua mô hình HGT để lấy dự báo (Duration Factor, Delay, B bottleneck attention).
        - Bước 4: Chạy mô phỏng Monte Carlo CPM (xác suất rủi ro Delay).
        - Bước 5: Đưa vào CP-SAT Solver để tối ưu hóa đa mục tiêu (Makespan, Cost, Risk) -> Tìm mảng Pareto.

    Args:
        project_id (str): Mã dự án.
        mc_iterations (Optional[int]): Số vòng lặp Monte Carlo CPM (lấy từ config nếu None).
        pareto_sort_by (str): Tiêu chí sắp xếp danh sách kết quả.
        pareto_count (Optional[int]): Số lượng phương án Pareto cần xuất ra (lấy từ config nếu None).
        target_deadline (Optional[float]): Mốc thời gian (giờ) yêu cầu hoàn thành.
        penalty_per_day (float): Mức phạt trễ hạn.
        bonus_per_day (float): Tiền thưởng sớm.
        output_json (Optional[str]): Đường dẫn lưu file kết quả.
        config (Optional[PipelineConfig]): Cấu hình siêu tham số tập trung của Pipeline.

    Returns:
        Dict[str, Any]: Object JSON chứa kết quả Pipeline (kịch bản tối ưu, các chỉ số rủi ro, log Monte Carlo).
    """
    config = config or PipelineConfig.default()
    mc_iterations = mc_iterations if mc_iterations is not None else config.solver.mc_simulations
    pareto_count = pareto_count if pareto_count is not None else config.solver.pareto_target_count

    print("================================================================================")
    print(f"[START] KHOI DONG HE THONG PIPELINE MOI (AI + OR + MC-CPM) CHO DU AN: {project_id}")
    print("================================================================================")
    
    # SỬA (R5): thư mục dữ liệu lấy từ data_dir / auto-detect processed_v2 -> processed,
    # thay vì luôn trỏ vào 'processed' (v1).
    data_root = resolve_data_root(project_root, data_dir)
    cands = [
        os.path.join(data_root, project_id),
        os.path.join(project_root, 'ai_pipeline', 'data', 'production', project_id),
        os.path.join('/', 'ai_pipeline', 'data', 'processed_v2', project_id),
        os.path.join('/', 'ai_pipeline', 'data', 'processed', project_id),
        os.path.join('/', 'ai_pipeline', 'data', 'production', project_id),
    ]
    project_dir = None
    for cand in cands:
        if os.path.exists(cand):
            project_dir = cand
            break
    if not project_dir:
        project_dir = cands[0]

    if not os.path.exists(project_dir):
        raise FileNotFoundError(f"Thư mục dự án không tồn tại: {project_dir}")

    # 1. Dựng Đồ thị HeteroData 3 loại nút tinh gọn
    print("\n[BUOC 1] Dung Do thi HeteroData (3 Node Types: task, resource, shift)...")
    # SỬA LỖI A-2: dựng đồ thị với đặc trưng THÔ; việc chuẩn hoá sẽ dùng đúng thống kê
    # của tập train đã lưu trong checkpoint (thay vì z-score theo dự án đang suy luận).
    builder = HeteroGraphBuilder(project_dir, standardize_features=False)
    hetero_data = builder.build()
    print(f"   * Da tao do thi nut task: {hetero_data['task'].x.size(0)} nut, "
          f"tai nguyen: {hetero_data['resource'].x.size(0)} nut, "
          f"ca thi cong: {hetero_data['shift'].x.size(0)} nut")

    # 2. Khởi tạo mô hình HGT & Tải trọng số Fold 1 (Mô hình tối ưu duy nhất cho toàn bộ hệ thống)
    model = HGTTaskPredictor({
        'task': hetero_data['task'].x.size(1),
        'resource': hetero_data['resource'].x.size(1),
        'shift': hetero_data['shift'].x.size(1)
    }, config=config.model)
    
    # Trọng số chính thức v5 nằm tại `ai_pipeline/checkpoints/hgt/` (21 feature, 87 dự án).
    # Bản v3 cũ đã chuyển sang `ai_pipeline/checkpoints/hgt_v3_legacy/` (18 feature, không tương thích).
    # `hgt_best_overall_model.pt` chọn theo val (delta MAE), seed 42, 10 fold. Checkpoint chứa:
    # model_state, norm_stats, feature_mean/std, config, epoch, selection.
    # `hgt/` là bản legacy v3 (18 feature) — KHÔNG nạp được với pipeline v5.
    target_filenames = ["hgt_best_overall_model.pt", "hgt_best_model_fold3.pt", "hgt_best_model_fold1.pt"]

    # Số chiều feature thực tế của đồ thị hiện tại (v5 = 21, v3 = 18)
    expected_task_dim = int(hetero_data['task'].x.size(1))

    search_dirs = [
        os.path.join(project_root, "ai_pipeline", "checkpoints", "hgt"),              # chính thức v5 (21 feature)
        os.path.join(project_root, "ai_pipeline", "checkpoints", "hgt_v3_legacy"),    # legacy v3 (18 feature)
        os.path.join(project_root, "benchmark_full_results", "checkpoints"),          # legacy
        os.path.join(project_root, "checkpoints", "hgt"),
        os.path.join(project_root, "ai_pipeline", "models", "moi", "checkpoints"),
        os.path.join(project_root, "ai_pipeline", "checkpoints"),
        os.path.join(project_root, "checkpoints"),
        os.path.join(os.getcwd(), "checkpoints", "hgt"),
        os.path.join(os.getcwd(), "checkpoints"),
    ]

    loaded_fine_tuned = False
    loaded_norm_stats = {}
    loaded_feature_stats = None
    for fname in target_filenames:
        if loaded_fine_tuned:
            break
        for sdir in search_dirs:
            p = os.path.join(sdir, fname)
            if not os.path.exists(p):
                continue
            print(f"   * [AI Loader] Tim thay checkpoint: {p}")
            try:
                try:
                    raw_ckpt = torch.load(p, map_location='cpu', weights_only=False)
                except TypeError:
                    raw_ckpt = torch.load(p, map_location='cpu')

                if isinstance(raw_ckpt, dict) and 'model_state' in raw_ckpt:
                    # Bỏ qua checkpoint khác số chiều feature (v3:18 vs v5:21)
                    _fm = raw_ckpt.get('feature_mean')
                    _fdim = int(_fm.shape[-1]) if _fm is not None and hasattr(_fm, 'shape') else None
                    if _fdim is not None and _fdim != expected_task_dim:
                        print(f"   * [AI Loader] Bo qua {os.path.basename(p)}: "
                              f"feature {_fdim}d != graph {expected_task_dim}d")
                        continue

                    state_dict = raw_ckpt['model_state']
                    loaded_norm_stats = raw_ckpt.get('norm_stats', {}) or {
                        k: raw_ckpt[k] for k in
                        ('mean_dfac', 'std_dfac', 'mean_delay', 'std_delay',
                         'mean_sigma', 'std_sigma') if k in raw_ckpt
                    }
                    fmean = raw_ckpt.get('feature_mean')
                    fstd = raw_ckpt.get('feature_std')
                    if fmean is not None and fstd is not None:
                        loaded_feature_stats = (fmean, fstd)

                    # Dựng lại model theo đúng config lưu trong checkpoint (hidden/heads/layers).
                    # Checkpoint lưu config dạng dict (json) hoặc object tuỳ phiên bản.
                    _ckpt_cfg = raw_ckpt.get('config')
                    _model_cfg = None
                    if _ckpt_cfg is not None and hasattr(_ckpt_cfg, 'model'):
                        _model_cfg = _ckpt_cfg.model
                    elif isinstance(_ckpt_cfg, dict) and 'model' in _ckpt_cfg:
                        from ai_pipeline.models.config import HGTModelConfig
                        _m = _ckpt_cfg['model']
                        _model_cfg = HGTModelConfig(**_m) if isinstance(_m, dict) else _m
                    if _model_cfg is not None:
                        config.model = _model_cfg
                        model = HGTTaskPredictor(
                            {
                                'task': expected_task_dim,
                                'resource': hetero_data['resource'].x.size(1),
                                'shift': hetero_data['shift'].x.size(1),
                            },
                            config=config.model,
                        )
                else:
                    state_dict = raw_ckpt

                model.load_state_dict(state_dict)
                model.eval()
                loaded_fine_tuned = True
                break
            except Exception as e:
                print(f"   * [AI Loader] Loi khi tai file {p}: {e}")

    if not loaded_fine_tuned:
        print(f"   * [AI Loader] [WARN] Khong tim thay/khong the nap weight Fine-tuned cho {project_id}. Tu dong chay fallback Pretrain/Load...")
        ckpt_dir = os.path.join(project_root, "ai_pipeline", "checkpoints", "hgt")
        pretrainer = HGTPretrainer(model, checkpoint_dir=ckpt_dir)
        pretrainer.train_or_load(hetero_data, epochs=20)

    # SỬA LỖI A-2: chuẩn hoá đặc trưng bằng ĐÚNG thống kê của tập train đã lưu.
    if loaded_feature_stats is not None:
        hetero_data['task'].x = builder.normalizer.standardize(
            hetero_data['task'].x_raw, loaded_feature_stats)
        print("   * [AI Normalization] Da chuan hoa dac trung bang thong ke tap train tu checkpoint.")
    else:
        print("   * [AI Normalization] [WARN] Checkpoint khong chua thong ke dac trung; "
              "dac trung giu nguyen trang thai tho. Nen huan luyen lai voi ban da sua loi A-2.")

    # 3. Suy luận dự báo AI
    with torch.no_grad():
        preds = model(hetero_data.x_dict, hetero_data.edge_index_dict,
                      getattr(hetero_data, "edge_attr_dict", None))

    # SỬA LỖI A-3: decode_predictions nay tự giải chuẩn hoá cả 3 head theo norm_stats,
    # nên KHÔNG giải chuẩn hoá thủ công lần nữa (trước đây delay bị bỏ sót bước này).
    decoded_preds = builder.normalizer.decode_predictions(preds, norm_stats=loaded_norm_stats)
    if loaded_norm_stats and 'mean_dfac' in loaded_norm_stats and float(loaded_norm_stats.get('std_dfac', 0.0)) > 0:
        print(f"   * [AI Normalization] Dung thong so Chuan hoa tu Checkpoint: "
              f"dfac=({loaded_norm_stats['mean_dfac']:.4f},{loaded_norm_stats['std_dfac']:.4f}), "
              f"delay=({loaded_norm_stats.get('mean_delay', float('nan')):.4f},"
              f"{loaded_norm_stats.get('std_delay', float('nan')):.4f})")
    else:
        print("   * [AI Normalization] [WARN] Checkpoint thieu thong so chuan hoa nhan; "
              "gia tri delay/dfac co the sai don vi. Hay huan luyen lai.")

    ai_task_preds = {}
    for t_id, idx in builder.task_id_map.items():
        ai_task_preds[t_id] = {
            'duration_factor': float(decoded_preds['duration_factor'][idx]),
            'expected_delay': max(0.0, float(decoded_preds['expected_delay_hours'][idx])),
            'uncertainty_sigma': max(0.0, float(decoded_preds['uncertainty_sigma'][idx])),
        }
    print(f"   * AI suy luan & giai ma (Decoder) thanh cong du bao cho {len(ai_task_preds)} task.")

    ai_attention_scores = {}
    if 'resource_embeddings' in preds and preds['resource_embeddings'] is not None:
        import torch.nn.functional as F
        task_emb = preds['task_embeddings']
        res_emb = preds['resource_embeddings']
        
        # Tính toán ma trận Cosine Similarity [num_tasks, num_resources]
        task_norm = F.normalize(task_emb, p=2, dim=1)
        res_norm = F.normalize(res_emb, p=2, dim=1)
        sim_matrix = torch.matmul(task_norm, res_norm.t()) # [N_task, N_res]
        
        res_id_map = {idx: r_id for r_id, idx in builder.resource_id_map.items()}
        for t_id, t_idx in builder.task_id_map.items():
            ai_attention_scores[t_id] = {}
            for r_idx, r_id in res_id_map.items():
                ai_attention_scores[t_id][r_id] = float(sim_matrix[t_idx, r_idx])

    # 4. Mô phỏng Monte Carlo CPM dựa trên Lịch Agenda
    print(f"\n[BUOC 4] Mo phong Monte Carlo CPM voi {mc_iterations:,} vong chay...")
    from ai_pipeline.models.utils.data_loader import load_project_data
    tasks_df, logic_df, res_df, task_res_df, info_df, project_type, weekly_schedule, holidays_list = load_project_data(project_dir)

    tasks = tasks_df.to_dict(orient='records')
    for t in tasks:
        t['id'] = str(t.get('task_id', t.get('id', '')))
        # Solver/MC dùng 'duration' dạng số giờ; dataset v5 lưu 'duration' là chuỗi gốc
        try:
            dur_h = float(t.get('duration_hours', 0.0) or 0.0)
        except (TypeError, ValueError):
            dur_h = 0.0
        if dur_h <= 0:
            try:
                dur_h = float(t.get('planned_duration', 8.0) or 8.0)
            except (TypeError, ValueError):
                dur_h = 8.0
        t['duration'] = dur_h
        t['planned_duration'] = dur_h
        t['duration_hours'] = dur_h

    dependencies = []
    for _, row in logic_df.iterrows():
        src = str(row['predecessor_id'])
        tgt = str(row['successor_id'])
        lag = float(row.get('lag_hours', 0.0))
        attr = {'lag_hours': lag, 'dependency_type': str(row.get('dependency_type', 'FS'))}
        dependencies.append((src, tgt, attr))

    mc_engine = MonteCarloCPMEngine(
        tasks,
        dependencies,
        calendar_engine=builder.calendar_engine,
        sigma_is_hours=config.solver.sigma_is_hours
    )
    mc_results = mc_engine.run_simulation(num_iterations=mc_iterations, ai_preds=ai_task_preds)

    print(f"   * Ky vong thoi gian du an (Mean Makespan): {mc_results['makespan_mean']:.2f} gio")
    print(f"   * Moc rui ro P50: {mc_results['p50']:.2f}h | P80: {mc_results['p80']:.2f}h | P95: {mc_results['p95']:.2f}h")

    # 5. Lập lịch tối ưu CP-SAT Pareto
    print("\n[BUOC 5] Lap lich toi uu CP-SAT Pareto (5-Tier Constraints)...")
    capacities = {}
    resources_dict = {}
    for _, r in res_df.iterrows():
        r_id = str(r.get('resource_id', r.get('ID', ''))).strip()
        r_name = str(r.get('resource_name', r.get('name', r_id))).strip()
        cap = float(r.get('capacity', r.get('max_availability', 1.0)) or 1.0)
        capacities[r_id] = cap
        capacities[r_name] = cap
        
        r_dict = r.to_dict()
        r_dict['ID'] = r_id
        r_dict['name'] = r_name
        r_dict['unit_cost'] = float(r.get('unit_cost', r.get('cost_unit', 0.0)) or 0.0)
        r_dict['max_availability'] = cap
        r_dict['type'] = 'Human' if float(r.get('is_human', 1.0)) > 0.5 or str(r.get('type', '')).lower() == 'human' else 'Machine'
        r_dict['overtime_multi'] = float(r.get('ot_multi', r.get('overtime_multi', 1.5)))
        r_dict['max_overtime_per_day'] = float(r.get('max_ot_day', r.get('max_overtime_per_day', 4.0 if r_dict['type'] == 'Human' else 16.0)))
        
        resources_dict[r_id] = r_dict
        resources_dict[r_name] = r_dict

    task_resource_reqs = {}
    task_labor_rates = {}
    for _, tr in task_res_df.iterrows():
        t_id = str(tr['task_id'])
        r_id = str(tr['resource_id'])
        qty = float(tr.get('request_quantity', 1.0))
        
        r_info = resources_dict.get(r_id, {})
        u_cost = float(r_info.get('unit_cost', 0.0))
        
        task_resource_reqs[(t_id, r_id)] = qty
        task_labor_rates[t_id] = task_labor_rates.get(t_id, 0.0) + (qty * u_cost)

    solver = CPSATParetoSolver(
        tasks,
        dependencies,
        resource_capacities=capacities,
        task_resource_requirements=task_resource_reqs,
        resources_dict=resources_dict,
        criticality_index=mc_results['criticality_index'],
        ai_task_preds=ai_task_preds,
        task_labor_rates=task_labor_rates,
        mc_samples=mc_results.get('samples') if mc_results.get('samples') is not None else mc_results.get('makespan_samples'),
        mc_iterations=mc_iterations,
        target_deadline=target_deadline,
        penalty_per_day=penalty_per_day,
        bonus_per_day=bonus_per_day,
        calendar_engine=builder.calendar_engine,
        ai_attention_scores=ai_attention_scores,
        config=config.solver
    )
    pareto_options = solver.solve(time_limit_sec=config.solver.solver_time_limit, pareto_count=pareto_count)

    # Sắp xếp kết quả Pareto theo tiêu chí người dùng chọn
    if pareto_sort_by in ['makespan_hours', 'total_cost', 'risk_score']:
        pareto_options = sorted(pareto_options, key=lambda x: x.get(pareto_sort_by, 0))

    print(f"   * Tim thay {len(pareto_options)} phuong an toi uu Pareto.")
    for idx, opt in enumerate(pareto_options, 1):
        base_c = opt.get('base_project_cost', 0.0)
        net_c = opt.get('total_cost', 0.0)
        pen_c = opt.get('penalty_cost', 0.0)
        bon_c = opt.get('bonus_amount', 0.0)
        r_pct = opt.get('risk_pct', 100.0)
        
        bonus_pen_str = ""
        if pen_c > 0:
            bonus_pen_str = f" | Phạt Trễ: +${pen_c:,.2f}"
        elif bon_c > 0:
            bonus_pen_str = f" | Thưởng Sớm: -${bon_c:,.2f}"
            
        f_dt = opt.get('finish_datetime', '')
        dt_str = f" (Đến ngày: {f_dt})" if f_dt else ""
        print(f"     [{idx}] {opt['option_name']} -> Thời gian: {opt['makespan_hours']}h{dt_str} | "
              f"Chi phí Gốc: ${base_c:,.2f}{bonus_pen_str} => Chi phí Ròng: ${net_c:,.2f} | Rủi ro Trễ: {r_pct}%")

    final_output = {
        'project_id': project_id,
        'ai_predictions': ai_task_preds,
        'monte_carlo_cpm': mc_results,
        'pareto_options': pareto_options
    }

    if output_json:
        os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
        with open(output_json, 'w', encoding='utf-8') as f:
            json.dump(final_output, f, indent=2, ensure_ascii=False, cls=NumpyEncoder)
        print(f"\n[OUTPUT] Da luu ket qua dau ra JSON tai: {output_json}")

    print("\n[DONE] PIPELINE MOI HOAN THANH XUAT SAC!")
    return final_output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="GLPO New Hybrid Pipeline Orchestrator")
    parser.add_argument("--project_id", type=str, default="C2011-07", help="Mã dự án (ví dụ C2011-07)")
    parser.add_argument("--mc_iterations", type=int, default=10000, help="Số vòng mô phỏng Monte Carlo (1000, 5000, 10000)")
    parser.add_argument("--pareto_count", type=int, default=5, help="Số lượng phương án Pareto xuất ra (ví dụ 3, 5, 10)")
    parser.add_argument("--overtime_multiplier", type=float, default=1.5, help="Hệ số lương nhân công tăng ca (ví dụ 1.5, 2.0, 1.25)")
    parser.add_argument("--target_deadline", type=str, default=None, help="Hạn chót mới người quản lý muốn AI ép dự án hoàn thành theo chuẩn Datetime String (ví dụ: '2010-06-30 17:00:00')")
    parser.add_argument("--penalty_per_day", type=float, default=0.0, help="Tiền phạt trễ hợp đồng ($/ngày)")
    parser.add_argument("--bonus_per_day", type=float, default=0.0, help="Tiền thưởng hoàn thành sớm ($/ngày)")
    parser.add_argument("--pareto_sort", type=str, default="makespan_hours", choices=["makespan_hours", "total_cost", "risk_score"], help="Tiêu chí sắp xếp tập Pareto")
    parser.add_argument("--output_json", type=str, default=None, help="Đường dẫn lưu file JSON đầu ra")
    parser.add_argument("--data_dir", type=str, default=None,
                        help="Thư mục chứa các dự án (mặc định: auto — processed_v2 nếu có, ngược lại processed)")

    args = parser.parse_args()
    run_new_pipeline(
        project_id=args.project_id,
        mc_iterations=args.mc_iterations,
        pareto_sort_by=args.pareto_sort,
        pareto_count=args.pareto_count,
        target_deadline=args.target_deadline,
        penalty_per_day=args.penalty_per_day,
        bonus_per_day=args.bonus_per_day,
        output_json=args.output_json,
        data_dir=args.data_dir
    )
