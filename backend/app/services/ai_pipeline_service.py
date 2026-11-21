"""
GLPO AI Pipeline Orchestrator Service
======================================
Thư mục: backend/app/services/ai_pipeline_service.py

Mô tả:
  Thực thi quy trình 4 bước huấn luyện / chạy mô phỏng AI Pipeline hoàn chỉnh:
    Bước 1: Xuất CSDL dự án ra thư mục chuẩn (/ai_pipeline/data/processed/{project_code}/)
    Bước 2: Đưa thư mục chuẩn đó vào xử lý qua AI Pipeline (HGT GNN + Monte Carlo CPM + CP-SAT Pareto Solver)
    Bước 3: Xuất kết quả & tập phương án Pareto Frontier lưu trực tiếp vào CSDL PostgreSQL
    Bước 4: Xóa thư mục chuẩn tạm để giữ sạch hệ thống.
"""

import sys
import shutil
import asyncio
import json
import os
from functools import partial
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, Set
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, desc, text
import pandas as pd

from app.core.errors import PipelineFailed
from app.core.logging import get_logger
from app.models.ai import AIPipelineRun, ParetoSolution
from app.models.project import AppProject
from app.db.database import async_session
from app.services.dataset_sync import export_project_dataset
from app.services.project_service import get_project_by_identifier
from ai_pipeline.models.config import PipelineConfig

try:
    from ai_pipeline.models.pipeline_runner import run_new_pipeline
except (ImportError, OSError, Exception):
    run_new_pipeline = None

logger = get_logger(__name__)


def _parse_datetime(value):
    """Chuẩn hoá chuỗi ISO từ AI pipeline thành datetime cho cột PostgreSQL."""
    if isinstance(value, datetime):
        return value
    if not value:
        return None
    txt = str(value).strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(txt).replace(tzinfo=None)
    except ValueError:
        return None


