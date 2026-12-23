"""
Monte Carlo CPM Simulation Engine
=================================
Thư mục: ai_pipeline/models/monte_carlo_cpm.py

Chức năng:
    Mô phỏng xác suất tiến độ Beta-PERT kết hợp đường găng CPM.
    Hỗ trợ:
        - Tùy chỉnh linh hoạt số vòng mô phỏng (1,000 / 5,000 / 10,000 runs).
        - Đóng góp từ trọng số dự báo của AI (Duration Factor & Expected Delay & Sigma).
        - Tính toán chỉ số găng Criticality Index (CI%) cho từng task.
        - Phân tích rủi ro thời gian P50, P80, P95.
"""

import numpy as np
import networkx as nx
from typing import Dict, List, Tuple, Any, Optional


def sample_beta_pert(a: float, m: float, b: float) -> float:
    """
    Lấy mẫu giá trị từ phân phối xác suất Beta-PERT.

    Phân phối Beta-PERT là xương sống của quản trị rủi ro dự án,
    giúp mô phỏng thời lượng thi công dựa trên 3 điểm ước lượng:
    Lạc quan (Optimistic), Khả dĩ nhất (Most Likely), và Bi quan (Pessimistic).

    SỬA LỖI PERT-BOUNDS: Beta-PERT chỉ hợp lệ khi a <= m <= b. Bản CŨ không kiểm tra
    điều này, nên khi caller kẹp `a` lên một sàn (ví dụ `a = max(0.5, m - 2*sigma)`)
    mà `m < 0.5`, ta có `m < a` và tham số hình dạng trở thành ÂM:

        alpha = 1 + 4*(m - a)/(b - a)   ->  âm khi m < a - (b - a)/4

    `np.random.beta` khi đó ném `ValueError: a <= 0` và TOÀN BỘ bước Monte Carlo
    dừng lại. Lỗi này xảy ra với các công việc thời lượng rất ngắn, và vìCriticality
    Index được tính bằng chính engine này nên nó làm sập luôn nhánh cắt tỉa CP-SAT.

    Args:
        a (float): Cận dưới - Thời gian lạc quan nhất (Optimistic).
        m (float): Đỉnh phân phối - Thời gian khả dĩ nhất (Most Likely).
        b (float): Cận trên - Thời gian bi quan nhất (Pessimistic).

    Returns:
        float: Giá trị thời lượng được lấy mẫu ngẫu nhiên.
    """
    if b <= a:
        # Suy biến: không có khoảng để lấy mẫu. Trả về giá trị khả dĩ nhất, đã kẹp dương.
        return max(0.0, m)
    # Kẹp m vào [a, b] để bảo đảm alpha, beta >= 1 (điều kiện hợp lệ của Beta-PERT).
    m = min(max(m, a), b)
    denom = b - a
    alpha = 1.0 + 4.0 * (m - a) / denom
    beta = 1.0 + 4.0 * (b - m) / denom
    # Phòng vệ bổ sung: tham số hình dạng phải dương với mọi trường hợp biên.
    alpha = max(1e-3, alpha)
    beta = max(1e-3, beta)
    sample = np.random.beta(alpha, beta)
    return a + (b - a) * sample


from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine, calculate_task_total_hours


def compute_cvar(samples: np.ndarray, alpha: float = 0.80) -> float:
    """Compute Conditional Value-at-Risk (CVaR_alpha) = E[X | X >= VaR_alpha]."""
    if len(samples) == 0:
        return 0.0
    var_val = float(np.percentile(samples, alpha * 100.0))
    tail = samples[samples >= var_val]
    return float(np.mean(tail)) if len(tail) > 0 else var_val


