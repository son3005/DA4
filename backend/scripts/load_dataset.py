"""
Script nạp toàn diện Dataset DSLIB (processed_v5) vào PostgreSQL
================================================================
Theo EXEC_PLAN_DB_BE_FE_V5.md (Phase 5):
1. Đọc tasks.csv, resources.csv, task_resources.csv, logic.csv, agenda.json.
2. Ánh xạ cột chuẩn theo schema DB v5 (init-v5.sql) — tasks 13 cột, resources 11 cột, projects 15 cột.
3. Không insert cột generated total_direct_cost (DB tự động tính toán).
4. Không đọc các cột cũ: labor, material, equipment, project_type.
5. Hỗ trợ --reset, --dry-run, --verify, --verify-only.
6. Mỗi project chạy trong 1 transaction an toàn, tự rollback nếu lỗi.
"""

import os
import sys
import json
import argparse
import asyncio
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional

import pandas as pd
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Thêm đường dẫn backend vào sys.path để import app
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.db.database import async_session, engine


def parse_datetime(val: Any) -> Optional[datetime]:
    """Chuyển đổi an toàn chuỗi ngày tháng sang naive datetime (không múi giờ)."""
    if val is None or pd.isna(val):
        return None
    val_str = str(val).strip()
    if not val_str or val_str.lower() in ("none", "nan", "nat"):
        return None
    try:
        dt = pd.to_datetime(val_str).to_pydatetime()
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    except Exception:
        return None


def get_size_bucket(total_cost: float, n_tasks: int, project_dir: Path) -> str:
    """Lấy size_bucket từ meta.json hoặc suy ra từ chi phí và số task."""
    meta_path = project_dir / "meta.json"
    if meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                m = json.load(f)
                b = m.get("size_bucket")
                if b in ("S", "M", "L", "XL"):
                    return b
        except Exception:
            pass
    cost = float(total_cost or 0)
    tasks = int(n_tasks or 0)
    if cost >= 1e8 or tasks >= 200:
        return "XL"
    if cost >= 1e7 or tasks >= 100:
        return "L"
    if cost >= 1e6 or tasks >= 40:
        return "M"
    return "S"


async def clean_project(session: AsyncSession, project_id: str):
    """Xóa dữ liệu cũ của 1 dự án (idempotent qua CASCADE)."""
    await session.execute(text("DELETE FROM task_resources WHERE project_id = :pid"), {"pid": project_id})
    await session.execute(text("DELETE FROM task_logic WHERE project_id = :pid"), {"pid": project_id})
    await session.execute(text("DELETE FROM tasks WHERE project_id = :pid"), {"pid": project_id})
    await session.execute(text("DELETE FROM resources WHERE project_id = :pid"), {"pid": project_id})
    await session.execute(text("DELETE FROM project_calendars WHERE project_id = :pid"), {"pid": project_id})
    await session.execute(text("DELETE FROM projects WHERE id = :pid"), {"pid": project_id})