def _convert_numpy(obj):
    import numpy as np
    if isinstance(obj, dict):
        return {k: _convert_numpy(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_convert_numpy(v) for v in obj]
    elif isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return _convert_numpy(obj.tolist())
    return obj


async def run_ai_pipeline_workflow(
    db: AsyncSession,
    project_id_or_code: str,
    mc_iterations: int = 10000,
    pareto_count: int = 5,
    target_deadline: Optional[str] = None,
    penalty_per_day: float = 0.0,
    bonus_per_day: float = 0.0,
    addres_efficiency: float = 0.7
) -> Dict[str, Any]:
    """
    Thực thi toàn bộ Quy trình 4 bước của AI Pipeline.
    """
    project = await get_project_by_identifier(db, project_id_or_code)
    project_code = project.id

    # Tạo bản ghi theo dõi AI Pipeline Run trong PostgreSQL
    run_obj = AIPipelineRun(
        project_id=project.id,
        status="Running",
        penalty_per_day=penalty_per_day,
        bonus_per_day=bonus_per_day,
        mc_iterations=mc_iterations,
        pareto_count=pareto_count,
        created_at=datetime.utcnow()
    )
    db.add(run_obj)
    await db.commit()
    await db.refresh(run_obj)

    project_dir = None
    try:
        # BƯỚC 1: Xuất CSDL dự án ra thư mục chuẩn
        print(f"\n================================================================================")
        print(f"[AI WORKFLOW Step 1/4] Xuất CSDL dự án {project_code} ra thư mục chuẩn...")
        print(f"================================================================================")
        from pathlib import Path as _Path
        _prod_root = _Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))) / "ai_pipeline" / "data" / "production"
        project_dir = await export_project_dataset(db, project_code, target_dir=_prod_root / project_code)

        # BƯỚC 2: Đưa thư mục chuẩn đó vào xử lý qua AI Pipeline
        if run_new_pipeline is None:
            raise PipelineFailed("AI Pipeline runner is unavailable (missing dependencies such as PyTorch).")

        print(f"\n[AI WORKFLOW Step 2/4] Đưa thư mục chuẩn vào xử lý qua AI + OR + MC-CPM Pipeline...")
        # Chính sách chi phí nén: scale theo quy mô dự án để Pareto có độ dốc
        _base_cost = float(project.total_cost or project.base_cost or 0.0)
        _hours_hint = max(1.0, float(project.num_tasks or 1) * 8.0)
        _pipeline_cfg = PipelineConfig.default()
        _pipeline_cfg.solver.crash_penalty_per_hour = max(0.1, _base_cost * 0.05 / _hours_hint)
        _pipeline_cfg.solver.crash_penalty_per_task = max(0.1, _base_cost * 0.0005)
        _pipeline_cfg.solver.addres_efficiency = float(addres_efficiency or 0.7)
        loop = asyncio.get_running_loop()
        raw_results = await loop.run_in_executor(
            None,
            partial(
                run_new_pipeline,
                project_id=project_code,
                mc_iterations=mc_iterations,
                pareto_count=pareto_count,
                target_deadline=target_deadline,
                penalty_per_day=penalty_per_day,
                bonus_per_day=bonus_per_day,
                data_dir=str(_prod_root),
                config=_pipeline_cfg,
                output_json=False
            )
        )
        safe_results = _convert_numpy(raw_results)

        # BƯỚC 3: Xuất kết quả & lưu vào Database PostgreSQL
        print(f"\n[AI WORKFLOW Step 3/4] Ghi nhận kết quả tối ưu & Pareto Frontier vào CSDL PostgreSQL...")
        run_obj.status = "Completed"
        run_obj.finished_at = datetime.utcnow()
        run_obj.ai_predictions = safe_results.get("ai_predictions", {})
        run_obj.mc_results = safe_results.get("mc_results", {})

        pareto_list = safe_results.get("pareto_options") or safe_results.get("pareto_solutions", [])
        for idx, sol in enumerate(pareto_list, 1):
            ps = ParetoSolution(
                run_id=run_obj.id,
                option_name=sol.get("option_name", f"Option {idx}"),
                option_index=idx,
                makespan_hours=float(sol.get("makespan_hours", 0.0)),
                finish_datetime=_parse_datetime(sol.get("finish_datetime")),
                base_project_cost=float(sol.get("base_project_cost", 0.0)),
                penalty_cost=float(sol.get("penalty_cost", 0.0)),
                bonus_amount=float(sol.get("bonus_amount", 0.0)),
                total_cost=float(sol.get("total_cost", 0.0)),
                risk_pct=float(sol.get("risk_pct", 0.0)),
                tasks_schedule=sol.get("tasks", sol.get("tasks_schedule", {}))
            )
            db.add(ps)

        await db.commit()
        await db.refresh(run_obj)
        print(f"   ✓ Đã lưu thành công {len(pareto_list)} phương án Pareto Frontier vào Database (Run ID: {run_obj.id})!")

        # BƯỚC 3.5: Dọn dẹp Garbage Collection (Giữ lại tối đa 3 lần chạy gần nhất cho dự án này)
        try:
            q = select(AIPipelineRun.id).where(AIPipelineRun.project_id == project_code).order_by(desc(AIPipelineRun.created_at))
            result = await db.execute(q)
            run_ids = [row[0] for row in result.all()]
            
            if len(run_ids) > 3:
                ids_to_delete = run_ids[3:]
                print(f"   [Cleanup] Hệ thống phát hiện {len(run_ids)} lần chạy cho dự án {project_code}. Đang dọn dẹp {len(ids_to_delete)} lần chạy cũ nhất...")
                
                # Xóa dữ liệu cũ từ bảng pareto_solutions trước
                del_ps = delete(ParetoSolution).where(ParetoSolution.run_id.in_(ids_to_delete))
                await db.execute(del_ps)
                
                # Xóa các pipeline run từ bảng ai_pipeline_runs
                del_run = delete(AIPipelineRun).where(AIPipelineRun.id.in_(ids_to_delete))
                await db.execute(del_run)
                
                await db.commit()
                print(f"   ✓ Đã dọn dẹp xong dữ liệu rác, tối ưu hóa dung lượng Database!")
        except Exception as cleanup_err:
            logger.warning("Lỗi trong quá trình dọn rác Database: %s", cleanup_err, exc_info=True)
            # Dù lỗi cleanup cũng không được làm crash tiến trình chính

        return {
            "run_id": run_obj.id,
            "project_id": project_code,
            "status": "Completed",
            "pareto_solutions": pareto_list,
            "pareto_options": pareto_list,
            "mc_summary": safe_results.get("mc_results", {}).get("summary", {})
        }

    except Exception as e:
        logger.exception("AI pipeline workflow execution failed: %s", e)
        await db.rollback()
        try:
            failed_run = await db.get(AIPipelineRun, run_obj.id)
            if failed_run is not None:
                failed_run.status = "Failed"
                failed_run.error_message = str(e)[:2000]
                failed_run.finished_at = datetime.utcnow()
                await db.commit()
        except Exception:
            await db.rollback()
        raise PipelineFailed(f"AI pipeline workflow error: {str(e)}") from e

    finally:
        # BƯỚC 4: Xóa thư mục chuẩn để làm sạch hệ thống
        if project_dir and Path(project_dir).exists():
            print(f"\n[AI WORKFLOW Step 4/4] Dọn dẹp & Xóa thư mục chuẩn tạm ({project_dir}) cho sạch hệ thống...")
            shutil.rmtree(project_dir, ignore_errors=True)
            print(f"   ✓ Đã dọn dẹp sạch sẽ toàn bộ thư mục chuẩn tạm!")