class MonteCarloCPMEngine:
    """
    Bộ mô phỏng Monte Carlo kết hợp CPM (Critical Path Method) cho dự án.

    Nhiệm vụ của module này là chạy giả lập (Simulation) hàng nghìn kịch bản (vòng lặp) 
    tiến độ thi công. Trong mỗi vòng lặp, thời lượng của từng công việc sẽ bị "làm nhiễu"
    dựa trên dự báo của AI (Sigma/Delay) thông qua phân phối Beta-PERT.
    
    Sau Hàng nghìn lần tính toán CPM Forward-Pass, hệ thống sẽ thống kê:
        - Criticality Index (CI%): Tỷ lệ % số lần một công việc trở thành Nút thắt (Nằm trên Đường găng).
        - Phân phối độ trễ toàn dự án (P50, P80, P90, P95).
    """
    def __init__(
        self,
        tasks: List[Dict[str, Any]],
        dependencies: List[Tuple[Any, Any, Dict[str, Any]]],
        calendar_engine: Optional[WorkingCalendarEngine] = None,
        weekly_schedule: Optional[Dict[Any, float]] = None,
        holidays_list: Optional[list] = None,
        sigma_is_hours: bool = True
    ):
        self.tasks = tasks
        self.dependencies = dependencies

        # SỬA LỖI A-7: đơn vị của `uncertainty_sigma`.
        # Nhãn trong labels.csv là ĐỘ LỆCH CHUẨN CỦA ĐỘ TRỄ, đơn vị GIỜ.
        # Bản CŨ dùng nó như tỷ lệ không thứ nguyên, khiến với sigma ~ 4.4h thì
        # a = m*(1-2*4.4) luôn bị kẹp về 0.5 và b = m*(1+3*4.4) ~ 14m: phân phối
        # Beta-PERT bị méo hoàn toàn, làm sai toàn bộ Criticality Index và CP-SAT.
        self.sigma_is_hours = bool(sigma_is_hours)

        self.calendar_engine = calendar_engine or WorkingCalendarEngine(
            weekly_schedule=weekly_schedule,
            holidays_list=holidays_list
        )
        self.hours_per_day = self.calendar_engine.avg_hours_per_day
        self.days_per_week = float(self.calendar_engine.working_days_per_week or 5.0)
        
        # Dựng đồ thị DAG
        self.graph = nx.DiGraph()
        for t in tasks:
            t_id = str(t.get('id', t.get('task_id', '')))
            self.graph.add_node(t_id, **t)
        for pred, succ, attr in dependencies:
            p_id, s_id = str(pred), str(succ)
            if p_id in self.graph and s_id in self.graph:
                self.graph.add_edge(p_id, s_id, **(attr or {}))

        # SỬA LỖI I13: TÍNH THỨ TỰ TOPO TRÊN ĐỒ THỊ QUAN HỆ FS.
        # `run_simulation` cần một thứ tự topo. Bản CŨ gọi `nx.topological_sort` trên
        # đồ thị chứa MỌI loại quan hệ, nên ném
        #     NetworkXUnfeasible: Graph contains a cycle
        # với bất kỳ dự án có chu trình. Điều tra trên portfolio cho thấy 2 dự án có chu
        # trình ngay cả khi chỉ dùng quan hệ FS (C2023-01, C2025-01), và thêm 1 dự án
        # (C2025-02) trở nên có chu trình khi các quan hệ SS/FF/SF bị ép thành cạnh tiến FS.
        #
        # Cách xử lý: dựng một đồ thị RIÊNG chỉ gồm quan hệ FS để xác định thứ tự topo —
        # đúng như bộ sinh nhãn vẫn làm — và phá vòng lặp nếu còn, có ghi lại để minh bạch.
        # Đồ thị đầy đủ `self.graph` vẫn giữ mọi quan hệ kèm lag/loại để tính ES/EF.
        order_graph = nx.DiGraph()
        order_graph.add_nodes_from(self.graph.nodes())
        for pred, succ, attr in dependencies:
            p_id, s_id = str(pred), str(succ)
            if p_id in order_graph and s_id in order_graph:
                if str((attr or {}).get('dependency_type', 'FS')).upper() == 'FS':
                    order_graph.add_edge(p_id, s_id)

        self.removed_cycle_edges = []
        guard = 0
        while not nx.is_directed_acyclic_graph(order_graph) and guard < 10000:
            guard += 1
            try:
                cycle = nx.find_cycle(order_graph, orientation='original')
                u, v = cycle[-1][:2]
                order_graph.remove_edge(u, v)
                self.removed_cycle_edges.append((str(u), str(v)))
            except Exception:
                break
        if self.removed_cycle_edges:
            print(f"[MonteCarloCPMEngine][WARN] Da pha {len(self.removed_cycle_edges)} "
                  f"canh FS de loai chu trinh khoi thu tu topo: "
                  f"{self.removed_cycle_edges[:5]}"
                  f"{'...' if len(self.removed_cycle_edges) > 5 else ''}")

        self.topo_order = list(nx.topological_sort(order_graph))

    def _sample_task_durations(
        self,
        ai_preds: Optional[Dict[str, Dict[str, float]]] = None,
    ) -> Dict[str, float]:
        """Sample Beta-PERT task durations using AI predictions (shared by CPM and RC-MC-CPM)."""
        sampled_durations: Dict[str, float] = {}
        for t_id in self.graph.nodes():
            node_data = self.graph.nodes[t_id]
            base_dur = self.calendar_engine.calculate_task_total_hours(node_data)

            if ai_preds and t_id in ai_preds:
                pred = ai_preds[t_id]
                factor = pred.get('duration_factor', 1.0)
                delay = pred.get('expected_delay', 0.0)
                sigma = pred.get('uncertainty_sigma', 0.1)
            else:
                factor, delay, sigma = 1.0, 0.0, 0.1 * base_dur

            m = base_dur * factor + delay
            if self.sigma_is_hours:
                sigma_h = max(0.0, float(sigma))
                a = max(0.5, m - 2.0 * sigma_h)
                b = m + 3.0 * sigma_h
            else:
                a = max(0.5, m * (1.0 - 2.0 * sigma))
                b = m * (1.0 + 3.0 * sigma)

            if b <= a:
                b = a + max(1e-3, 0.1 * a)
            sampled_durations[t_id] = sample_beta_pert(a, m, b)
        return sampled_durations

    def run_simulation(
        self,
        num_iterations: int = 10000,
        ai_preds: Optional[Dict[str, Dict[str, float]]] = None
    ) -> Dict[str, Any]:
        """
        Khởi chạy tiến trình mô phỏng Monte Carlo đa vòng lặp.

        Args:
            num_iterations (int): Số lượng vòng lặp giả lập (khuyến nghị >= 1000).
            ai_preds (Optional[Dict]): Dự báo nhiễu từ AI (expected_delay, uncertainty_sigma).

        Returns:
            Dict[str, Any]: Object chứa mảng mẫu makespan `samples`, Criticality Index `ci`, 
                            và các ngưỡng rủi ro xác suất P50, P80, P95.
        """
        # =========================================================================
        # BƯỚC 1: KHỞI TẠO BỘ BIẾN ĐẾM
        # =========================================================================
        num_iterations = max(100, int(num_iterations))
        task_ids = list(self.graph.nodes())
        
        # Ma trận lưu kết quả mô phỏng
        makespan_samples = np.zeros(num_iterations)
        critical_counts = {t_id: 0 for t_id in task_ids}
        
        topo_order = self.topo_order
        
        # =========================================================================
        # BƯỚC 2: VÒNG LẶP MONTE CARLO CHÍNH (SIMULATION LOOP)
        # =========================================================================
        for i in range(num_iterations):
            # 1. Lấy mẫu thời lượng cho từng task
            sampled_durations = self._sample_task_durations(ai_preds)
                
            # 2. Tính Forward Pass (Early Start/Finish)
            # =========================================================================
            # BƯỚC 2.1: TÍNH TOÁN CPM FORWARD PASS CHO 1 VÒNG LẶP
            # =========================================================================
            es = {node: 0.0 for node in topo_order}
            ef = {t_id: 0.0 for t_id in task_ids}
            
            for t_id in topo_order:
                preds = list(self.graph.predecessors(t_id))
                if not preds:
                    es[t_id] = 0.0
                else:
                    max_pred = 0.0
                    for p in preds:
                        edge_data = self.graph.get_edge_data(p, t_id) or {}
                        lag = float(edge_data.get('lag_hours', 0.0))
                        dep_type = str(edge_data.get('dependency_type', 'FS')).upper()
                        
                        if dep_type == 'SS':
                            v_es = es[p] + lag
                        elif dep_type == 'FF':
                            v_es = ef[p] + lag - sampled_durations[t_id]
                        elif dep_type == 'SF':
                            v_es = es[p] + lag - sampled_durations[t_id]
                        else:
                            v_es = ef[p] + lag
                            
                        max_pred = max(max_pred, v_es)
                    es[t_id] = max_pred
                ef[t_id] = es[t_id] + sampled_durations[t_id]
                
            project_makespan = max(ef.values()) if ef else 0.0
            makespan_samples[i] = project_makespan
            
            # 3. Tính Backward Pass tìm đường găng
            ls = {t_id: project_makespan for t_id in task_ids}
            lf = {t_id: project_makespan for t_id in task_ids}
            
            for t_id in reversed(topo_order):
                succs = list(self.graph.successors(t_id))
                if succs:
                    min_succ = float('inf')
                    for s in succs:
                        edge_data = self.graph.get_edge_data(t_id, s) or {}
                        lag = float(edge_data.get('lag_hours', 0.0))
                        dep_type = str(edge_data.get('dependency_type', 'FS')).upper()
                        
                        if dep_type == 'SS':
                            u_lf = ls[s] - lag + sampled_durations[t_id]
                        elif dep_type == 'FF':
                            u_lf = lf[s] - lag
                        elif dep_type == 'SF':
                            u_lf = lf[s] - lag + sampled_durations[t_id]
                        else:
                            u_lf = ls[s] - lag
                            
                        min_succ = min(min_succ, u_lf)
                    lf[t_id] = min_succ
                ls[t_id] = lf[t_id] - sampled_durations[t_id]
                
                # Slack = LS - ES
                slack = ls[t_id] - es[t_id]
                if abs(slack) < 1e-4:
                    critical_counts[t_id] += 1
                    
        # 4. Tổng hợp chỉ số thống kê
        criticality_index = {t_id: round(count / num_iterations * 100.0, 2) for t_id, count in critical_counts.items()}
        
        return {
            'num_iterations': num_iterations,
            'makespan_mean': float(np.mean(makespan_samples)),
            'makespan_std': float(np.std(makespan_samples)),
            'p50': float(np.percentile(makespan_samples, 50)),
            'p80': float(np.percentile(makespan_samples, 80)),
            'p95': float(np.percentile(makespan_samples, 95)),
            'cvar_80': compute_cvar(makespan_samples, 0.80),
            'cvar_90': compute_cvar(makespan_samples, 0.90),
            'criticality_index': criticality_index,
            'samples': makespan_samples
        }

    def run_resource_constrained_simulation(
        self,
        num_iterations: int = 500,
        ai_preds: Optional[Dict[str, Dict[str, float]]] = None,
        resource_capacities: Optional[Dict[str, float]] = None,
        task_resource_requirements: Optional[Dict[Tuple[str, str], float]] = None,
        seed: Optional[int] = 42,
        n_representative_scenarios: int = 20,
    ) -> Dict[str, Any]:
        """
        Resource-Constrained Monte Carlo CPM (RC-MC-CPM) using Serial SGS per scenario.
        Aligns Monte Carlo risk quantiles with CP-SAT's resource-constrained makespan scale
        and computes CVaR_80 plus stratified representative scenarios for robust optimization.
        """
        if seed is not None:
            np.random.seed(seed)

        num_iterations = max(50, int(num_iterations))
        res_caps = {str(r): float(c) for r, c in (resource_capacities or {}).items() if float(c) > 0}
        reqs = task_resource_requirements or {}

        # Pre-index task resource demands
        task_reqs: Dict[str, List[Tuple[str, float]]] = {t_id: [] for t_id in self.topo_order}
        for (tid, rid), qty in reqs.items():
            t_s, r_s = str(tid), str(rid)
            q_val = float(qty)
            if t_s in task_reqs and r_s in res_caps and q_val > 0:
                task_reqs[t_s].append((r_s, min(q_val, res_caps[r_s])))

        makespan_samples = np.zeros(num_iterations, dtype=float)
        critical_counts = {t_id: 0 for t_id in self.topo_order}
        scenario_records: List[Tuple[float, Dict[str, float]]] = []

        for i in range(num_iterations):
            sampled_durations = self._sample_task_durations(ai_preds)
            start_t: Dict[str, float] = {}
            end_t: Dict[str, float] = {}
            # Active intervals per resource: list of (start, end, qty)
            res_intervals: Dict[str, List[Tuple[float, float, float]]] = {r: [] for r in res_caps}
            candidate_times: List[float] = [0.0]

            for t_id in self.topo_order:
                dur = sampled_durations[t_id]
                # 1. Earliest precedence start
                es_prec = 0.0
                for p in self.graph.predecessors(t_id):
                    if p not in end_t:
                        continue
                    ed = self.graph.get_edge_data(p, t_id) or {}
                    lag = float(ed.get('lag_hours', 0.0))
                    dep = str(ed.get('dependency_type', 'FS')).upper()
                    if dep == 'SS':
                        v = start_t[p] + lag
                    elif dep == 'FF':
                        v = end_t[p] + lag - dur
                    elif dep == 'SF':
                        v = start_t[p] + lag - dur
                    else:
                        v = end_t[p] + lag
                    if v > es_prec:
                        es_prec = v

                t_req = task_reqs.get(t_id, [])
                if not t_req or dur <= 1e-9:
                    chosen_start = es_prec
                else:
                    # Check candidate start times >= es_prec in sorted order
                    cands = sorted({t for t in candidate_times if t >= es_prec - 1e-9})
                    if not cands or cands[0] > es_prec + 1e-9:
                        cands.insert(0, es_prec)
                    chosen_start = es_prec
                    for t0 in cands:
                        t1 = t0 + dur
                        feasible = True
                        for r_id, q in t_req:
                            cap = res_caps[r_id]
                            # Check usage at every interval start overlapping [t0, t1)
                            check_pts = [t0]
                            for iv_s, iv_e, _ in res_intervals[r_id]:
                                if t0 < iv_s < t1:
                                    check_pts.append(iv_s)
                            for pt in check_pts:
                                used = sum(
                                    iv_q for iv_s, iv_e, iv_q in res_intervals[r_id]
                                    if iv_s <= pt + 1e-9 and iv_e > pt + 1e-9
                                )
                                if used + q > cap + 1e-7:
                                    feasible = False
                                    break
                            if not feasible:
                                break
                        if feasible:
                            chosen_start = t0
                            break

                chosen_end = chosen_start + dur
                start_t[t_id] = chosen_start
                end_t[t_id] = chosen_end
                candidate_times.append(chosen_end)
                for r_id, q in t_req:
                    res_intervals[r_id].append((chosen_start, chosen_end, q))

            mk = max(end_t.values()) if end_t else 0.0
            makespan_samples[i] = mk
            scenario_records.append((mk, sampled_durations))

            # Approximate resource-constrained criticality: tasks finishing on makespan or zero-slack chain
            for t_id in self.topo_order:
                if end_t[t_id] >= mk - 1e-3:
                    critical_counts[t_id] += 1
                else:
                    succs = [s for s in self.graph.successors(t_id) if s in start_t]
                    if succs and min(start_t[s] - end_t[t_id] for s in succs) <= 1e-3:
                        critical_counts[t_id] += 1

        # Select stratified representative scenarios (covering full distribution + CVaR_80 tail)
        scenario_records.sort(key=lambda x: x[0])
        k = min(max(1, n_representative_scenarios), len(scenario_records))
        idxs = np.linspace(0, len(scenario_records) - 1, k, dtype=int)
        rep_scenarios = [scenario_records[j][1] for j in idxs]

        criticality_index = {
            t_id: round(cnt / num_iterations * 100.0, 2)
            for t_id, cnt in critical_counts.items()
        }

        return {
            'num_iterations': num_iterations,
            'makespan_mean': float(np.mean(makespan_samples)),
            'makespan_std': float(np.std(makespan_samples)),
            'p50': float(np.percentile(makespan_samples, 50)),
            'p80': float(np.percentile(makespan_samples, 80)),
            'p95': float(np.percentile(makespan_samples, 95)),
            'cvar_80': compute_cvar(makespan_samples, 0.80),
            'cvar_90': compute_cvar(makespan_samples, 0.90),
            'criticality_index': criticality_index,
            'samples': makespan_samples,
            'representative_scenarios': rep_scenarios,
        }
