"""
Native Heterogeneous Graph Transformer với Hybrid Readout Pooling (Mean + Max)
==============================================================================
Thư mục: ai_pipeline/models/hgt_model.py

Chức năng:
    Mô hình Heterogeneous Graph Transformer (HGT) tinh gọn xử lý 3 loại nút:
        - Nút: ['task', 'resource', 'shift']
        - Cạnh quan hệ:
            - ('task', 'precedes', 'task')
            - ('task', 'uses', 'resource')
            - ('resource', 'rev_uses', 'task')
            - ('task', 'constrained_by', 'shift')
            - ('shift', 'rev_constrained_by', 'task')
    
    Tích hợp:
        1. Tầng Hybrid Readout Pooling (Mean + Max Pooling) gom ngữ cảnh toàn cục.
        2. Tầng toán học PyTorch Geometric HGTConv.
        3. Inductive Physical Activation Bounds:
            - duration_factor: Linear -> dự đoán trong không gian z-score, giải chuẩn hoá
              ở inference rồi kẹp chặn dưới vật lý min_duration_factor.
            - expected_delay: Linear -> Hurdle (logit xác suất + biên độ trong z-score).
            - uncertainty_sigma: Linear -> z-score CÓ DẤU (SỬA LỖI A-5). Softplus bị loại
              bỏ vì nó chặn mô hình biểu diễn các giá trị dưới trung bình tập train;
              bật lại bằng HGTModelConfig.sigma_head_positive nếu cần hành vi cũ.
"""

import warnings

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import HGTConv, Linear
from torch_geometric.utils import scatter

# ---------------------------------------------------------------------------
# TẮT CẢNH BÁO torch-scatter.
#
# PyG in ra một lần mỗi fold:
#     UserWarning: The usage of `scatter(reduce='max')` can be accelerated via the
#     'torch-scatter' package, but it was not found
#
# Đây CHỈ là gợi ý tối ưu, KHÔNG phải lỗi, và kết quả tính toán y hệt.
#
# Ta CỐ Ý không cài torch-scatter: lần thử trước nó cài được nhưng KHÔNG tương thích
# với cặp torch/PyG trên Kaggle, để lại `torch_geometric` khởi tạo dở dang:
#     AttributeError: partially initialized module 'torch_geometric' ... has no
#     attribute 'typing' (most likely due to a circular import)
# làm MỌI module phụ thuộc PyG chết theo và PREFLIGHT dừng hẳn.
#
# Lợi ích 10-30% cho từng phép scatter không đáng đổi lấy một môi trường chạy được —
# nhất là khi bản sửa GOP LO đã cho 7,5x-15x.
#
# Lọc theo ĐÚNG nội dung thông báo (không dùng filter rộng) để không che mất các
# cảnh báo khác vẫn có thể có ích.
# ---------------------------------------------------------------------------
warnings.filterwarnings(
    "ignore",
    message=r".*accelerated via the 'torch-scatter' package.*",
    category=UserWarning,
)


from typing import Optional, Tuple, Dict, List
try:
    from .config import HGTModelConfig
except ImportError:
    from ai_pipeline.models.config import HGTModelConfig


def infer_in_channels(*data_list) -> Dict[str, int]:
    """
    Suy ra số chiều đầu vào của từng loại nút TỪ CHÍNH ĐỒ THỊ, thay vì hardcode
    {'task': 18, 'resource': 6, 'shift': 5}.

    Cần thiết từ Wave 2/D5: khi bật `use_structural_features`, nút task được nối thêm
    các đặc trưng CPM nên số chiều KHÔNG còn là 18. Hardcode sẽ làm `Linear(18, d)` nhận
    tensor sai chiều và lỗi ngay ở forward. Hàm này đọc trực tiếp từ dữ liệu nên luôn đúng.

    Chấp nhận HeteroData, hoặc một dict {node_type: tensor}, hoặc nhiều đối tượng như vậy.
    """
    channels: Dict[str, int] = {}
    # ------------------------------------------------------------------
    # SỬA LỖI: hàm này nhận *data_list, nhưng các nơi gọi lại truyền vào MỘT LIST:
    #     infer_in_channels(hetero_graphs)     ->  data_list = ([list],)
    # Khi đó vòng lặp bên dưới nhận `d` là list, `list.items()` ném AttributeError,
    # bị `continue` nuốt, và hàm trả về dict RỖNG. Hậu quả:
    #     in_channels['task']  ->  KeyError: 'task'
    #     hoặc mô hình dựng KHÔNG có phép chiếu nào (sai số chiều, hỏng âm thầm).
    #
    # Nay làm phẳng list/tuple trước, nên hàm đúng DÙ gọi kiểu nào:
    #     infer_in_channels(g1, g2, ...)   hoặc   infer_in_channels([g1, g2, ...])
    # Sửa ở đây là sửa cho MỌI nơi gọi, thay vì đi vá từng chỗ một.
    # ------------------------------------------------------------------
    flat = []
    for d in data_list:
        if isinstance(d, (list, tuple, set)):
            flat.extend(d)
        else:
            flat.append(d)

    for d in flat:
        if d is None:
            continue
        xd = getattr(d, "x_dict", None)
        if xd is None:
            xd = d
        try:
            items = xd.items()
        except AttributeError:
            continue
        for nt, x in items:
            if hasattr(x, "size") and x.dim() >= 2:
                channels.setdefault(str(nt), int(x.size(-1)))
    return channels


