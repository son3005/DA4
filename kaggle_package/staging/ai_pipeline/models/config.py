"""
Centralized Hyperparameter Configuration Module
===============================================
Thư mục: ai_pipeline/models/config.py

Chức năng:
    Quản lý tập trung toàn bộ các nhóm siêu tham số của hệ thống AI Pipeline và Tối ưu hóa:
        1. MultiTaskLossConfig: Trọng số hàm mất mát đa nhiệm (dfac, delay, sigma).
        2. HGTModelConfig: Kiến trúc mạng Heterogeneous Graph Transformer.
        3. PretrainConfig: Giai đoạn 0 - Tiền huấn luyện tự giám sát (GraphMAE).
        4. FinetuneConfig: Giai đoạn 1 - Huấn luyện có giám sát 5-Fold.
        5. SolverConfig: Bộ giải lập lịch CP-SAT và mô phỏng Monte Carlo.
        6. EvalConfig: Ngưỡng ràng buộc vật lý và tiêu chí đánh giá mô hình.
        7. PipelineConfig: Lớp bao đóng tích hợp toàn bộ các nhóm trên, hỗ trợ
           xuất/nhập JSON và các cấu hình dựng sẵn (default, fast_experiment, risk_averse).

Lưu ý:
    Các ràng buộc vận hành về tăng ca (max_ot_day, ot_multi) thuộc về dữ liệu thực tế
    của từng nguồn tài nguyên (resources.csv), không nằm trong danh mục siêu tham số này.
"""

import os
import json
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, Optional


@dataclass
class MultiTaskLossConfig:
    """Cấu hình trọng số và cơ chế hàm mất mát đa nhiệm (Hiệu chỉnh cân bằng)."""
    lambda_dfac: float = 1.0                # Trọng số loss của duration factor
    lambda_delay: float = 1.0               # Đưa về 1.0 cân bằng chuẩn (tránh làm phồng Val Loss và méo gradient)
    lambda_sigma: float = 0.5               # Trọng số loss của độ bất định uncertainty sigma
    asymmetric_delay_weight: float = 2.0    # Tăng lên 2.0 để phạt nặng việc đánh giá thấp độ trễ (Overestimate tốt hơn Underestimate)
    delayed_task_boost: float = 1.0         # Chuyển về 1.0 vì Hurdle Model đã tự cô lập nhánh trễ, không cần khuyếch đại bù đắp (tránh Double Dipping)
    use_homoscedastic: bool = False         # WAVE 2 FIX: MẶC ĐỊNH TẮT.
    # Cân bằng đóng góp giữa dự án lớn/nhỏ (PROJECT_SCALE_POLICY §5):
    #   w_i = 1 / (n_tasks_cua_du_an ** project_balance_power), chuẩn hoá mean=1 trong batch.
    project_balance: bool = True
    project_balance_power: float = 0.5
    # LÝ DO TẮT (đo được trên log Kaggle, fold 2):
    #   Kendall: L = 0.5*exp(-s)*l + 0.5*s  với s = log(sigma^2) HỌC ĐƯỢC.
    #   Cực tiểu theo s cho s* = log(l) => L* = 0.5 + 0.5*log(l).
    #   Nhãn đã z-score nên l < 1 thường xuyên => log(l) < 0 => LOSS ÂM. Không phải lỗi,
    #   mà là hệ quả của việc z-score hoá nhãn.
    #   Tệ hơn: s được fit trên TRAIN rồi ĐÓNG BĂNG khi validate. Khi mô hình học vẹt,
    #   sigma^2_train co lại bằng đúng sai số train (rất nhỏ), nên sai số val chia cho nó
    #   sẽ bùng nổ => val loss kẹt ~1.1 trong khi train loss về -1.3. Hai đường cong KHÔNG
    #   còn so sánh được, và vì early stopping chọn theo val loss nên nó chọn theo một đại
    #   lượng hỗn tạp. Hệ quả quan sát được: Val MAPE đóng băng 3.17-3.32% suốt 60 epoch.
    #   Đặt lại True (hoặc cờ --homoscedastic) chỉ để chạy nhánh đối chứng.
    # LƯU Ý: mô hình ĐÃ có head uncertainty_sigma học từ nhãn, nên log_var ở đây là
    # ĐẾM TRÙNG cơ chế đo độ bất định.


