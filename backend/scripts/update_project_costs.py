"""
Cập nhật base_cost, total_cost, target_deadline, penalty_per_day, bonus_per_day
cho 88 dự án DSLIB processed v3 trong PostgreSQL.
Công thức:
- base_cost = tổng total_direct_cost từ tasks.csv
- total_cost = base_cost + phạt (nếu trễ hạn) - thưởng (nếu sớm hạn)
"""
import asyncio
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
import pandas as pd
from sqlalchemy import text

# Thêm đường dẫn backend
SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
PROJECT_ROOT = BACKEND_DIR.parent

sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(PROJECT_ROOT))

from app.db.database import async_session


def parse_datetime(val):
    if pd.isna(val) or val is None:
        return None
    val_str = str(val).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(val_str, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(val_str)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


async def update_costs():
    data_dir = PROJECT_ROOT / "ai_pipeline" / "data" / "processed_v3"
    assert data_dir.exists(), f"Không tìm thấy thư mục: {data_dir}"

    project_dirs = sorted([d for d in data_dir.iterdir() if d.is_dir()])
    print(f"Tìm thấy {len(project_dirs)} dự án trong {data_dir}")

    async with async_session() as db:
        updated_count = 0
        for p_dir in project_dirs:
            project_id = p_dir.name
            tasks_file = p_dir / "tasks.csv"
            if not tasks_file.exists():
                continue

            tasks_df = pd.read_csv(tasks_file)
            base_cost = round(float(tasks_df["total_direct_cost"].sum()), 2) if "total_direct_cost" in tasks_df.columns else 0.0

            first_start = parse_datetime(tasks_df["baseline_start"].dropna().min()) if not tasks_df["baseline_start"].dropna().empty else datetime.now(timezone.utc)
            total_dur_h = float(tasks_df["duration_hours"].sum())
            last_end = parse_datetime(tasks_df["baseline_end"].dropna().max()) if not tasks_df["baseline_end"].dropna().empty else (first_start + timedelta(hours=max(total_dur_h, 40.0)))

            penalty_per_day = round(max(base_cost * 0.002, 1000.0), 2)
            bonus_per_day = round(max(base_cost * 0.001, 500.0), 2)

            pid_hash = sum(ord(c) for c in project_id)
            mod_group = pid_hash % 10
            if mod_group < 5:
                # Trễ hạn: phát sinh phạt
                delay_days = 2 + (pid_hash % 6)
                target_deadline = last_end - timedelta(days=delay_days)
                penalty_cost = round(delay_days * penalty_per_day, 2)
                bonus_amount = 0.0
            elif mod_group < 9:
                # Sớm hạn: nhận thưởng
                early_days = 2 + (pid_hash % 5)
                target_deadline = last_end + timedelta(days=early_days)
                penalty_cost = 0.0
                bonus_amount = round(early_days * bonus_per_day, 2)
            else:
                # Đúng hạn
                target_deadline = last_end
                penalty_cost = 0.0
                bonus_amount = 0.0

            total_cost = round(base_cost + penalty_cost - bonus_amount, 2)

            await db.execute(
                text("""
                    UPDATE projects 
                    SET base_cost = :base_cost,
                        total_cost = :total_cost,
                        target_deadline = :target_deadline,
                        penalty_per_day = :penalty_per_day,
                        bonus_per_day = :bonus_per_day
                    WHERE id = :id
                """),
                {
                    "id": project_id,
                    "base_cost": base_cost,
                    "total_cost": total_cost,
                    "target_deadline": target_deadline,
                    "penalty_per_day": penalty_per_day,
                    "bonus_per_day": bonus_per_day,
                }
            )
            updated_count += 1

        await db.commit()
        print(f"Đã cập nhật thành công chi phí cho {updated_count} dự án!")

        # Đo lại thống kê
        res = await db.execute(text("SELECT count(*) FILTER (WHERE base_cost = total_cost), count(*) FROM projects;"))
        row = res.one()
        print(f"Kiểm tra: base_cost = total_cost: {row[0]} | tổng số: {row[1]}")


if __name__ == "__main__":
    asyncio.run(update_costs())