# ==============================================================================
# REAL-TIME SIMULATION STREAM & BACKGROUND RUNNER
# ==============================================================================

class SimulationEventManager:
    """Quản lý các kết nối SSE Stream (Pub/Sub Event Manager trong Bộ nhớ)."""
    def __init__(self):
        self.subscribers: Dict[int, Set[asyncio.Queue]] = {}

    def subscribe(self, project_id: int) -> asyncio.Queue:
        if project_id not in self.subscribers:
            self.subscribers[project_id] = set()
        queue = asyncio.Queue()
        self.subscribers[project_id].add(queue)
        return queue

    def unsubscribe(self, project_id: int, queue: asyncio.Queue):
        if project_id in self.subscribers:
            self.subscribers[project_id].discard(queue)
            if not self.subscribers[project_id]:
                del self.subscribers[project_id]

    def publish(self, project_id: int, event: Dict[str, Any]):
        if project_id in self.subscribers:
            for q in list(self.subscribers[project_id]):
                try:
                    q.put_nowait(event)
                except Exception as e:
                    logger.debug("Failed to put event into SSE queue: %s", e)


simulation_event_manager = SimulationEventManager()


async def _export_project_data(project_id: str, db_session: AsyncSession, base_dir: str):
    """
    Xuất dữ liệu từ PostgreSQL ra thư mục runtime của AI Pipeline (/ai_pipeline/data/production/{project_id}/).
    Tích hợp Adapter chuyển đổi schema DB -> AI (§4.5 trong PLAN_FULLSYSTEM_TEST.md):
    - Đầy đủ 18 features cho tasks.csv (labor_cost, equipment_cost, total_direct_cost, PERT, Topo...).
    - Đầy đủ 6 features cho resources.csv (resource_id, capacity, is_human, ot_multi, max_ot_day...).
    - Khôi phục agenda.json từ project_calendars cho WorkingCalendarEngine.
    """
    processed_dir = os.path.join(base_dir, "ai_pipeline", "data", "production", str(project_id))
    if os.path.exists(processed_dir) and not os.path.isdir(processed_dir):
        os.remove(processed_dir)
    os.makedirs(processed_dir, exist_ok=True)

    # 1. Đọc project metadata & calendar
    proj_query = text("SELECT metadata_json FROM projects WHERE id = :pid")
    proj_res = await db_session.execute(proj_query, {"pid": project_id})
    proj_row = proj_res.fetchone()
    db_type = "CON"
    proj_meta = proj_row[0] if proj_row and proj_row[0] else {}
    if isinstance(proj_meta, str):
        try:
            proj_meta = json.loads(proj_meta)
        except Exception:
            proj_meta = {}
    task_meta_dict = proj_meta.get("task_metadata", {})
    res_meta_dict = proj_meta.get("resource_metadata", {})

    # 2. Xuất tasks.csv kèm adapter schema cho AI
    tasks_query = text("SELECT * FROM tasks WHERE project_id = :pid")
    tasks_res = await db_session.execute(tasks_query, {"pid": project_id})
    df_tasks = pd.DataFrame(tasks_res.mappings().all())

    if df_tasks.empty:
        df_tasks = pd.DataFrame(columns=["task_id", "task_name", "duration_hours"])
    else:
        # Ánh xạ tên cột chi phí chuẩn cho AI pipeline (Dataset v5)
        df_tasks["resource_cost"] = df_tasks["resource_cost"].astype(float) if "resource_cost" in df_tasks.columns else 0.0
        df_tasks["fixed_cost"] = df_tasks["fixed_cost"].astype(float) if "fixed_cost" in df_tasks.columns else 0.0
        df_tasks["variable_cost"] = df_tasks["variable_cost"].astype(float) if "variable_cost" in df_tasks.columns else 0.0
        df_tasks["total_direct_cost"] = df_tasks["total_direct_cost"].astype(float) if "total_direct_cost" in df_tasks.columns else 0.0

        # Khôi phục các cột PERT, Topo và Provenance từ metadata_json
        for _, row in df_tasks.iterrows():
            t_id = str(row["task_id"])
            m = task_meta_dict.get(t_id, {})
            dur = float(row.get("duration_hours", 8.0) or 8.0)

            df_tasks.loc[df_tasks["task_id"] == t_id, "optimistic_duration"] = float(m.get("optimistic_duration", dur * 0.8) or dur * 0.8)
            df_tasks.loc[df_tasks["task_id"] == t_id, "most_probable_duration"] = float(m.get("most_probable_duration", dur) or dur)
            df_tasks.loc[df_tasks["task_id"] == t_id, "pessimistic_duration"] = float(m.get("pessimistic_duration", dur * 1.5) or dur * 1.5)
            df_tasks.loc[df_tasks["task_id"] == t_id, "pert_mean"] = float(m.get("pert_mean", dur) or dur)
            df_tasks.loc[df_tasks["task_id"] == t_id, "pert_std"] = float(m.get("pert_std", dur * 0.1) or dur * 0.1)

            df_tasks.loc[df_tasks["task_id"] == t_id, "in_degree"] = float(m.get("in_degree", 1.0) or 1.0)
            df_tasks.loc[df_tasks["task_id"] == t_id, "out_degree"] = float(m.get("out_degree", 1.0) or 1.0)
            df_tasks.loc[df_tasks["task_id"] == t_id, "topological_depth"] = float(m.get("topological_depth", 1.0) or 1.0)
            df_tasks.loc[df_tasks["task_id"] == t_id, "num_resources_required"] = float(m.get("num_resources_required", 1.0) or 1.0)
            df_tasks.loc[df_tasks["task_id"] == t_id, "total_resource_quantity"] = float(m.get("total_resource_quantity", 1.0) or 1.0)
            df_tasks.loc[df_tasks["task_id"] == t_id, "avg_resource_scarcity"] = float(m.get("avg_resource_scarcity", 1.0) or 1.0)
            df_tasks.loc[df_tasks["task_id"] == t_id, "uncertainty_ratio"] = float(m.get("uncertainty_ratio", 0.2) or 0.2)
            df_tasks.loc[df_tasks["task_id"] == t_id, "cost_rate_per_hour"] = float(m.get("cost_rate_per_hour", 50.0) or 50.0)
            df_tasks.loc[df_tasks["task_id"] == t_id, "fixed_cost"] = float(m.get("fixed_cost", 0.0) or 0.0)

    df_tasks.to_csv(os.path.join(processed_dir, "tasks.csv"), index=False)

    # 3. Xuất logic.csv
    logic_query = text(
        "SELECT predecessor_id, successor_id, dependency_type, lag_hours FROM task_logic WHERE project_id = :pid"
    )
    logic_res = await db_session.execute(logic_query, {"pid": project_id})
    df_logic = pd.DataFrame(logic_res.mappings().all())
    if df_logic.empty:
        df_logic = pd.DataFrame(columns=["predecessor_id", "successor_id", "dependency_type", "lag_hours"])
    df_logic.to_csv(os.path.join(processed_dir, "logic.csv"), index=False)

    # 4. Xuất resources.csv kèm adapter cột cho AI (Dataset v5)
    res_query = text(
        "SELECT id, resource_id, name, type, cost_unit, capacity, cost_use FROM resources WHERE project_id = :pid"
    )
    res_res = await db_session.execute(res_query, {"pid": project_id})
    df_res = pd.DataFrame(res_res.mappings().all())

    if df_res.empty:
        df_res = pd.DataFrame(columns=["resource_id", "resource_name", "unit_cost", "capacity", "is_human", "ot_multi", "max_ot_day"])
    else:
        # Cung cấp đầy đủ các cột mà HeteroGraphBuilder và structural_features mong đợi
        df_res["resource_name"] = df_res["name"]
        df_res["unit_cost"] = df_res["cost_unit"].astype(float) if "cost_unit" in df_res.columns else 0.0
        df_res["capacity"] = df_res["capacity"].fillna(1.0).astype(float) if "capacity" in df_res.columns else 1.0
        df_res["is_human"] = (df_res["type"].astype(str).str.lower() != "equipment").astype(int)
        from ai_pipeline.models.config import PipelineConfig as _PipelineConfig
        _solver_policy = _PipelineConfig.default().solver
        df_res["ot_multi"] = float(_solver_policy.ot_tier2_multiplier)
        df_res["max_ot_day"] = float(_solver_policy.ot_max_hours_per_day)

        # Khôi phục metadata tài nguyên
        for _, row in df_res.iterrows():
            r_id = str(row["resource_id"])
            rm = res_meta_dict.get(r_id, {})
            df_res.loc[df_res["resource_id"] == r_id, "cost_use"] = float(rm.get("cost_use", 0.0) or 0.0)
            df_res.loc[df_res["resource_id"] == r_id, "rate_source"] = str(rm.get("rate_source", "observed"))
            df_res.loc[df_res["resource_id"] == r_id, "capacity_source"] = str(rm.get("capacity_source", "observed"))

    df_res.to_csv(os.path.join(processed_dir, "resources.csv"), index=False)

    # 5. Xuất task_resources.csv
    tr_query = text(
        "SELECT tr.task_id, tr.resource_id, tr.request_quantity FROM task_resources tr WHERE tr.project_id = :pid"
    )
    tr_res = await db_session.execute(tr_query, {"pid": project_id})
    df_tr = pd.DataFrame(tr_res.mappings().all())
    if df_tr.empty:
        df_tr = pd.DataFrame(columns=["task_id", "resource_id", "request_quantity"])
    df_tr.to_csv(os.path.join(processed_dir, "task_resources.csv"), index=False)

    # 6. Xuất agenda.json từ project_calendars
    cal_query = text("SELECT weekly_schedule, holidays_list FROM project_calendars WHERE project_id = :pid")
    cal_res = await db_session.execute(cal_query, {"pid": project_id})
    cal_row = cal_res.fetchone()

    agenda_out = {
        "project_id": str(project_id),
        "working_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
        "daily_shifts": [{"start_time": "08:00", "end_time": "12:00", "hours": 4.0}, {"start_time": "13:00", "end_time": "17:00", "hours": 4.0}],
        "holidays": [],
        "hours_per_day": 8.0,
        "hours_per_week": 40.0
    }
    if cal_row and cal_row[0]:
        sched = cal_row[0] if isinstance(cal_row[0], dict) else json.loads(cal_row[0])
        agenda_out["working_days"] = sched.get("working_days", agenda_out["working_days"])
        agenda_out["daily_shifts"] = sched.get("daily_shifts", agenda_out["daily_shifts"])
        agenda_out["hours_per_day"] = float(sched.get("hours_per_day", 8.0))
        agenda_out["hours_per_week"] = float(sched.get("hours_per_week", 40.0))
    if cal_row and cal_row[1]:
        hols = cal_row[1] if isinstance(cal_row[1], list) else json.loads(cal_row[1])
        agenda_out["holidays"] = hols

    with open(os.path.join(processed_dir, "agenda.json"), "w", encoding="utf-8") as f:
        json.dump(agenda_out, f, indent=2)

    # 7. Xuất project_meta.json
    try:
        type_map = {
            "ITLG": "it_logistics",
            "CON": "civil_construction",
            "PRO": "professional_services",
        }
        ai_project_type = type_map.get(db_type, "it_logistics")

        meta_data = {
            "project_id": str(project_id),
            "db_type": db_type,
            "project_type": ai_project_type,
        }
        with open(os.path.join(processed_dir, "project_meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta_data, f, indent=2)
    except Exception as e:
        logger.warning("Failed to export project_meta.json: %s", e, exc_info=True)


async def _run_ai_pipeline(project_id: str, project_type: str, db_session: AsyncSession):
    p_id = project_id
    simulation_event_manager.publish(p_id, {"status": "Simulating", "message": "Đang chuẩn bị dữ liệu giả lập AI..."})

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
    ai_script_path = os.path.join(base_dir, "ai_pipeline", "models", "pipeline_runner.py")
    output_file = os.path.join(
        base_dir, "ai_pipeline", "data", "production", str(project_id), f"output_{project_id}_main.json"
    )

    await _export_project_data(project_id, db_session, base_dir)
    simulation_event_manager.publish(p_id, {"status": "Simulating", "message": "Khởi tạo tiến trình Python AI..."})

    try:
        ai_cmd = [
            sys.executable,
            ai_script_path,
            "--project_id",
            str(project_id),
            "--output_json",
            output_file,
        ]
        process = await asyncio.create_subprocess_exec(
            *ai_cmd,
            cwd=base_dir,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stderr_chunks = []

        async def read_stderr():
            async for chunk in process.stderr:
                stderr_chunks.append(chunk.decode("utf-8", errors="replace"))

        stderr_task = asyncio.create_task(read_stderr())

        async for line in process.stdout:
            line_str = line.decode("utf-8", errors="replace").strip()
            print(line_str)
            if "[BƯỚC" in line_str:
                simulation_event_manager.publish(
                    p_id, {"status": "Simulating", "message": line_str, "progress": line_str}
                )
                project = await db_session.get(AppProject, p_id)
                if project:
                    current_metadata = project.metadata_json or {}
                    new_metadata = dict(current_metadata)
                    new_metadata["simulation_progress"] = line_str
                    project.metadata_json = new_metadata
                    await db_session.commit()

        await process.wait()
        await stderr_task
        stderr_text = "".join(stderr_chunks)

        if os.path.exists(output_file):
            with open(output_file, "r", encoding="utf-8") as f:
                simulation_results = json.load(f)

            project = await db_session.get(AppProject, p_id)
            if project:
                current_metadata = project.metadata_json or {}
                new_metadata = dict(current_metadata)
                new_metadata["simulation_results"] = simulation_results
                project.metadata_json = new_metadata
                project.status = "Planning"
                await db_session.commit()
                print(f"✅ AI Simulation completed for Project {project_id}.")
                simulation_event_manager.publish(
                    p_id, {"status": "Planning", "message": "Chạy giả lập AI và tối ưu hóa thành công!"}
                )
        else:
            print(f"⚠️ AI Simulation finished but output file not found: {output_file}")
            print(f"STDERR: {stderr_text}")
            await _restore_project_status(
                project_id, db_session, "Error", error_msg=stderr_text or "Output file not found"
            )

    except Exception as e:
        logger.exception("Unexpected Error in AI Simulation: %s", e)
        await db_session.rollback()
        try:
            await _restore_project_status(project_id, db_session, "Error", error_msg=str(e))
        except Exception as e2:
            logger.exception("Could not restore status: %s", e2)


async def _restore_project_status(project_id: str, db_session: AsyncSession, status: str, error_msg: str = None):
    p_id = project_id
    project = await db_session.get(AppProject, p_id)
    if project:
        project.status = status
        if error_msg:
            current_metadata = project.metadata_json or {}
            new_metadata = dict(current_metadata)
            new_metadata["simulation_error"] = error_msg
            project.metadata_json = new_metadata
        await db_session.commit()
        simulation_event_manager.publish(
            p_id, {"status": status, "message": "Giả lập AI thất bại!", "error": error_msg}
        )


async def run_simulation_background(project_id: str, project_type: str):
    """Entrypoint để FastAPI gọi BackgroundTasks."""
    async with async_session() as db:
        await _run_ai_pipeline(project_id, project_type, db)