@dataclass
class HGTModelConfig:
    """Cấu hình kiến trúc mạng Heterogeneous Graph Transformer (HGT)."""
    hidden_dim: int = 64            # Số chiều biểu diễn vector ẩn của các nút
    num_heads: int = 4              # Số đầu Attention trong HGTConv
    num_layers: int = 2             # Số tầng truyền tin nhắn đồ thị dị thể
    use_dag_residual: bool = True   # Bật nhánh thặng dư bảo toàn luồng thời gian topo DAG
    dropout_proj: float = 0.20      # Dropout ở tầng biến đổi tuyến tính đầu vào
    dropout_fusion: float = 0.25    # Dropout ở tầng gom ngữ cảnh toàn cục (Hybrid Readout)
    dropout_dfac: float = 0.25      # Dropout nhánh dự đoán Duration Factor
    dropout_delay: float = 0.30     # Dropout nhánh dự đoán Expected Delay (tăng cường chống overfit)
    dropout_sigma: float = 0.25     # Dropout nhánh dự đoán Uncertainty Sigma
    # --- SỬA LỖI A-5: không gian đầu ra của head sigma ---
    # Đầu ra của mọi head nay được huấn luyện trong không gian z-score CÓ DẤU
    # (mean 0, std 1), nên không được bọc Softplus (Softplus ép dương và chặn
    # không cho mô hình biểu diễn các giá trị dưới trung bình của tập train).
    # Giá trị vật lý được khôi phục ở inference: expm1(z * std_sigma + mean_sigma).
    sigma_head_positive: bool = False


@dataclass
class PretrainConfig:
    """Cấu hình Giai đoạn 0: Tiền huấn luyện tự giám sát (GraphMAE)."""
    pretrain_epochs: int = 80       # Số epoch tối đa tiền huấn luyện
    pretrain_lr: float = 0.001      # Tốc độ học (Learning Rate) ban đầu
    mask_rate: float = 0.25         # Tỷ lệ che giấu đặc trưng nút task (25%)
    dropedge_rate: float = 0.15     # Tỷ lệ xóa ngẫu nhiên các cạnh phi-DAG
    feature_noise_std: float = 0.015# Độ lệch chuẩn nhiễu Gaussian tăng cường dữ liệu nút task
    cos_sim_weight: float = 0.40    # Trọng số kết hợp Cosine Similarity (40%) và MSE (60%)
    pretrain_patience: int = 20     # Số epoch kiên nhẫn kiểm tra dừng sớm
    # --- SỬA LỖI A-4: phạm vi dữ liệu tiền huấn luyện ---
    # "foldwise": mỗi fold tiền huấn luyện CHỈ trên các dự án inner-train của fold đó.
    #             Đây là chế độ đúng để bảo đảm tuyên bố zero-leakage.
    # "global"  : tiền huấn luyện một lần trên toàn bộ 88 dự án (chế độ CŨ, có rò rỉ
    #             xuyên fold vì dự án test của Phase 1 cũng tham gia Phase 0).
    pretrain_scope: str = "foldwise"
    pretrain_val_ratio: float = 0.15  # Tỷ lệ dự án tách ra làm validation trong Phase 0