async def load_single_project(
    session: AsyncSession,
    project_dir: Path,
    reset: bool = False,
    dry_run: bool = False
) -> Dict[str, Any]:
    """Đọc dữ liệu 1 dự án từ đĩa và nạp vào DB."""
    project_id = project_dir.name

    tasks_path = project_dir / "tasks.csv"
    res_path = project_dir / "resources.csv"
    tr_path = project_dir / "task_resources.csv"
    logic_path = project_dir / "logic.csv"
    agenda_path = project_dir / "agenda.json"

    # Kiểm tra đủ file
    missing = [f.name for f in [tasks_path, res_path, tr_path, logic_path, agenda_path] if not f.exists()]
    if missing:
        raise FileNotFoundError(f"Dự án {project_id} thiếu các file: {missing}")

    # Đọc dữ liệu
    tasks_df = pd.read_csv(tasks_path)
    res_df = pd.read_csv(res_path)
    tr_df = pd.read_csv(tr_path)
    logic_df = pd.read_csv(logic_path)
    with open(agenda_path, "r", encoding="utf-8") as f:
        agenda_data = json.load(f)

    num_tasks = len(tasks_df)
    num_res = len(res_df)
    num_tr = len(tr_df)
    num_logic = len(logic_df)

    # Tính base_cost = tổng total_direct_cost
    if "total_direct_cost" in tasks_df.columns:
        base_cost = round(float(tasks_df["total_direct_cost"].sum()), 2)
    else:
        r_sum = tasks_df["resource_cost"].sum() if "resource_cost" in tasks_df.columns else 0.0
        f_sum = tasks_df["fixed_cost"].sum() if "fixed_cost" in tasks_df.columns else 0.0
        v_sum = tasks_df["variable_cost"].sum() if "variable_cost" in tasks_df.columns else 0.0
        base_cost = round(float(r_sum + f_sum + v_sum), 2)

    counts = {
        "project_id": project_id,
        "tasks": num_tasks,
        "resources": num_res,
        "task_resources": num_tr,
        "task_logic": num_logic,
        "base_cost": base_cost,
    }

    if dry_run:
        return counts

    # Bắt đầu Transaction cho project
    async with session.begin_nested():
        if reset:
            await clean_project(session, project_id)

        # 1. Chuẩn bị metadata_json
        task_meta = {}
        for _, row in tasks_df.iterrows():
            t_id = str(row["task_id"])
            wbs_val = str(row.get("wbs", "")).strip()
            id_src = "numeric_id" if (not wbs_val or wbs_val.lower() == "nan" or project_id in ('C2023-01', 'C2023-02', 'C2023-05')) else "wbs"
            start_rule_val = str(row.get("start_rule", "value")).strip() or "value"

            task_meta[t_id] = {
                "wbs": row.get("wbs"),
                "id_source": id_src,
                "start_rule": start_rule_val,
                "optimistic_duration": row.get("optimistic_duration"),
                "most_probable_duration": row.get("most_probable_duration"),
                "pessimistic_duration": row.get("pessimistic_duration"),
                "pert_mean": row.get("pert_mean"),
                "pert_std": row.get("pert_std"),
                "in_degree": row.get("in_degree"),
                "out_degree": row.get("out_degree"),
                "topological_depth": row.get("topological_depth"),
                "num_resources_required": row.get("num_resources_required"),
                "total_resource_quantity": row.get("total_resource_quantity"),
                "avg_resource_scarcity": row.get("avg_resource_scarcity"),
                "uncertainty_ratio": row.get("uncertainty_ratio"),
                "cost_rate_per_hour": row.get("cost_rate_per_hour"),
                "resource_cost": row.get("resource_cost"),
                "fixed_cost": row.get("fixed_cost"),
                "variable_cost": row.get("variable_cost"),
                "total_direct_cost": row.get("total_direct_cost"),
            }

        res_meta = {}
        for _, row in res_df.iterrows():
            r_id = str(row["resource_id"])
            res_meta[r_id] = {
                "cost_use": row.get("cost_use"),
                "rate_source": row.get("rate_source"),
                "capacity_source": row.get("capacity_source"),
            }

        project_meta = {
            "source": "DSLIB_processed_v5",
            "agenda": agenda_data,
            "task_metadata": task_meta,
            "resource_metadata": res_meta,
        }

        # v5: KHÔNG bịa deadline/penalty/bonus. Người dùng nhập sau qua UI/API.
        # total_cost = chi phí thực từ dataset (bằng base_cost), không trộn phạt/thưởng.
        target_deadline = None
        penalty_per_day = 0.0
        bonus_per_day = 0.0
        total_cost = round(base_cost, 2)
        counts["total_cost"] = total_cost

        size_bucket = get_size_bucket(total_cost, num_tasks, project_dir)

        # 2. INSERT projects (Dataset v5 - 15 cột)
        await session.execute(
            text("""
                INSERT INTO projects (
                    id, project_name, status, target_deadline,
                    penalty_per_day, bonus_per_day, base_cost, total_cost,
                    num_tasks, num_edges, size_bucket, data_version, metadata_json
                ) VALUES (
                    :id, :name, :status, :deadline,
                    :penalty, :bonus, :base_cost, :total_cost,
                    :num_tasks, :num_edges, :size_bucket, :data_version, :metadata_json
                )
            """),
            {
                "id": project_id,
                "name": f"Dự án {project_id}",
                "status": "Planning",
                "deadline": target_deadline,
                "penalty": penalty_per_day,
                "bonus": bonus_per_day,
                "base_cost": base_cost,
                "total_cost": total_cost,
                "num_tasks": num_tasks,
                "num_edges": num_logic,
                "size_bucket": size_bucket,
                "data_version": "v5",
                "metadata_json": json.dumps(project_meta, ensure_ascii=False)
            }
        )

        # 3. INSERT project_calendars
        working_hours = agenda_data.get("working_hours", [])
        working_days = agenda_data.get("working_days", [])
        work_hours_count = sum(1 for wh in working_hours if isinstance(wh, dict) and wh.get("work") == "Yes")
        work_days_count = sum(1 for wd in working_days if isinstance(wd, dict) and wd.get("work") == "Yes")
        h_day = float(work_hours_count if work_hours_count > 0 else 8.0)
        h_week = float(h_day * (work_days_count if work_days_count > 0 else 5))

        weekly_sched = {
            "working_days": working_days if working_days else ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
            "working_hours": working_hours,
            "daily_shifts": agenda_data.get("daily_shifts", []),
        }
        holidays_list = agenda_data.get("holidays", [])

        await session.execute(
            text("""
                INSERT INTO project_calendars (project_id, weekly_schedule, holidays_list, hours_per_day, hours_per_week)
                VALUES (:pid, :weekly, :holidays, :h_day, :h_week)
            """),
            {
                "pid": project_id,
                "weekly": json.dumps(weekly_sched),
                "holidays": json.dumps(holidays_list),
                "h_day": h_day,
                "h_week": h_week
            }
        )

        # 4. INSERT resources (Dataset v5 - 11 cột)
        for _, row in res_df.iterrows():
            r_id = str(row["resource_id"]).strip()
            r_name = str(row.get("name", row.get("resource_name", r_id))).strip()
            r_type = str(row.get("type", "Renewable")).strip()
            avail_str = str(row.get("availability", "")).strip() if pd.notna(row.get("availability")) else None
            
            cap_val = float(row["capacity"]) if ("capacity" in row and pd.notna(row["capacity"])) else None
            c_use = float(row.get("cost_use", 0.0) or 0.0)
            c_unit = float(row.get("cost_unit", row.get("unit_cost", 0.0)) or 0.0)

            await session.execute(
                text("""
                    INSERT INTO resources (
                        project_id, resource_id, name, type,
                        availability, capacity, cost_use, cost_unit
                    ) VALUES (
                        :pid, :rid, :name, :type,
                        :availability, :capacity, :cost_use, :cost_unit
                    )
                """),
                {
                    "pid": project_id,
                    "rid": r_id,
                    "name": r_name,
                    "type": r_type,
                    "availability": avail_str,
                    "capacity": cap_val,
                    "cost_use": c_use,
                    "cost_unit": c_unit,
                }
            )

        # 5. INSERT tasks (Dataset v5 - 13 cột: total_direct_cost là GENERATED STORED)
        for _, row in tasks_df.iterrows():
            t_id = str(row["task_id"]).strip()
            t_name = str(row.get("task_name", t_id)).strip()
            wbs_val = str(row["wbs"]).strip() if ("wbs" in row and pd.notna(row["wbs"])) else None
            b_start = parse_datetime(row.get("baseline_start"))
            dur_h = max(0.1, float(row.get("duration_hours", 8.0) or 8.0))

            res_c = float(row.get("resource_cost", 0.0) or 0.0)
            fix_c = float(row.get("fixed_cost", 0.0) or 0.0)
            var_c = float(row.get("variable_cost", 0.0) or 0.0)

            await session.execute(
                text("""
                    INSERT INTO tasks (
                        project_id, task_id, task_name, wbs, baseline_start,
                        duration_hours, resource_cost, fixed_cost, variable_cost, is_crashable
                    ) VALUES (
                        :pid, :tid, :name, :wbs, :start,
                        :dur, :res_cost, :fix_cost, :var_cost, :is_crashable
                    )
                """),
                {
                    "pid": project_id,
                    "tid": t_id,
                    "name": t_name,
                    "wbs": wbs_val,
                    "start": b_start,
                    "dur": dur_h,
                    "res_cost": res_c,
                    "fix_cost": fix_c,
                    "var_cost": var_c,
                    "is_crashable": bool(row.get("is_crashable", True)) if pd.notna(row.get("is_crashable", True)) else True,
                }
            )

        # 6. INSERT task_logic
        for _, row in logic_df.iterrows():
            pred = str(row["predecessor_id"]).strip()
            succ = str(row["successor_id"]).strip()
            dep_type = str(row.get("dependency_type", "FS")).strip() or "FS"
            lag_h = float(row.get("lag_hours", 0.0) or 0.0)

            await session.execute(
                text("""
                    INSERT INTO task_logic (
                        project_id, predecessor_id, successor_id, dependency_type, lag_hours
                    ) VALUES (
                        :pid, :pred, :succ, :dtype, :lag
                    )
                """),
                {
                    "pid": project_id,
                    "pred": pred,
                    "succ": succ,
                    "dtype": dep_type,
                    "lag": lag_h,
                }
            )

        # 7. INSERT task_resources
        seen_tr_pairs = set()
        valid_task_ids = set(tasks_df["task_id"].astype(str).str.strip())
        for _, row in tr_df.iterrows():
            t_id = str(row["task_id"]).strip()
            r_id = str(row["resource_id"]).strip()
            req_qty = float(row.get("request_quantity", row.get("quantity", 1.0)) or 1.0)

            # Trường hợp rename duplicate task (ví dụ C2023-01_50 -> C2023-01_50#2)
            if (t_id, r_id) in seen_tr_pairs and f"{t_id}#2" in valid_task_ids and (f"{t_id}#2", r_id) not in seen_tr_pairs:
                t_id = f"{t_id}#2"

            if (t_id, r_id) in seen_tr_pairs:
                continue
            seen_tr_pairs.add((t_id, r_id))

            await session.execute(
                text("""
                    INSERT INTO task_resources (
                        project_id, task_id, resource_id, request_quantity
                    ) VALUES (
                        :pid, :tid, :rid, :qty
                    )
                """),
                {
                    "pid": project_id,
                    "tid": t_id,
                    "rid": r_id,
                    "qty": req_qty,
                }
            )

    return counts


