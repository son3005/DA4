"""
Script kiểm thử tự động toàn diện Phase T7: Data Integrity Verification
Theo tài liệu docs/PLAN_FULLSYSTEM_TEST.md (§3 T7)

Kiểm tra:
1. Apply Pareto không tạo task rác:
   - Đếm SELECT count(*) FROM tasks WHERE project_id='C2011-07' trước và sau khi Apply Pareto.
2. Restore Baseline khớp 100% với CSV v3 gốc:
   - So sánh duration_hours trong CSDL sau khi restore với tasks.csv gốc trong ai_pipeline/data/processed_v3/C2011-07/tasks.csv.
3. Không bản ghi mồ côi sau khi xoá dự án (Cascade Delete Integrity):
   - Tạo 1 dự án thử nghiệm đầy đủ tasks, resources, task_logic, task_resources, calendars, ai_pipeline_runs, pareto_solutions.
   - Xóa dự án thử nghiệm.
   - Quét kiểm tra mọi bảng con xem có bản ghi mồ côi nào không.
4. Trường projects.num_tasks và projects.num_edges khớp 100% số lượng thực tế:
   - Quét toàn bộ 88 dự án DSLIB trong DB, JOIN với bảng tasks và task_logic để kiểm chứng.
"""

import sys
import json
import asyncio
from pathlib import Path
import pandas as pd
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Đảm bảo đường dẫn backend nằm trong sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(PROJECT_ROOT))

from app.db.database import async_session
from app.models.project import AppProject, ProjectCalendar, Resource, TaskLogic, TaskResource
from app.models.task import Task
from app.models.ai import AIPipelineRun, ParetoSolution
from app.services.ai_apply_service import apply_pareto_option, restore_project_baseline


def log_header(title):
    print("\n" + "=" * 80)
    print(f">>> {title}")
    print("=" * 80)


async def test_1_no_garbage_tasks(db: AsyncSession):
    log_header("TEST 1: Apply Pareto không tạo task rác (project C2011-07)")
    
    # 1. Đếm trước khi apply
    q_count = text("SELECT count(*) FROM tasks WHERE project_id = 'C2011-07'")
    res = await db.execute(q_count)
    count_before = res.scalar()
    print(f"- Số lượng tasks trước khi Apply: {count_before}")
    
    # Lấy 1 phương án Pareto từ DB
    q_sol = text("SELECT tasks_schedule, makespan_hours, total_cost, option_name FROM pareto_solutions ORDER BY id DESC LIMIT 1")
    res_sol = await db.execute(q_sol)
    sol_row = res_sol.first()
    
    if sol_row and sol_row[0]:
        tasks_sched, ms, tc, opt_name = sol_row
        print(f"- Đang áp dụng phương án '{opt_name}'...")
        await apply_pareto_option(
            db=db,
            project_id="C2011-07",
            option_index=0,
            option_name=opt_name,
            makespan_hours=ms,
            total_cost=tc,
            tasks_schedule=tasks_sched
        )
    else:
        print("- ⚠️ Không tìm thấy pareto_solution trong DB, dùng dummy schedule để kiểm chứng...")
        dummy_sched = {f"C2011-07_{t}": {"duration_hours": 10.0} for t in range(count_before)}
        await apply_pareto_option(
            db=db,
            project_id="C2011-07",
            option_index=0,
            tasks_schedule=dummy_sched
        )

    # 2. Đếm sau khi apply
    res = await db.execute(q_count)
    count_after = res.scalar()
    print(f"- Số lượng tasks sau khi Apply: {count_after}")
    
    # Khôi phục lại baseline
    await restore_project_baseline(db, "C2011-07")
    
    assert count_before == count_after, f"Số lượng tasks bị thay đổi: {count_before} != {count_after}"
    print(f"✅ ĐẠT: Số lượng tasks không đổi ({count_before} tasks), không sinh task rác.")
    return True, f"{count_before} tasks (không đổi)"