@dataclass
class FinetuneConfig:
    """Cấu hình Giai đoạn 1: Huấn luyện có giám sát 5-Fold."""
    finetune_epochs: int = 50       # Số epoch tối đa mỗi fold
    finetune_lr: float = 0.0003     # Tốc độ học cơ sở (hạ nhẹ từ 0.0005 để gradient bước êm, chống drift)
    weight_decay: float = 0.005     # Hệ số suy giảm trọng số L2 (tăng 5x để ghìm trọng số delay head)
    warmup_pct: float = 0.15        # Tỷ lệ bước khởi động làm ấm learning rate (15%)
    grad_clip: float = 1.0          # Ngưỡng cắt gradient tối đa
    patience: int = 10              # Số epoch chờ dừng sớm (Early Stopping)
    min_epochs: int = 15            # Số epoch tối thiểu chạy trước khi kiểm tra dừng sớm
    n_splits: int = 10              # Số Fold chia dự án kiểm định chéo (10-Fold CV)
    seed: int = 42                  # Hạt giống ngẫu nhiên đảm bảo tính tái lập
    # --- SỬA LỖI A-1: chiến lược LP-FT (Linear Probe -> Fine-Tune) ---
    # Chế độ CŨ đóng băng backbone VĨNH VIỄN, khiến toàn bộ tầng HGT / DAG residual
    # / projection không bao giờ được cập nhật -> mô hình chỉ học được một hàm của
    # biểu diễn đóng băng. Nay tách thành 2 pha:
    #   Pha LP : đóng băng backbone, chỉ huấn luyện các head (số epoch = lp_epochs).
    #   Pha FT : mở băng toàn bộ mạng với LR nhỏ hơn (backbone_lr_scale).
    lp_epochs: int = 10             # Số epoch Linear Probing trước khi mở băng
    backbone_lr_scale: float = 0.1  # LR của backbone ở pha FT = finetune_lr * scale
    freeze_backbone: bool = False   # True = giữ nguyên hành vi CŨ (đóng băng vĩnh viễn)
    # --- WAVE 2C FIX: chọn checkpoint theo MỤC TIÊU CÓ TÍN HIỆU ---
    # Lần chạy 10 fold đầy đủ cho thấy alpha (duration_factor) suy biến: R2 = -0.069, tức
    # DƯỚI sàn bộ dự đoán hằng số, trong khi delta (delay) đạt Spearman trong dự án
    # 0.600 +- 0.125 và Skill +0.196. Chọn checkpoint theo MAPE của alpha vì thế là chọn
    # theo một mục tiêu không có tín hiệu — và nó khiến hầu hết fold dừng ngay ở epoch 16.
    #   "delta" = MAE trễ (giờ) trên val  <- MẶC ĐỊNH, khuyến nghị
    #   "mape"  = MAPE của duration_factor (alpha, suy biến)
    #   "loss"  = val loss (hành vi cũ nhất)
    selection_metric: str = "delta"
    # --- WAVE 2B FIX: ngưỡng cải thiện tối thiểu cho early stopping ---
    # Vấn đề: metric val gần như PHẲNG, nên "không cải thiện sau patience vòng" có thể kích
    # hoạt vì NHIỄU chứ không phải vì thoái hoá thật. Nay chỉ tính là "cải thiện" khi điểm
    # giảm NHIỀU HƠN min_delta. None = tự chọn theo selection_metric:
    #   0.05 cho "mape" (điểm phần trăm), 0.1 cho "delta" (giờ), 1e-4 cho "loss".
    # Đặt 0.0 = hành vi cũ (dừng theo mọi nhích nhỏ).
    min_delta: float = None


