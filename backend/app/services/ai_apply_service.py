"""
GLPO Backend - AI Apply Service
===============================
Chứa các logic nghiệp vụ lưu trữ & áp dụng kết quả AI Pipeline vào CSDL:
- Áp dụng phương án Pareto Frontier vào Task / Project
- Khôi phục tiến độ gốc (Baseline)
- Truy vấn lịch sử các phiên chạy AI Pipeline Runs
- Tính toán & cập nhật chi phí mô phỏng (Simulate)
"""
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from app.core.errors import NotFound, ValidationFailed, PipelineFailed, AppError
from app.core.logging import get_logger
from app.models import Task, TaskResource, AppProject
from app.models.ai import AIPipelineRun
from app.services.project_service import get_project_by_identifier

logger = get_logger(__name__)

# Dead import guarded for cost_model
try:
    from ai_pipeline.data import cost_model
except ImportError:
    cost_model = None


async def get_pipeline_runs(db: AsyncSession, project_id: str) -> List[Dict[str, Any]]:
    """Lấy danh sách các phiên mô phỏng AI Pipeline của dự án."""
    project = await get_project_by_identifier(db, project_id)
    stmt = (
        select(AIPipelineRun)
        .where(AIPipelineRun.project_id == project.id)
        .order_by(AIPipelineRun.id.desc())
    )
    result = await db.execute(stmt)
    runs = list(result.scalars().all())

    data = []
    for r in runs:
        data.append({
            "id": r.id,
            "project_id": r.project_id,
            "status": r.status,
            "pareto_count": r.pareto_count,
            "created_at": r.created_at,
        })
    return data


async def simulate_project_costs(db: AsyncSession, project_id: str) -> Dict[str, Any]:
    """Chạy mô phỏng AI (Cost Model) cho một dự án cụ thể."""
    if cost_model is None:
        raise PipelineFailed("cost_model module is not available in ai_pipeline")

    project = await get_project_by_identifier(db, project_id)

    tasks_query = await db.execute(
        select(Task).where(Task.project_id == project.id)
    )
    tasks = list(tasks_query.scalars().all())

    if not tasks:
        raise ValidationFailed("Dự án chưa có công việc nào.")

    tasks_data = []
    res_data = []

    for t in tasks:
        tasks_data.append({
            "task_id": t.id,
            "project_id": t.project_id,
            "task_name": t.task_name,
            "duration_months": t.duration_months,
            "duration_weeks": t.duration_weeks,
            "duration_days": t.duration_days,
            "duration_hours": t.duration_hours,
            "overtime_hours": t.overtime_hours,
            "lag_time": t.lag_time,
            "complexity": t.complexity,
            "weather_contingency": t.weather_contingency,
            "rework_risk": t.rework_risk,
        })

        for r in t.resources:
            res_data.append({
                "task_id": t.id,
                "resource_id": r.resource_id,
                "request_quantity": r.request_quantity,
            })

    df_tasks = pd.DataFrame(tasks_data)
    df_res = pd.DataFrame(res_data)

    df_targets = cost_model.calculate_costs_for_dataframe(df_tasks, df_res, "CON")
    targets_dict = df_targets.set_index("task_id").to_dict(orient="index")

    total_project_base_cost = 0.0
    total_project_final_cost = 0.0

    for t in tasks:
        if t.id in targets_dict:
            td = targets_dict[t.id]
            t.base_cost = td.get("base_cost", 0.0)
            t.total_cost = td.get("total_cost", 0.0)
            t.risk_factor = td.get("risk_factor", 1.0)

            total_project_base_cost += t.base_cost
            total_project_final_cost += t.total_cost

    project.base_cost = total_project_base_cost
    project.total_cost = total_project_final_cost

    await db.commit()
    return {
        "project_id": project.id,
        "base_cost": total_project_base_cost,
        "total_cost": total_project_final_cost,
    }


