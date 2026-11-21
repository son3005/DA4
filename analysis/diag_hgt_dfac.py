"""Diagnose the HGT duration_factor path in isolation.

QUESTION
    After standardising targets, Task-Only and Bipartite reach ~95% Acc@10%, but the HGT
    hetero variants give MAE ~0.85 with the prediction pinned at the 0.1 floor. More
    epochs do not help, so it is not convergence. What does the HGT head actually output?

METHOD
    Train ONLY the dfac head (delay loss disabled) on z-score targets, for both a
    Task-Only-style model and the hetero HGT, on the same fold. Print the statistics of
    the raw model output and of the de-normalised prediction.
"""

import os
import sys

import torch
import torch.nn.functional as F

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from ai_pipeline.models.hetero_graph_builder import HeteroGraphBuilder  # noqa: E402
from ai_pipeline.models.hgt_model import HGTTaskPredictor, infer_in_channels  # noqa: E402
from scripts.run_controlled_ablation import make_bipartite_graph  # noqa: E402

PROC = os.path.join(ROOT, "ai_pipeline", "data", "processed")


def load(n, device):
    out = []
    for pid in sorted(os.listdir(PROC)):
        if len(out) >= n:
            break
        p = os.path.join(PROC, pid)
        if not os.path.isdir(p):
            continue
        try:
            g = HeteroGraphBuilder(p, standardize_features=False).build()
            if g['task'].x.size(0) > 0 and 'y' in g['task']:
                out.append(g.to(device))
        except Exception:
            pass
    return out


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    graphs = load(24, device)
    tr, te = graphs[:16], graphs[16:]
    print(f"device={device}  train={len(tr)}  test={len(te)}")

    cat = torch.cat([g['task'].y[:, 0] for g in tr])
    m, s = cat.mean().item(), cat.std().item()
    print(f"dfac stats: mean={m:.4f} std={s:.4f} min={cat.min():.4f} max={cat.max():.4f}")

    in_ch = infer_in_channels(graphs)
    print(f"in_channels={in_ch}")

    for label, builder in [
        ("HETERO HGT", lambda: HGTTaskPredictor(in_ch, hidden_dim=64, num_heads=4,
                                                num_layers=2, use_dag_residual=False).to(device)),
        ("BIPARTITE  ", lambda: HGTTaskPredictor(
            {'task': in_ch['task'], 'resource': in_ch['resource']}, hidden_dim=64,
            num_heads=4, num_layers=2,
            metadata=make_bipartite_graph(graphs[0]).metadata()).to(device)),
    ]:
        torch.manual_seed(42)
        model = builder()
        opt = torch.optim.Adam(model.parameters(), lr=5e-4)
        for ep in range(40):
            model.train()
            for g in tr:
                z = ((g['task'].y[:, 0] - m) / s).to(device)
                if label.startswith("BIPARTITE"):
                    bg = make_bipartite_graph(g).to(device)
                    out = model(bg.x_dict, bg.edge_index_dict, bg.edge_attr_dict)
                else:
                    out = model(g.x_dict, g.edge_index_dict, g.edge_attr_dict)
                p = out['duration_factor']
                if p.size(0) != z.size(0):
                    print(f"  [{label}] SHAPE MISMATCH model={tuple(p.shape)} target={tuple(z.shape)}")
                    break
                opt.zero_grad()
                F.smooth_l1_loss(p, z).backward()
                opt.step()

        model.eval()
        with torch.no_grad():
            g = te[0]
            z = ((g['task'].y[:, 0] - m) / s).to(device)
            if label.startswith("BIPARTITE"):
                bg = make_bipartite_graph(g).to(device)
                out = model(bg.x_dict, bg.edge_index_dict, bg.edge_attr_dict)
            else:
                out = model(g.x_dict, g.edge_index_dict, g.edge_attr_dict)
            p = out['duration_factor']
            denorm = (p * s + m).clamp(min=0.1)
            tgt = g['task'].y[:, 0]
            print(f"\n[{label}]  z-target mean={z.mean():.3f} std={z.std():.3f}")
            print(f"  model OUTPUT  mean={p.mean():.3f} std={p.std():.3f} "
                  f"min={p.min():.3f} max={p.max():.3f}   <-- should be ~0 mean, ~1 std")
            print(f"  DE-NORM pred  mean={denorm.mean():.3f} min={denorm.min():.3f}")
            print(f"  TARGET raw    mean={tgt.mean():.3f} min={tgt.min():.3f}")
            print(f"  => MAE={F.l1_loss(denorm.cpu(), tgt.cpu()):.4f}   "
                  f"Acc@10%={(  ((denorm.cpu()-tgt.cpu()).abs()/tgt.cpu()<=0.10).float().mean()*100):.2f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