@dataclass
class SolverConfig:
    """Cấu hình bộ giải toán lập lịch CP-SAT và mô phỏng Monte Carlo."""
    mc_simulations: int = 500       # Số kịch bản mô phỏng bất định Monte Carlo
    solver_time_limit: float = 15.0 # Thời gian giới hạn tối đa (giây) cho mỗi lần gọi solver CP-SAT
    solver_workers: int = 8         # Số luồng CPU tính toán song song
    pareto_target_count: int = 15   # Số phương án Pareto xuất ra (UI gợi ý ~15)
    addres_efficiency: float = 0.7    # Hiệu quả 1 người/máy thêm (dùng chung toàn hệ thống)
    crash_penalty_per_hour: float = 0.0  # Phí phạt mỗi giờ tăng ca/ép tiến độ (đơn vị tiền/giờ)
    crash_penalty_per_task: float = 0.0  # Phí cố định mỗi task bị nén (mode != Normal)
    # --- Chính sách tiền tăng ca (khai báo tập trung) ---
    ot_max_hours_per_day: float = 4.0   # trần tăng ca an toàn mỗi ngày
    ot_tier1_max_hours: float = 2.0     # <= 2h/ngày
    ot_tier1_multiplier: float = 1.25   # phụ trội 25%
    ot_tier2_max_hours: float = 4.0     # 2h - 4h/ngày
    ot_tier2_multiplier: float = 1.50   # phụ trội 50%
    ot_tier3_multiplier: float = 2.00   # > 4h/ngày (nếu trần cho phép)
    ot_weekend_multiplier: float = 1.50
    ot_holiday_multiplier: float = 2.00

    # --- Chính sách Agenda ---
    # Normal chỉ được chạy trong ca/ngày làm việc. Nếu buộc phải dời sang ngày nghỉ:
    #   shift    = dời sang ngày làm việc kế tiếp (mặc định, an toàn)
    #   overtime = cho phép làm ngày nghỉ nhưng tính OT (weekend/holiday multiplier)
    #   forbid   = không cho phép, loại phương án
    offday_policy: str = "shift"
    allow_weekend_work: bool = False
    allow_holiday_work: bool = False
    overhead_cost_per_hour: float = 0.0  # Chi phí gián tiếp mỗi giờ dự án kéo dài (site/equipment overhead)
    crash_mode: str = "both"            # both | overtime | add_resource
    # --- SỬA LỖI A-7: đơn vị của uncertainty_sigma ---
    # Nhãn `uncertainty_sigma` trong labels.csv là ĐỘ LỆCH CHUẨN CỦA ĐỘ TRỄ, đơn vị GIỜ
    # (xem scripts/reproduce_ground_truth_targets.py: sigma_i = std(delay_sim) + 1e-4).
    # Bản CŨ của MonteCarloCPMEngine lại dùng nó như một tỷ lệ không thứ nguyên
    # (a = m*(1-2*sigma), b = m*(1+3*sigma)), khiến với sigma ~ 4.4h thì a luôn bị kẹp
    # về 0.5 và b phình lên ~14x giá trị trung bình -> phân phối Beta-PERT méo hoàn toàn.
    # True  = sigma tính bằng GIỜ (khớp định nghĩa nhãn) -> a = m - 2*sigma, b = m + 3*sigma.
    # False = sigma là tỷ lệ không thứ nguyên (hành vi CŨ).
    sigma_is_hours: bool = True
    # Ngưỡng Criticality Index dùng để cắt tỉa không gian chế độ thi công.
    ci_pruning_threshold: float = 0.20
    # --- PHASE R4: HÀM MỤC TIÊU TUYẾN TÍNH USD / CENT (THAY THẾ HẰNG SỐ 100000) ---
    # Đơn vị đo được chỉ định tường minh trong tên biến và tài liệu:
    penalty_per_day_usd: float = 0.0          # Tiền phạt mỗi ngày trễ hạn ($/ngày)
    bonus_per_day_usd: float = 0.0            # Tiền thưởng mỗi ngày hoàn thành sớm ($/ngày)
    value_of_time_usd_per_day: Optional[float] = None  # Giá trị thời gian suy diễn ($/ngày) khi penalty=0 và bonus=0
    overhead_ratio: float = 0.15              # Tỷ lệ chi phí quản lý/overhead tính trên ngày kế hoạch (15%)
    # κ = 0.2 (chốt 06/11): với κ = 1.0, số hạng rủi ro lớn gấp 5–17 lần phạt trễ
    # (đo trên verify_objective_v2: P=50 → risk $3.800 vs penalty $706; P=1.000 → $67.563 vs $3.875),
    # khiến mục tiêu thực chất là cực tiểu Σ CI·dur chứ không phải đúng hạn.
    # 0.2 giữ rủi ro là yếu tố phụ, không lấn át deadline. Muốn tắt hẳn thì đặt 0.0.
    risk_aversion: float = 0.2                # Hệ số ngại rủi ro κ ∈ [0, 1] (0.2 = 1 ngày phơi nhiễm = 1/5 ngày trễ)
    hours_per_day: float = 8.0                # Số giờ làm việc tiêu chuẩn trong 1 ngày (mặc định nếu không có calendar)