async def apply_pareto_option(
    db: AsyncSession,
    project_id: str,
    option_index: int,
    option_name: Optional[str] = None,
    makespan_hours: Optional[float] = None,
    total_cost: Optional[float] = None,
    tasks_schedule: Optional[dict] = None,
) -> Dict[str, Any]:
    """Áp dụng Lịch trình Phương án Pareto Tối ưu được chọn vào CSDL Dự án."""
    try:
        project = await get_project_by_identifier(db, project_id)
        if not project:
            raise NotFound("Dự án", project_id)

        stmt = select(Task).where(Task.project_id == project.id)
        res = await db.execute(stmt)
        db_tasks = list(res.scalars().all())

        task_map = {}
        for t in db_tasks:
            str_id = str(t.id)
            str_tid = str(t.task_id) if t.task_id else ""
            task_map[str_id] = t
            if str_tid:
                task_map[str_tid] = t
                parts = str_tid.replace("T-", "").split("_")
                if len(parts) > 0:
                    task_map[parts[-1]] = t

        updated_count = 0
        tasks_sched = tasks_schedule or {}

        task_starts = [t.baseline_start for t in db_tasks if t.baseline_start]
        base_start_dt = min(task_starts) if task_starts else datetime(2010, 1, 1, 8, 0, 0)

        proj_meta = dict(project.metadata_json or {})
        orig_baselines = proj_meta.get("original_task_baselines", {})
        if not orig_baselines:
            orig_baselines = {}
            for t in db_tasks:
                t_key = str(t.task_id or t.id)
                orig_baselines[t_key] = {
                    "duration_hours": float(t.duration_hours or 0.0),
                    "baseline_start": t.baseline_start.isoformat() if t.baseline_start else None,
                }
            proj_meta["original_task_baselines"] = orig_baselines

        modified_task_ids = []
        task_details_map = {}

        for t_key, s_data in tasks_sched.items():
            if isinstance(s_data, dict):
                tid_in_data = str(s_data.get("task_id", ""))
                matched_task = (
                    task_map.get(str(t_key))
                    or task_map.get(tid_in_data)
                    or task_map.get(str(t_key).replace("T-", "").split("_")[-1])
                    or task_map.get(tid_in_data.replace("T-", "").split("_")[-1])
                )
                if matched_task:
                    t_canon_id = str(matched_task.task_id or matched_task.id)
                    old_dur = orig_baselines.get(t_canon_id, {}).get(
                        "duration_hours", float(matched_task.duration_hours or 0.0)
                    )

                    new_dur = (
                        float(s_data["duration_hours"])
                        if ("duration_hours" in s_data and s_data["duration_hours"] is not None)
                        else float(matched_task.duration_hours or 0.0)
                    )
                    matched_task.duration_hours = new_dur

                    if "start_hours" in s_data and s_data["start_hours"] is not None:
                        offset_hrs = float(s_data["start_hours"])
                        matched_task.baseline_start = base_start_dt + timedelta(hours=offset_hrs)
                        matched_task.baseline_end = matched_task.baseline_start + timedelta(hours=new_dur)

                    ot_cost = float(s_data.get("overtime_cost", s_data.get("overtime", 0.0)) or 0.0)
                    ot_hours_per_day = float(
                        s_data.get("overtime_hours_per_day", s_data.get("overtime_hours", 0.0)) or 0.0
                    )

                    matched_task.overtime = ot_cost

                    is_crashed = (
                        (new_dur < old_dur - 0.01)
                        or (ot_cost > 0)
                        or (ot_hours_per_day > 0)
                        or (s_data.get("crashing_strategy", "Normal") != "Normal")
                        or (s_data.get("extra_workers", 0) > 0)
                        or s_data.get("is_ai_optimized", False)
                    )

                    if is_crashed:
                        modified_task_ids.append(str(matched_task.task_id))
                        modified_task_ids.append(str(matched_task.id))
                        task_details_map[t_canon_id] = {
                            "old_duration": old_dur,
                            "new_duration": new_dur,
                            "base_effort_hours": s_data.get("base_effort_hours", old_dur),
                            "assigned_workers": s_data.get("assigned_workers", 1),
                            "extra_workers": s_data.get("extra_workers", 0),
                            "crashing_strategy": s_data.get("crashing_strategy", "Normal"),
                            "overtime_hours_per_day": ot_hours_per_day,
                            "overtime_cost": ot_cost,
                            "labor_ot_premium": s_data.get("labor_ot_premium", 0),
                            "equipment_ot_extra": s_data.get("equipment_ot_extra", 0),
                            "energy_ot_extra": s_data.get("energy_ot_extra", 0),
                            "added_resources_cost": s_data.get("added_resources_cost", 0),
                            "baseline_start": s_data.get("baseline_start"),
                            "baseline_end": s_data.get("baseline_end"),
                            "ot_resource_breakdown": s_data.get("ot_resource_breakdown", []),
                            "added_resources_detail": s_data.get("added_resources_detail", []),
                            "is_crashed": True,
                        }
                    updated_count += 1

        proj_meta["applied_option"] = option_name or f"Phương án {option_index + 1}"
        proj_meta["applied_task_ids"] = list(set(modified_task_ids))
        proj_meta["applied_task_details"] = task_details_map
        project.metadata_json = proj_meta
        flag_modified(project, "metadata_json")

        if total_cost is not None:
            project.total_cost = total_cost

        await db.commit()

        return {
            "project_id": project.id,
            "updated_tasks": updated_count,
            "modified_crashed_tasks": len(set(modified_task_ids)),
            "option_index": option_index,
        }
    except AppError:
        raise
    except Exception as e:
        logger.exception("Apply pareto failed: %s", e)
        raise PipelineFailed(str(e)) from e


async def restore_project_baseline(db: AsyncSession, project_id: str) -> Dict[str, Any]:
    """Khôi phục dữ liệu ban đầu (Baseline) của Dự án từ bản sao lưu bảo vệ."""
    try:
        project = await get_project_by_identifier(db, project_id)
        if not project:
            raise NotFound("Dự án", project_id)

        stmt = select(Task).where(Task.project_id == project.id)
        res = await db.execute(stmt)
        db_tasks = list(res.scalars().all())

        proj_meta = dict(project.metadata_json or {})
        orig_baselines = proj_meta.get("original_task_baselines", {})

        restored_count = 0
        for t in db_tasks:
            t_key = str(t.task_id or t.id)
            orig = orig_baselines.get(t_key)
            if orig:
                if "duration_hours" in orig and orig["duration_hours"] is not None:
                    t.duration_hours = float(orig["duration_hours"])
                if "baseline_start" in orig:
                    st_val = orig["baseline_start"]
                    t.baseline_start = datetime.fromisoformat(st_val) if st_val else None
                t.overtime = 0.0
                restored_count += 1

        proj_meta.pop("applied_option", None)
        proj_meta.pop("applied_task_ids", None)
        proj_meta.pop("applied_task_details", None)
        project.metadata_json = proj_meta
        flag_modified(project, "metadata_json")

        project.total_cost = project.base_cost

        await db.commit()

        return {"project_id": project.id, "restored_tasks": restored_count}
    except AppError:
        raise
    except Exception as e:
        logger.exception("Restore baseline failed: %s", e)
        raise PipelineFailed(str(e)) from e

