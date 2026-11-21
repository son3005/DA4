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
            sampled_durations = {}
            for t_id in task_ids:
                node_data = self.graph.nodes[t_id]
                base_dur = self.calendar_engine.calculate_task_total_hours(node_data)
                
                # Áp dụng dự báo AI nếu có
                if ai_preds and t_id in ai_preds:
                    pred = ai_preds[t_id]
                    factor = pred.get('duration_factor', 1.0)
                    delay = pred.get('expected_delay', 0.0)
                    sigma = pred.get('uncertainty_sigma', 0.1)
                else:
                    # Không có dự báo AI: giả định độ bất định 10% thời lượng.
                    factor, delay, sigma = 1.0, 0.0, 0.1 * base_dur

                m = base_dur * factor + delay

                # SỬA LỖI A-7: dựng ba điểm Beta-PERT ĐÚNG ĐƠN VỊ.
                if self.sigma_is_hours:
                    # sigma là độ lệch chuẩn của độ trễ, tính bằng GIỜ.
                    sigma_h = max(0.0, float(sigma))
                    a = max(0.5, m - 2.0 * sigma_h)
                    b = m + 3.0 * sigma_h
                else:
                    # Hành vi CŨ: sigma là tỷ lệ không thứ nguyên của m.
                    a = max(0.5, m * (1.0 - 2.0 * sigma))
                    b = m * (1.0 + 3.0 * sigma)

                # Bảo đảm a <= m <= b để Beta-PERT hợp lệ.
                if b <= a:
                    b = a + max(1e-3, 0.1 * a)
                sampled_durations[t_id] = sample_beta_pert(a, m, b)
                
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
            'criticality_index': criticality_index,
            'samples': makespan_samples
        }