async def test_2_restore_matches_csv(db: AsyncSession):
    log_header("TEST 2: Restore Baseline khớp 100% với CSV v3 gốc (C2011-07)")
    
    # Khôi phục baseline
    await restore_project_baseline(db, "C2011-07")
    
    # Đọc CSDL
    q = text("SELECT task_id, duration_hours FROM tasks WHERE project_id = 'C2011-07'")
    res = await db.execute(q)
    db_tasks = {row[0]: float(row[1]) for row in res.all()}
    
    # Đọc CSV gốc
    csv_file = PROJECT_ROOT / "ai_pipeline" / "data" / "processed_v3" / "C2011-07" / "tasks.csv"
    assert csv_file.exists(), f"Không tìm thấy file CSV gốc: {csv_file}"
    df = pd.read_csv(csv_file)
    csv_tasks = {}
    for _, row in df.iterrows():
        tid = str(row["task_id"])
        # Nếu task_id không có prefix project_id
        if not tid.startswith("C2011-07"):
            tid = f"C2011-07_{tid}"
        dur = float(row.get("duration_hours", row.get("most_probable_duration", 0.0)))
        csv_tasks[tid] = dur

    print(f"- Tổng số tasks trong CSDL: {len(db_tasks)}")
    print(f"- Tổng số tasks trong CSV v3 gốc: {len(csv_tasks)}")
    
    mismatches = []
    for tid, csv_dur in csv_tasks.items():
        if tid in db_tasks:
            db_dur = db_tasks[tid]
            if abs(db_dur - csv_dur) > 0.01:
                mismatches.append((tid, csv_dur, db_dur))
        else:
            mismatches.append((tid, csv_dur, "MISSING_IN_DB"))

    if mismatches:
        print(f"❌ Phát hiện {len(mismatches)} task lệch giá trị:")
        for m in mismatches[:5]:
            print(f"   Task {m[0]}: CSV={m[1]} vs DB={m[2]}")
        return False, f"{len(mismatches)} task lệch"
    else:
        print(f"✅ ĐẠT: 100% {len(csv_tasks)} tasks khớp tuyệt đối thời lượng gốc với CSV v3!")
        return True, f"100% {len(csv_tasks)} tasks khớp"


async def test_3_cascade_delete_integrity(db: AsyncSession):
    log_header("TEST 3: Kiểm tra toàn vẹn Cascade Delete (Không mồ côi sau khi xoá dự án)")
    
    test_pid = "PRJ-TEMP-INTEGRITY-TEST"
    
    # Dọn dẹp nếu đã tồn tại từ trước
    await db.execute(text(f"DELETE FROM projects WHERE id = '{test_pid}'"))
    await db.commit()
    
    print(f"- Đang tạo dự án thử nghiệm '{test_pid}' kèm toàn bộ quan hệ con...")
    p = AppProject(
        id=test_pid,
        project_name="Dự án kiểm định Cascade Delete",
        project_type="CON",
        status="Planning"
    )
    db.add(p)
    await db.flush()
    
    # Thêm 2 tasks (không truyền id để DB SERIAL tự tăng)
    t1 = Task(task_id="T1", project_id=test_pid, task_name="Task 1", duration_hours=10)
    t2 = Task(task_id="T2", project_id=test_pid, task_name="Task 2", duration_hours=15)
    db.add_all([t1, t2])
    await db.flush()
    
    # Thêm 1 resource (không truyền id để DB SERIAL tự tăng)
    r1 = Resource(resource_id="R1", project_id=test_pid, name="Worker 1", type="Human", max_availability=5.0)
    db.add(r1)
    await db.flush()
    
    # Thêm 1 logic edge
    l1 = TaskLogic(project_id=test_pid, predecessor_id="T1", successor_id="T2")
    db.add(l1)
    
    # Thêm 1 task_resource
    tr1 = TaskResource(project_id=test_pid, task_id="T1", resource_id="R1", request_quantity=2.0)
    db.add(tr1)
    
    # Thêm 1 calendar
    cal = ProjectCalendar(
        project_id=test_pid,
        weekly_schedule={"hours_per_day": 8, "hours_per_week": 40},
        holidays_list=[]
    )
    db.add(cal)
    
    # Thêm 1 pipeline run + pareto solution
    run = AIPipelineRun(project_id=test_pid, status="Completed")
    db.add(run)
    await db.flush()
    
    ps = ParetoSolution(
        run_id=run.id,
        option_index=1,
        option_name="Opt 1",
        makespan_hours=25.0,
        base_project_cost=4000.0,
        total_cost=5000.0,
        risk_pct=15.0,
    )
    db.add(ps)
    await db.commit()
    print("  ✓ Đã chèn đầy đủ bản ghi thử nghiệm ở 7 bảng liên quan.")
    
    # Tiến hành XÓA dự án thử nghiệm
    print(f"- Đang xóa dự án '{test_pid}'...")
    await db.execute(text(f"DELETE FROM projects WHERE id = '{test_pid}'"))
    await db.commit()
    print("  ✓ Đã thực hiện lệnh DELETE trên bảng projects.")
    
    # Kiểm tra toàn bộ các bảng con xem có bản ghi mồ côi không
    tables_to_check = [
        ("tasks", "project_id NOT IN (SELECT id FROM projects)"),
        ("resources", "project_id NOT IN (SELECT id FROM projects)"),
        ("task_logic", "project_id NOT IN (SELECT id FROM projects)"),
        ("task_resources", "project_id NOT IN (SELECT id FROM projects)"),
        ("project_calendars", "project_id NOT IN (SELECT id FROM projects)"),
        ("ai_pipeline_runs", "project_id NOT IN (SELECT id FROM projects)"),
        ("pareto_solutions", "run_id NOT IN (SELECT id FROM ai_pipeline_runs)"),
    ]
    
    orphans = {}
    total_orphans = 0
    for tbl, condition in tables_to_check:
        q_chk = text(f"SELECT count(*) FROM {tbl} WHERE {condition}")
        res = await db.execute(q_chk)
        c = res.scalar()
        orphans[tbl] = c
        total_orphans += c
        print(f"  - Bảng `{tbl}`: {c} bản ghi mồ côi")
        
    assert total_orphans == 0, f"Phát hiện {total_orphans} bản ghi mồ côi sau khi xoá dự án!"
    print("✅ ĐẠT: Cơ chế ON DELETE CASCADE hoạt động hoàn hảo, 0 bản ghi mồ côi trên toàn hệ thống.")
    return True, "0 bản ghi mồ côi (100% Cascade)"