@dataclass
class EvalConfig:
    """Cấu hình ngưỡng ràng buộc vật lý và tiêu chí đánh giá mô hình."""
    min_duration_factor: float = 0.1    # Chặn dưới vật lý của hệ số thời lượng
    min_delay_hours: float = 0.0        # Chặn dưới vật lý của độ trễ
    acc_10_threshold: float = 0.10      # Ngưỡng sai số tương đối Acc@10% cho duration factor
    acc_5h_threshold: float = 5.0       # Ngưỡng sai số tuyệt đối Acc@5h (giờ) cho expected delay
    # --- SỬA LỖI A-2: phạm vi chuẩn hoá đặc trưng đầu vào ---
    # "train_fold": z-score bằng thống kê gộp của TOÀN BỘ task thuộc tập inner-train
    #               của fold hiện tại. Đặc trưng so sánh được giữa các dự án, và không
    #               rò rỉ thống kê của dự án test.
    # "per_project": z-score bằng thống kê của chính dự án chứa task (hành vi CŨ).
    #               Phá vỡ khả năng chuyển giao xuyên dự án và rò rỉ thống kê cấp dự án.
    feature_standardization: str = "train_fold"
    # Tên hiển thị của ngưỡng delay (Acc@5h). Giữ để artifact tự mô tả đúng.
    delay_tolerance_label: str = "5h"


@dataclass
class PipelineConfig:
    """
    Lớp bao đóng cấu hình toàn diện của hệ thống AI Pipeline.
    Cho phép tùy biến linh hoạt toàn bộ siêu tham số tại một vị trí duy nhất.
    """
    loss: MultiTaskLossConfig = field(default_factory=MultiTaskLossConfig)
    model: HGTModelConfig = field(default_factory=HGTModelConfig)
    pretrain: PretrainConfig = field(default_factory=PretrainConfig)
    finetune: FinetuneConfig = field(default_factory=FinetuneConfig)
    solver: SolverConfig = field(default_factory=SolverConfig)
    evaluation: EvalConfig = field(default_factory=EvalConfig)

    def to_dict(self) -> Dict[str, Any]:
        """Chuyển đổi toàn bộ cấu hình thành dictionary lồng nhau."""
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        """Xuất chuỗi định dạng JSON."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def save_json(self, filepath: str) -> None:
        """Lưu cấu hình ra file JSON."""
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(self.to_json(indent=2))

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PipelineConfig":
        """Khởi tạo PipelineConfig từ dictionary."""
        loss_cfg = MultiTaskLossConfig(**data.get("loss", {}))
        model_cfg = HGTModelConfig(**data.get("model", {}))
        pretrain_cfg = PretrainConfig(**data.get("pretrain", {}))
        finetune_cfg = FinetuneConfig(**data.get("finetune", {}))
        solver_cfg = SolverConfig(**data.get("solver", {}))
        eval_cfg = EvalConfig(**data.get("evaluation", {}))
        return cls(
            loss=loss_cfg,
            model=model_cfg,
            pretrain=pretrain_cfg,
            finetune=finetune_cfg,
            solver=solver_cfg,
            evaluation=eval_cfg,
        )

    @classmethod
    def from_json_file(cls, filepath: str) -> "PipelineConfig":
        """Nạp cấu hình từ file JSON."""
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)

    @classmethod
    def default(cls) -> "PipelineConfig":
        """Cấu hình chuẩn tối ưu cho thực nghiệm khoa học."""
        return cls()

    @classmethod
    def fast_experiment(cls) -> "PipelineConfig":
        """Cấu hình chạy thử nghiệm nhanh (Debug / Quick verification)."""
        cfg = cls()
        cfg.pretrain.pretrain_epochs = 5
        cfg.pretrain.pretrain_patience = 5
        cfg.finetune.finetune_epochs = 5
        cfg.finetune.min_epochs = 3
        cfg.finetune.patience = 5
        cfg.finetune.n_splits = 2
        cfg.solver.mc_simulations = 50
        cfg.solver.solver_time_limit = 3.0
        return cfg

    @classmethod
    def risk_averse(cls) -> "PipelineConfig":
        """Cấu hình ưu tiên phòng ngừa rủi ro trễ tiến độ tối đa."""
        cfg = cls()
        cfg.loss.lambda_delay = 4.0
        cfg.loss.lambda_sigma = 1.0
        cfg.solver.mc_simulations = 1000
        cfg.solver.solver_time_limit = 30.0
        return cfg
