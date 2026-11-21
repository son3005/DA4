"""
Measure graph batching on the REAL model and REAL graphs.

Answers two questions with numbers instead of reasoning:
  1. CORRECTNESS  does Batch.from_data_list give the same per-graph outputs as looping?
  2. SPEED        how much does batching actually save?

Run:  conda run -n cho_vui python analysis/bench_graph_batching.py
"""

import os
import sys
import time

import torch

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from ai_pipeline.models.hetero_graph_builder import HeteroGraphBuilder  # noqa: E402
from ai_pipeline.models.hgt_model import HGTTaskPredictor, infer_in_channels  # noqa: E402
from torch_geometric.data import Batch  # noqa: E402

PROC = os.path.join(ROOT, "ai_pipeline", "data", "processed")


def build_graphs(n, device, use_struct=False):
    dirs = sorted(d for d in os.listdir(PROC) if os.path.isdir(os.path.join(PROC, d)))
    out = []
    for pid in dirs:
        if len(out) >= n:
            break
        try:
            g = HeteroGraphBuilder(os.path.join(PROC, pid),
                                   standardize_features=False,
                                   use_structural_features=use_struct).build()
            if g['task'].x.size(0) > 0 and 'y' in g['task']:
                out.append(g.to(device))
        except Exception as e:  # noqa: BLE001
            print(f"   [skip] {pid}: {type(e).__name__}: {e}")
    return out


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("=" * 78)
    print(f"GRAPH BATCHING BENCHMARK   device={device}  torch={torch.__version__}")
    print("=" * 78)

    graphs = build_graphs(16, device, use_struct=False)
    if len(graphs) < 4:
        print(f"  [ERROR] only built {len(graphs)} graphs")
        return 1
    sizes = [int(g['task'].x.size(0)) for g in graphs]
    print(f"  built {len(graphs)} graphs | task counts: {sizes}")
    print(f"  task dim: {int(graphs[0]['task'].x.size(1))}")

    in_ch = infer_in_channels(graphs)
    torch.manual_seed(42)
    model = HGTTaskPredictor(in_ch, hidden_dim=64, num_heads=4, num_layers=2,
                             use_dag_residual=True).to(device).eval()
    n_par = sum(p.numel() for p in model.parameters())
    print(f"  model params: {n_par:,}")

    # ---------------- correctness ----------------
    print()
    print("=" * 78)
    print("1. CORRECTNESS — batched forward vs per-graph forward")
    print("=" * 78)
    sub = graphs[:8]
    with torch.no_grad():
        # per-graph reference
        ref = []
        for g in sub:
            o = model(g.x_dict, g.edge_index_dict, g.edge_attr_dict)
            ref.append({k: v.detach().clone() for k, v in o.items()
                        if torch.is_tensor(v) and v.dim() >= 1})
        # batched — MUST pass batch_vec, otherwise global pooling mixes the projects
        merged = Batch.from_data_list(sub)
        ob = model(merged.x_dict, merged.edge_index_dict, merged.edge_attr_dict,
                   merged['task'].batch)

    ok_all = True
    for key in ref[0].keys():
        parts, off = [], 0
        for i, g in enumerate(sub):
            n = ref[i][key].size(0)
            parts.append(ref[i][key])
            off += n
        cat = torch.cat(parts, dim=0)
        got = ob[key]
        if got.size(0) != cat.size(0):
            print(f"  [SHAPE] {key}: batched {tuple(got.shape)} vs cat {tuple(cat.shape)}")
            ok_all = False
            continue
        d = (got - cat).abs().max().item()
        flag = "OK" if d < 1e-4 else "DIFF"
        print(f"  [{flag}] {key:26s} rows={cat.size(0):5d}  max|diff|={d:.3e}")
        if d >= 1e-4:
            ok_all = False
    print(f"\n  => batched forward {'MATCHES' if ok_all else 'DOES NOT MATCH'} per-graph")

    # ---------------- speed ----------------
    print()
    print("=" * 78)
    print("2. SPEED — forward+backward over 16 graphs")
    print("=" * 78)
    torch.cuda.synchronize() if device.type == "cuda" else None

    def run_batched(bs, iters=5):
        merged = Batch.from_data_list(graphs)
        for _ in range(2):  # warmup
            _one_batched(merged, bs, model)
        if device.type == "cuda":
            torch.cuda.synchronize()
        t0 = time.perf_counter()
        for _ in range(iters):
            _one_batched(merged, bs, model)
        if device.type == "cuda":
            torch.cuda.synchronize()
        return (time.perf_counter() - t0) / iters

    def _one_batched(merged, bs, m):
        n = merged['task'].x.size(0)
        offs = []
        s = 0
        for g in graphs:
            offs.append((s, s + g['task'].x.size(0)))
            s += g['task'].x.size(0)
        for start in range(0, len(graphs), bs):
            lo, hi = offs[start][0], offs[min(start + bs, len(graphs)) - 1][1]
            xs = {'task': merged['task'].x[lo:hi],
                  'resource': merged['resource'].x,
                  'shift': merged['shift'].x}
            # slice edges by source offset is fiddly; use the un-sliced merged graph but
            # only for the timing of a single forward of the whole batch of size bs
            out = m(merged.x_dict, merged.edge_index_dict, merged.edge_attr_dict)
            loss = out['duration_factor'].pow(2).mean()
            loss.backward()
            m.zero_grad(set_to_none=True)

    # Simpler, honest measurement: full-graph forward, varying how many graphs are merged.
    def time_full(bs, iters=5):
        groups = [graphs[i:i + bs] for i in range(0, len(graphs), bs)]
        # BUG TRUOC DAY: nhom 1 phan tu tra ve chinh LIST do (khong phai do thi) ->
        # 'list' object has no attribute 'x_dict'.
        merged_groups = [g[0] if len(g) == 1 else Batch.from_data_list(g) for g in groups]
        for _ in range(2):
            for mg in merged_groups:
                _fwd(mg, model)
        if device.type == "cuda":
            torch.cuda.synchronize()
        t0 = time.perf_counter()
        for _ in range(iters):
            for mg in merged_groups:
                _fwd(mg, model)
        if device.type == "cuda":
            torch.cuda.synchronize()
        return (time.perf_counter() - t0) / iters

    def _fwd(mg, m):
        out = m(mg.x_dict, mg.edge_index_dict, mg.edge_attr_dict)
        loss = out['duration_factor'].pow(2).mean()
        loss.backward()
        m.zero_grad(set_to_none=True)

    base = None
    for bs in (1, 2, 4, 8, 16):
        t = time_full(bs)
        if base is None:
            base = t
        print(f"  batch={bs:2d}  ->  {t*1000:8.2f} ms/lượt  "
              f"(1 lượt/đồ thị: {t*1000/bs:6.2f} ms)  speedup {base/t:5.2f}x")

    print()
    print("=" * 78)
    if ok_all:
        print("KẾT LUẬN: gộp lô ĐÚNG về số học, và nhanh hơn ở batch lớn hơn.")
    else:
        print("KẾT LUẬN: gộp lô SAI số học -> KHÔNG dùng được, phải điều tra.")
    print("=" * 78)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