async def test_4_num_tasks_num_edges_consistency(db: AsyncSession):
    log_header("TEST 4: projects.num_tasks & num_edges khớp 100% thực tế (88 dự án)")
    
    sql = text("""
        SELECT 
            p.id,
            p.project_name,
            p.num_tasks AS recorded_tasks,
            COALESCE(t.real_tasks, 0) AS real_tasks,
            p.num_edges AS recorded_edges,
            COALESCE(l.real_edges, 0) AS real_edges
        FROM projects p
        LEFT JOIN (
            SELECT project_id, count(*) AS real_tasks 
            FROM tasks 
            GROUP BY project_id
        ) t ON p.id = t.project_id
        LEFT JOIN (
            SELECT project_id, count(*) AS real_edges 
            FROM task_logic 
            GROUP BY project_id
        ) l ON p.id = l.project_id
        ORDER BY p.id;
    """)
    
    res = await db.execute(sql)
    rows = res.all()
    print(f"- Tổng số dự án được kiểm tra: {len(rows)}")
    
    task_mismatches = []
    edge_mismatches = []
    
    for r in rows:
        pid, name, rec_t, real_t, rec_e, real_e = r
        if rec_t != real_t:
            task_mismatches.append((pid, rec_t, real_t))
        if rec_e != real_e:
            edge_mismatches.append((pid, rec_e, real_e))

    print(f"- Dự án lệch số task (num_tasks vs count(tasks)): {len(task_mismatches)}")
    print(f"- Dự án lệch số edge (num_edges vs count(task_logic)): {len(edge_mismatches)}")
    
    if task_mismatches:
        for m in task_mismatches[:3]:
            print(f"  ⚠️ Task mismatch {m[0]}: recorded={m[1]} vs real={m[2]}")
    if edge_mismatches:
        for m in edge_mismatches[:3]:
            print(f"  ⚠️ Edge mismatch {m[0]}: recorded={m[1]} vs real={m[2]}")

    assert len(task_mismatches) == 0, f"Có {len(task_mismatches)} dự án lệch num_tasks!"
    assert len(edge_mismatches) == 0, f"Có {len(edge_mismatches)} dự án lệch num_edges!"
    
    print(f"✅ ĐẠT: Toàn bộ {len(rows)} dự án khớp tuyệt đối 100% cả num_tasks và num_edges!")
    return True, f"100% {len(rows)} dự án khớp tuyệt đối"


async def main():
    print("\n" + "=" * 80)
    print("BẮT ĐẦU KIỂM ĐỊNH TOÀN VẸN DỮ LIỆU PHASE T7 (DATA INTEGRITY)")
    print("=" * 80)
    
    results = {}
    async with async_session() as db:
        results["1. Apply Pareto không tạo task rác"] = await test_1_no_garbage_tasks(db)
        results["2. Restore Baseline khớp 100% CSV v3 gốc"] = await test_2_restore_matches_csv(db)
        results["3. Toàn vẹn Cascade Delete (0 mồ côi)"] = await test_3_cascade_delete_integrity(db)
        results["4. num_tasks & num_edges khớp thực tế"] = await test_4_num_tasks_num_edges_consistency(db)

    print("\n" + "=" * 80)
    print("BẢNG TỔNG KẾT NGHIỆM THU PHASE T7: DATA INTEGRITY")
    print("=" * 80)
    print(f"| {'Tiêu chí kiểm thử'.ljust(50)} | {'Đo lường'.ljust(25)} | {'Kết quả'.ljust(10)} |")
    print("|" + "-" * 52 + "|" + "-" * 27 + "|" + "-" * 12 + "|")
    
    all_ok = True
    for test_name, (ok, detail) in results.items():
        if not ok:
            all_ok = False
        st = "✅ ĐẠT" if ok else "❌ THẤT BẠI"
        print(f"| {test_name.ljust(50)} | {detail.ljust(25)} | {st.ljust(10)} |")
    print("=" * 80)
    
    if all_ok:
        print("\n>>> TẤT CẢ 4/4 TIÊU CHÍ TOÀN VẸN DỮ LIỆU T7 ĐÃ ĐẠT 100%! <<<\n")
    else:
        print("\n❌ CÓ TIÊU CHÍ THẤT BẠI TRONG PHASE T7!", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