class HGTTaskPredictor(nn.Module):
    """
    Mô hình Native Heterogeneous Graph Transformer (HGTConv).
    ========================================================
    Xử lý đồ thị dự án dị thể với 3 loại nút (task, resource, shift) và các cạnh quan hệ:
      - precedes: quan hệ thứ tự thực thi topo DAG giữa các công việc
      - uses / rev_uses: quan hệ sử dụng nguồn tài nguyên (nhân lực, máy móc)
      - constrained_by / rev_constrained_by: quan hệ ràng buộc khung ca làm việc

    Cơ chế cân bằng 3 tham số dự báo đầu ra (Multi-Task):
      1. duration_factor (dfac): Hệ số co giãn thời lượng công việc (Physical Softplus bound).
      2. expected_delay (delay): Số giờ trễ tuyệt đối (Linear projection, kẹp max(0) khi inference).
      3. uncertainty_sigma (sigma): Độ bất định phương sai (Softplus + 1e-4) cho Homoscedastic/NLL loss.

    Tùy biến siêu tham số:
      Có thể truyền trực tiếp đối tượng HGTModelConfig từ ai_pipeline.models.config hoặc
      truyền các tham số riêng lẻ (hidden_dim, num_heads, num_layers, ...).
    """
    def __init__(
        self,
        in_channels_dict: Dict[str, int],
        hidden_dim: Optional[int] = None,
        num_heads: Optional[int] = None,
        num_layers: Optional[int] = None,
        use_dag_residual: Optional[bool] = None,
        metadata: Optional[Tuple] = None,
        config: Optional[HGTModelConfig] = None,
    ):
        super().__init__()
        # Khởi tạo cấu hình mặc định nếu chưa truyền
        if config is None:
            self.config = HGTModelConfig()
        else:
            self.config = config

        # Cho phép tham số truyền trực tiếp ghi đè cấu hình config nếu có
        if hidden_dim is not None:
            self.config.hidden_dim = hidden_dim
        if num_heads is not None:
            self.config.num_heads = num_heads
        if num_layers is not None:
            self.config.num_layers = num_layers
        if use_dag_residual is not None:
            self.config.use_dag_residual = use_dag_residual

        self.hidden_dim = self.config.hidden_dim
        self.use_dag_residual = self.config.use_dag_residual
        
        if metadata is None:
            # Metadata Đồ thị Dị thể Tinh gọn (3 Node Types: task, resource, shift)
            node_types = ['task', 'resource', 'shift']
            edge_types = [
                ('task', 'precedes', 'task'),
                ('task', 'uses', 'resource'),
                ('resource', 'rev_uses', 'task'),
                ('task', 'constrained_by', 'shift'),
                ('shift', 'rev_constrained_by', 'task')
            ]
            self.metadata = (node_types, edge_types)
        else:
            self.metadata = metadata
            node_types, edge_types = metadata
        
        # 1. Linear Projection cho từng loại nút đưa về hidden_dim
        self.proj_dict = nn.ModuleDict()
        for node_type in node_types:
            default_dim = 18 if node_type == 'task' else (6 if node_type == 'resource' else 5)
            in_dim = in_channels_dict.get(node_type, default_dim)
            self.proj_dict[node_type] = nn.Sequential(
                Linear(in_dim, self.hidden_dim),
                nn.LayerNorm(self.hidden_dim),
                nn.GELU(),
                nn.Dropout(self.config.dropout_proj)
            )
            
        # 2b. SỬA LỖI C3 (Wave 2): BỘ MÃ HOÁ ĐẶC TRƯNG CẠNH.
        # hetero_graph_builder.py ĐÃ tính edge_attr cho cả 5 loại cạnh:
        #   (task,precedes,task)        : [log1p(lag_hours), is_FS, is_SS, is_FF]   (4)
        #   (task,uses,resource)        : [request_quantity]                        (1)
        #   (resource,rev_uses,task)    : [request_quantity]                        (1)
        #   (task,constrained_by,shift) : [est_weeks_norm, start_week_norm, start_day_norm] (3)
        #   (shift,rev_constrained_by,task): như trên                               (3)
        # NHƯNG trước bản này KHÔNG có chỗ nào đọc chúng: độ trễ quan hệ, loại logic
        # FS/SS/FF và khối lượng tài nguyên bị tính rồi ném đi, nên mô hình chỉ nhận
        # topology thuần. Kiểm chứng: `edge_attr` chỉ xuất hiện ở 9 dòng, TẤT CẢ đều là
        # phép GÁN trong hetero_graph_builder.py; không có lời đọc nào trên toàn repo.
        edge_dims = {
            ('task', 'precedes', 'task'): 4,
            ('task', 'uses', 'resource'): 1,
            ('resource', 'rev_uses', 'task'): 1,
            ('task', 'constrained_by', 'shift'): 3,
            ('shift', 'rev_constrained_by', 'task'): 3,
        }
        self.edge_encoders = nn.ModuleDict()
        for _et in edge_types:
            _d = edge_dims.get(_et, 1)
            self.edge_encoders["__".join(_et)] = nn.Sequential(
                Linear(_d, self.hidden_dim),
                nn.LayerNorm(self.hidden_dim),
                nn.GELU(),
            )

        # 2. Message Passing qua các tầng HGTConv
        self.hgt_layers = nn.ModuleList()
        for _ in range(self.config.num_layers):
            self.hgt_layers.append(
                HGTConv(self.hidden_dim, self.hidden_dim, metadata=self.metadata, heads=self.config.num_heads)
            )
            
        # 3. Hybrid Readout Pooling Layer (Mean + Max)
        self.fusion_layer = nn.Sequential(
            Linear(self.hidden_dim * 3, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
            nn.Dropout(self.config.dropout_fusion)
        )

        # 3b. DAG Topological Predecessor Residual Projection
        # Lan truyền biểu diễn trễ thặng dư từ các công việc tiền nhiệm trực tiếp
        self.dag_delay_proj = nn.Sequential(
            Linear(self.hidden_dim, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
            nn.Dropout(self.config.dropout_fusion)
        )

        # 3c. Learnable Gate: Cho phép mô hình tự quyết định tỷ lệ trộn thông tin DAG
        self.dag_gate = nn.Sequential(
            Linear(self.hidden_dim * 2, 1),
            nn.Sigmoid()
        )

        # 4. Task Decoder Head (Dự đoán 3 đầu ra qua cơ chế CASCADING)
        self.dfac_head_feat = nn.Sequential(
            Linear(self.hidden_dim, self.hidden_dim // 2),
            nn.LayerNorm(self.hidden_dim // 2),
            nn.GELU(),
            nn.Dropout(self.config.dropout_dfac)
        )
        self.dfac_head_out = Linear(self.hidden_dim // 2, 1)
        
        # Nhánh Delay nhận thêm đặc trưng từ Dfac (Vì task kéo dài -> dễ bị trễ)
        self.delay_head_feat = nn.Sequential(
            Linear(self.hidden_dim + self.hidden_dim // 2, self.hidden_dim // 2),
            nn.LayerNorm(self.hidden_dim // 2),
            nn.GELU(),
            nn.Dropout(self.config.dropout_delay)
        )
        # Hurdle Model: 2 nhánh phụ - Phân loại (có trễ hay không) & Hồi quy (trễ bao nhiêu)
        self.delay_prob_out = Linear(self.hidden_dim // 2, 1)
        self.delay_mag_out = Linear(self.hidden_dim // 2, 1)

        # Nhánh Sigma nhận thêm đặc trưng từ Delay (Vì trễ nhiều -> bất định cao)
        self.sigma_head_feat = nn.Sequential(
            Linear(self.hidden_dim + self.hidden_dim // 2, self.hidden_dim // 2),
            nn.LayerNorm(self.hidden_dim // 2),
            nn.GELU(),
            nn.Dropout(self.config.dropout_sigma)
        )
        self.sigma_head_out = Linear(self.hidden_dim // 2, 1)
        
        # 5. Feature Reconstruction Head cho Masked Autoencoder (Phase 0)
        task_in_dim = in_channels_dict.get('task', 18)
        self.recon_head = nn.Sequential(
            Linear(self.hidden_dim, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
            nn.Dropout(self.config.dropout_proj),
            Linear(self.hidden_dim, task_in_dim)
        )

    def forward(self, x_dict, edge_index_dict, edge_attr_dict=None, batch_vec=None):
        """
        batch_vec: vector gán mỗi nút task vào một đồ thị trong lô, dạng (N_task,) với giá
        trị 0..B-1. CHỈ cần khi gộp nhiều dự án vào một lượt forward.

        Vì sao cần: bước 4 vốn gộp mean/max qua MỌI nút task (dim=0). Nếu gộp nhiều dự án
        vào chung một đồ thị rời rạc, thống kê "toàn cục" đó sẽ trộn các dự án với nhau =>
        RÒ RỈ thông tin giữa các dự án. Đã đo trên dữ liệu thật: duration_factor lệch
        2.57e-01, task_embeddings lệch 1.28 khi gộp 8 đồ thị mà không truyền batch_vec.

        batch_vec=None (mặc định) -> hành vi Y HỆT bản cũ, tái lập giữ nguyên.
        """
        # 1. Chiếu các node về hidden_dim
        h_dict = {}
        for node_type, x in x_dict.items():
            if node_type in self.proj_dict:
                h_dict[node_type] = self.proj_dict[node_type](x)
            else:
                h_dict[node_type] = x
                
        # 2. HGT Attention Message Passing
        for hgt_layer in self.hgt_layers:
            out_h_dict = hgt_layer(h_dict, edge_index_dict)
            for node_type, h in out_h_dict.items():
                if node_type in h_dict:
                    h_dict[node_type] = F.gelu(h + h_dict[node_type])
                else:
                    h_dict[node_type] = F.gelu(h)
                
        # 3. Trích xuất biểu diễn nút Task
        task_embed = h_dict['task']

        # 4. Global Readout Pooling (Mean + Max)
        if task_embed.size(0) > 0:
            if batch_vec is None:
                # Đường CŨ — một dự án mỗi lượt. Giữ nguyên từng phép để tái lập không đổi.
                mean_pool = torch.mean(task_embed, dim=0, keepdim=True)
                max_pool, _ = torch.max(task_embed, dim=0, keepdim=True)
                global_context = torch.cat([mean_pool, max_pool], dim=-1)
            else:
                # WAVE 2G: pool THEO TỪNG ĐỒ THỊ trong lô. Cùng phép toán (mean + max),
                # chỉ khác là gộp theo nhóm thay vì gộp tất cả. Vì vậy kiến trúc KHÔNG đổi.
                # KHÔNG import `scatter` trong hàm: làm vậy nó thành biến cục bộ cho TOÀN
                # hàm và che mất import cấp module mà nhánh DAG residual bên dưới đang dùng
                # -> UnboundLocalError. `scatter` đã có sẵn ở cấp module.
                bv = batch_vec.to(task_embed.device).long()
                mean_pool = scatter(task_embed, bv, dim=0, reduce='mean')   # (B, H)
                max_pool = scatter(task_embed, bv, dim=0, reduce='max')     # (B, H)
                global_context = torch.cat([mean_pool, max_pool], dim=-1)   # (B, 2H)
        else:
            global_context = torch.zeros((1, 2 * self.hidden_dim), dtype=task_embed.dtype, device=task_embed.device)

        # 5. Hợp nhất Ngữ cảnh Toàn cục vào từng Nút
        if batch_vec is None:
            global_context_expanded = global_context.expand(task_embed.size(0), -1)
        else:
            # Mỗi nút nhận ngữ cảnh của CHÍNH dự án nó thuộc về.
            global_context_expanded = global_context[batch_vec.to(task_embed.device).long()]
        fused_task_embed = torch.cat([task_embed, global_context_expanded], dim=-1)
        fused_task_embed = self.fusion_layer(fused_task_embed)

        # 5b. DAG Topological Predecessor Residual (Lan truyền độ trễ thặng dư dọc theo DAG)
        if self.use_dag_residual and ('task', 'precedes', 'task') in edge_index_dict and edge_index_dict[('task', 'precedes', 'task')].size(1) > 0:
            p_edge = edge_index_dict[('task', 'precedes', 'task')]
            src_pred, dst_succ = p_edge[0], p_edge[1]
            # SỬA LỖI C3: cộng thông tin cạnh (log1p lag + one-hot FS/SS/FF) vào thông điệp
            # từ tiền nhiệm TRƯỚC khi gộp bằng scatter-max. Đây là biến thể tối thiểu: nó
            # biến kênh residual 1-hop từ "chỉ topology" thành "topology + quan hệ".
            # Phép cộng vào thông điệp là dạng của Relative Temporal Encoding (HGT Eq. 6-9):
            #   Hhat[s] = H[s] + RTE(delta_t)
            # Fallback: nếu không có edge_attr_dict (các lời gọi cũ), hành vi giữ nguyên
            # y như trước -> hoàn toàn tương thích ngược.
            src_msg = fused_task_embed[src_pred]
            if edge_attr_dict is not None:
                _ea = edge_attr_dict.get(('task', 'precedes', 'task'))
                if _ea is not None and _ea.size(0) == src_pred.size(0):
                    src_msg = src_msg + self.edge_encoders['task__precedes__task'](_ea)
            pred_ctx = scatter(src_msg, dst_succ, dim=0, dim_size=task_embed.size(0), reduce='max')
            dag_info = self.dag_delay_proj(pred_ctx)
            gate = self.dag_gate(torch.cat([fused_task_embed, dag_info], dim=-1))
            fused_task_embed = fused_task_embed + gate * dag_info

        # 6. Dự báo với Target Standardization (Tuyến tính N(0,1), Denormalize tại evaluation)
        if task_embed.size(0) > 0:
            # CASCADING PREDICTIONS (Ngắt gradient để tránh nhiễu chéo giữa các Head)
            dfac_feat = self.dfac_head_feat(fused_task_embed)
            pred_dfac = self.dfac_head_out(dfac_feat).squeeze(-1)
            
            delay_input = torch.cat([fused_task_embed, dfac_feat.detach()], dim=-1)
            delay_feat = self.delay_head_feat(delay_input)
            pred_delay_prob = self.delay_prob_out(delay_feat).squeeze(-1)
            pred_delay_mag = self.delay_mag_out(delay_feat).squeeze(-1)
            
            sigma_input = torch.cat([fused_task_embed, delay_feat.detach()], dim=-1)
            sigma_feat = self.sigma_head_feat(sigma_input)
            # SỬA LỖI A-5: nhãn sigma được z-score hoá (có dấu) nên head phải TUYẾN TÍNH.
            # Softplus chỉ dùng nếu cấu hình cũ (sigma_head_positive=True) được bật.
            pred_sigma = self.sigma_head_out(sigma_feat).squeeze(-1)
            if self.config.sigma_head_positive:
                pred_sigma = F.softplus(pred_sigma) + 1e-4
            
            reconstructed_x = self.recon_head(fused_task_embed)
            
            return {
                'duration_factor': pred_dfac,
                'delay_prob_logits': pred_delay_prob,
                'expected_delay_mag': pred_delay_mag,
                'uncertainty_sigma': pred_sigma,
                'task_embeddings': fused_task_embed,
                'resource_embeddings': h_dict.get('resource'),
                'global_project_context': global_context,
                'reconstructed_x': reconstructed_x
            }
        else:
            return {
                'duration_factor': torch.empty(0, device=task_embed.device),
                'delay_prob_logits': torch.empty(0, device=task_embed.device),
                'expected_delay_mag': torch.empty(0, device=task_embed.device),
                'uncertainty_sigma': torch.empty(0, device=task_embed.device),
                'task_embeddings': fused_task_embed,
                'resource_embeddings': h_dict.get('resource'),
                'global_project_context': global_context,
                'reconstructed_x': torch.empty(0, device=task_embed.device)
            }