async def verify_project(session: AsyncSession, project_dir: Path) -> bool:
    """Đối chiếu số liệu DB với CSV của 1 dự án."""
    project_id = project_dir.name
    tasks_df = pd.read_csv(project_dir / "tasks.csv")
    res_df = pd.read_csv(project_dir / "resources.csv")
    tr_df = pd.read_csv(project_dir / "task_resources.csv")
    logic_df = pd.read_csv(project_dir / "logic.csv")

    exp_tasks = len(tasks_df)
    exp_res = len(res_df)
    exp_tr = len(tr_df)
    exp_logic = len(logic_df)

    res_p = await session.execute(text("SELECT count(*) FROM projects WHERE id = :pid"), {"pid": project_id})
    has_p = res_p.scalar() == 1

    res_t = await session.execute(text("SELECT count(*) FROM tasks WHERE project_id = :pid"), {"pid": project_id})
    act_tasks = res_t.scalar()

    res_r = await session.execute(text("SELECT count(*) FROM resources WHERE project_id = :pid"), {"pid": project_id})
    act_res = res_r.scalar()

    res_l = await session.execute(text("SELECT count(*) FROM task_logic WHERE project_id = :pid"), {"pid": project_id})
    act_logic = res_l.scalar()

    res_tr = await session.execute(text("SELECT count(*) FROM task_resources WHERE project_id = :pid"), {"pid": project_id})
    act_tr = res_tr.scalar()

    ok = (has_p and act_tasks == exp_tasks and act_res == exp_res and act_logic == exp_logic and act_tr == exp_tr)
    status_str = "OK" if ok else "LỆCH"
    print(f"[{status_str}] {project_id:12} | Tasks: {act_tasks:3}/{exp_tasks:3} | Res: {act_res:2}/{exp_res:2} | Logic: {act_logic:3}/{exp_logic:3} | TR: {act_tr:3}/{exp_tr:3}")
    return ok


