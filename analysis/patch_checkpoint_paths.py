"""Đưa `ai_pipeline/checkpoints/hgt` lên đầu danh sách tìm checkpoint và sửa comment lỗi thời."""

import re
import sys

P = r"ai_pipeline/models/pipeline_runner.py"
s = open(P, encoding="utf-8").read()

old = '''    # Sử dụng mô hình tối ưu nhất toàn cục (hgt_best_overall_model.pt từ Fold 3 có R^2 = 0.584)
    target_filenames = ["hgt_best_overall_model.pt", "hgt_best_model_fold3.pt", "hgt_best_model_fold1.pt"]

    search_dirs = [
        os.path.join(project_root, "benchmark_full_results", "checkpoints"),
        os.path.join(project_root, "ai_pipeline", "checkpoints", "hgt"),
        os.path.join(project_root, "checkpoints", "hgt"),
        os.path.join(project_root, "ai_pipeline", "models", "moi", "checkpoints"),
        os.path.join(project_root, "ai_pipeline", "checkpoints"),
        os.path.join(project_root, "checkpoints"),
        os.path.join(os.getcwd(), "checkpoints", "hgt"),
        os.path.join(os.getcwd(), "checkpoints"),
        os.path.join(script_dir, "checkpoints", "hgt"),
        os.path.join(script_dir, "checkpoints")
    ]'''

new = '''    # Trọng số chính thức nằm trong repo tại `ai_pipeline/checkpoints/hgt/`.
    # `hgt_best_overall_model.pt` là model chọn theo val (delta MAE) trên Dataset v3 (nhãn hybrid,
    # seed 42, 10 fold); trọng số trùng fold 9. Checkpoint chứa: model_state, norm_stats,
    # feature_mean/std, config, epoch, selection — loader đọc cả norm_stats để giải chuẩn hoá.
    target_filenames = ["hgt_best_overall_model.pt", "hgt_best_model_fold3.pt", "hgt_best_model_fold1.pt"]

    search_dirs = [
        os.path.join(project_root, "ai_pipeline", "checkpoints", "hgt"),   # chính thức (đã tách khỏi benchmark)
        os.path.join(project_root, "benchmark_full_results", "checkpoints"),  # legacy
        os.path.join(project_root, "checkpoints", "hgt"),
        os.path.join(project_root, "ai_pipeline", "models", "moi", "checkpoints"),
        os.path.join(project_root, "ai_pipeline", "checkpoints"),
        os.path.join(project_root, "checkpoints"),
        os.path.join(os.getcwd(), "checkpoints", "hgt"),
        os.path.join(os.getcwd(), "checkpoints"),
        os.path.join(script_dir, "checkpoints", "hgt"),
        os.path.join(script_dir, "checkpoints")
    ]'''

assert old in s, "không khớp block search_dirs"
s = s.replace(old, new, 1)
compile(s, P, "exec")
open(P, "w", encoding="utf-8").write(s)
print("patched:", P)
