"""
Split Utilities: Stratified Graph-Level K-Fold Partitioning with Strict Zero Leakage
=====================================================================================
Ensures identical data partitions across:
- Proposed HGT model (train_universal_pipeline.py)
- Ablation experiments (run_controlled_ablation.py)
- Predictive baselines (predictive_baselines.py)
- Statistical validation (statistical_validation.py)
"""

import json
import os
from typing import List, Tuple, Dict, Any, Optional


def get_stratified_folds_balanced(
    task_counts: List[int],
    mean_delays: Optional[List[float]] = None,
    n_splits: int = 10,
    seed: int = 42,
) -> List[List[int]]:
    """Chia fold cân bằng cả SỐ TASK và DELAY TRUNG BÌNH (snake round-robin).

    Sắp dự án theo delay giảm dần rồi rải kiểu con rắn (0..k-1, k-1..0) để các dự án
    delay lớn rơi vào các fold khác nhau; số dự án mỗi fold chênh nhau tối đa 1.
    """
    n_projects = len(task_counts)
    if mean_delays is None or len(mean_delays) != n_projects:
        return get_stratified_folds(task_counts, n_splits=n_splits, seed=seed)

    order = sorted(range(n_projects), key=lambda i: (-float(mean_delays[i]), -int(task_counts[i]), i))
    folds: List[List[int]] = [[] for _ in range(n_splits)]
    for pos, i in enumerate(order):
        cycle, r = divmod(pos, n_splits)
        j = r if cycle % 2 == 0 else n_splits - 1 - r
        folds[j].append(i)
    return folds


def get_stratified_folds(
    task_counts: List[int],
    n_splits: int = 10,
    seed: int = 42
) -> List[List[int]]:
    """
    Partitions projects into `n_splits` balanced folds stratified by task count.
    Uses deterministic round-robin assignment after sorting by project size (#tasks).
    
    Args:
        task_counts: List of integer task counts for each project index.
        n_splits: Number of outer cross-validation folds (default: 10).
        seed: Random seed (for deterministic behavior if needed, sorting is deterministic).
        
    Returns:
        List of lists containing project indices for each fold.
    """
    n_projects = len(task_counts)
    sorted_pairs = sorted(zip(task_counts, list(range(n_projects))), key=lambda x: x[0])
    folds: List[List[int]] = [[] for _ in range(n_splits)]
    for i, (_, orig_idx) in enumerate(sorted_pairs):
        folds[i % n_splits].append(orig_idx)
    return folds


def get_train_val_test(
    folds: List[List[int]],
    fold_idx: int,
    task_counts: List[int]
) -> Tuple[List[int], List[int], List[int]]:
    """
    Extracts disjoint (Train, Val, Test) project indices for a given fold index.
    
    Outer Test = folds[fold_idx] (~20% of projects)
    Pool = remaining folds (~80% of projects)
    Validation = every 7th project in sorted pool (~15% of pool, ~12% overall)
    Train = pool \\ val (~85% of pool, ~68% overall)
    
    Enforces strict zero-leakage assertions before returning.
    
    Returns:
        (train_indices, val_indices, test_indices)
    """
    n_splits = len(folds)
    test_idx = list(folds[fold_idx])
    
    # Collect training pool from other folds
    pool_idx = []
    for j in range(n_splits):
        if j != fold_idx:
            pool_idx.extend(folds[j])
            
    # Stratify pool into Train (85%) and Validation (15%) by task count
    pool_sorted = sorted(pool_idx, key=lambda idx: task_counts[idx])
    val_idx = [pool_sorted[k] for k in range(len(pool_sorted)) if k % 7 == 0]
    train_idx = [i for i in pool_sorted if i not in set(val_idx)]
    
    total_projects = len(task_counts)
    # Strict Zero-Leakage Barrier Assertions
    assert len(set(train_idx) & set(val_idx)) == 0, f"Leakage: Train & Val overlap in Fold {fold_idx + 1}!"
    assert len(set(train_idx) & set(test_idx)) == 0, f"Leakage: Train & Test overlap in Fold {fold_idx + 1}!"
    assert len(set(val_idx) & set(test_idx)) == 0, f"Leakage: Val & Test overlap in Fold {fold_idx + 1}!"
    assert len(set(train_idx) | set(val_idx) | set(test_idx)) == total_projects, (
        f"Partition integrity failed: {len(set(train_idx) | set(val_idx) | set(test_idx))} != {total_projects}"
    )
    
    return train_idx, val_idx, test_idx


def export_fold_partition(
    folds: List[List[int]],
    task_counts: List[int],
    project_ids: Optional[List[str]] = None,
    output_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Exports the exact partition mapping across all folds to a dictionary and optional JSON file.
    """
    n_splits = len(folds)
    n_projects = len(task_counts)
    if project_ids is None:
        project_ids = [f"proj_{i}" for i in range(n_projects)]
        
    partition_meta = {
        "n_projects": n_projects,
        "n_splits": n_splits,
        "seed": 42,
        "folds": {}
    }
    
    for f_idx in range(n_splits):
        train_idx, val_idx, test_idx = get_train_val_test(folds, f_idx, task_counts)
        partition_meta["folds"][f"fold_{f_idx + 1}"] = {
            "train": {
                "count": len(train_idx),
                "total_tasks": sum(task_counts[i] for i in train_idx),
                "project_indices": train_idx,
                "project_ids": [project_ids[i] for i in train_idx]
            },
            "val": {
                "count": len(val_idx),
                "total_tasks": sum(task_counts[i] for i in val_idx),
                "project_indices": val_idx,
                "project_ids": [project_ids[i] for i in val_idx]
            },
            "test": {
                "count": len(test_idx),
                "total_tasks": sum(task_counts[i] for i in test_idx),
                "project_indices": test_idx,
                "project_ids": [project_ids[i] for i in test_idx]
            }
        }
        
    if output_path:
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(partition_meta, f, indent=2)
            
    return partition_meta