async def main():
    parser = argparse.ArgumentParser(description="Nạp dữ liệu DSLIB processed_v5 vào PostgreSQL")
    parser.add_argument("--data-dir", default="ai_pipeline/data/processed_v5", help="Đường dẫn thư mục dataset processed_v5")
    parser.add_argument("--project", default=None, help="Mã dự án cần nạp (ví dụ C2011-07)")
    parser.add_argument("--all", action="store_true", help="Nạp toàn bộ 87 dự án")
    parser.add_argument("--reset", action="store_true", help="Xóa dữ liệu cũ của project trước khi nạp")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ đếm, không ghi vào DB")
    parser.add_argument("--verify", action="store_true", help="Kiểm tra đối chiếu DB và CSV sau khi nạp")
    parser.add_argument("--verify-only", action="store_true", help="Chỉ đối chiếu DB và CSV mà không nạp lại dữ liệu")

    args = parser.parse_args()

    # Tìm đường dẫn tuyệt đối của data-dir
    data_dir = Path(args.data_dir)
    if not data_dir.is_absolute():
        data_dir = (BACKEND_DIR / data_dir).resolve()
        if not data_dir.exists():
            data_dir = (BACKEND_DIR.parent / args.data_dir).resolve()

    if not data_dir.exists():
        print(f"Lỗi: Không tìm thấy thư mục dữ liệu tại: {data_dir}", file=sys.stderr)
        sys.exit(1)

    # Thu thập danh sách dự án
    if args.project:
        project_dirs = [data_dir / args.project]
        if not project_dirs[0].exists():
            print(f"Lỗi: Không tìm thấy dự án {args.project} trong {data_dir}", file=sys.stderr)
            sys.exit(1)
    elif args.all:
        project_dirs = sorted([d for d in data_dir.iterdir() if d.is_dir()])
    else:
        print("Vui lòng chỉ định --project <ID> hoặc --all để thực thi. Dùng --help để xem chi tiết.", file=sys.stderr)
        sys.exit(1)

    print("=" * 80)
    print("GLPO DATASET LOADER — NẠP DỮ LIỆU DSLIB V5 VÀO POSTGRESQL")
    print(f"Thư mục nguồn : {data_dir}")
    print(f"Số lượng dự án : {len(project_dirs)}")
    print(f"Chế độ         : {'DRY-RUN (Không ghi)' if args.dry_run else 'GHI THỰC TẾ'} | Reset: {args.reset}")
    print("=" * 80)

    total_tasks = 0
    total_res = 0
    total_tr = 0
    total_logic = 0
    errors = []

    if not args.verify_only:
        async with async_session() as session:
            for idx, p_dir in enumerate(project_dirs, 1):
                try:
                    counts = await load_single_project(session, p_dir, reset=args.reset, dry_run=args.dry_run)
                    if not args.dry_run:
                        await session.commit()
                    total_tasks += counts["tasks"]
                    total_res += counts["resources"]
                    total_tr += counts["task_resources"]
                    total_logic += counts["task_logic"]

                    if idx % 10 == 0 or idx == len(project_dirs) or len(project_dirs) == 1:
                        cost_val = counts.get('total_cost', counts.get('base_cost', 0.0))
                        print(f"[{idx:2}/{len(project_dirs):2}] {p_dir.name:12} -> Tasks: {counts['tasks']:3} | Res: {counts['resources']:2} | Logic: {counts['task_logic']:3} | TR: {counts['task_resources']:3} | Cost: ${cost_val:,.2f}")
                except Exception as e:
                    if not args.dry_run:
                        await session.rollback()
                    print(f"[ERROR] Dự án {p_dir.name} thất bại: {e}", file=sys.stderr)
                    errors.append((p_dir.name, str(e)))

        print("=" * 80)
        print(f"TỔNG KẾT NẠP DỮ LIỆU:")
        print(f"  - Tổng dự án xử lý thành công: {len(project_dirs) - len(errors)} / {len(project_dirs)}")
        print(f"  - Tổng Tasks                  : {total_tasks:,}")
        print(f"  - Tổng Resources              : {total_res:,}")
        print(f"  - Tổng Task Resources         : {total_tr:,}")
        print(f"  - Tổng Dependency Edges       : {total_logic:,}")
        if errors:
            print(f"  - LỖI ({len(errors)} dự án) : {[e[0] for e in errors]}")
        print("=" * 80)

        if errors:
            sys.exit(1)

    # Kiểm tra Verify nếu được yêu cầu
    if (args.verify or args.verify_only) and not args.dry_run:
        print("\nBẮT ĐẦU ĐỐI CHIẾU DỮ LIỆU (VERIFY CSV vs DB)...")
        print("-" * 80)
        verify_failed = 0
        async with async_session() as session:
            for p_dir in project_dirs:
                ok = await verify_project(session, p_dir)
                if not ok:
                    verify_failed += 1

            # Kiểm tra task mồ côi
            orphan_res = await session.execute(
                text("SELECT count(*) FROM tasks t LEFT JOIN projects p ON t.project_id = p.id WHERE p.id IS NULL")
            )
            orphan_count = orphan_res.scalar()
            print(f"Số task mồ côi (không thuộc project nào): {orphan_count}")

        print("-" * 80)
        if verify_failed == 0 and orphan_count == 0:
            print(">>> KẾT QUẢ: TẤT CẢ DỮ LIỆU ĐỐI CHIẾU KHỚP 100%! ĐẠT YÊU CẦU! <<<")
        else:
            print(f">>> CẢNH BÁO: Có {verify_failed} dự án lệch hoặc {orphan_count} task mồ côi! <<<", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
