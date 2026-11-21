"""
AI Pipeline Runs & Pareto Solutions ORM Models
=====================================================
Thư mục: backend/app/models/ai.py
Dataset v5 Schema
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import (
    Column, String, Numeric, ForeignKey, TIMESTAMP, JSON, Text, Integer, func
)
from sqlalchemy.orm import relationship
from app.db.database import Base


class AIPipelineRun(Base):
    """
    Theo dõi các phiên chạy Mô phỏng AI Pipeline (Monte Carlo, GNN, CP-SAT).
    """
    __tablename__ = "ai_pipeline_runs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(String(100), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(50), default="Pending")  # Pending, Running, Completed, Failed
    
    target_deadline = Column(TIMESTAMP, nullable=True)
    penalty_per_day = Column(Numeric(15, 2), default=0.0)
    bonus_per_day = Column(Numeric(15, 2), default=0.0)
    mc_iterations = Column(Integer, default=10000)
    pareto_count = Column(Integer, default=5)
    overtime_multiplier = Column(Numeric(5, 2), default=1.5)
    
    model_version = Column(String(50), nullable=True)
    seed = Column(Integer, nullable=True)
    data_version = Column(String(10), default="v5")
    cost_unit = Column(Numeric(15, 2), default=1.0)

    ai_predictions = Column(JSON, default=dict)
    mc_results = Column(JSON, default=dict)
    error_message = Column(Text, nullable=True)

    created_at = Column(TIMESTAMP, server_default=func.now())
    finished_at = Column(TIMESTAMP, nullable=True)

    project = relationship("AppProject", back_populates="pipeline_runs")
    pareto_solutions = relationship("ParetoSolution", back_populates="pipeline_run", cascade="all, delete-orphan")


class ParetoSolution(Base):
    """
    Lưu trữ thông tin chi tiết từng Phương án Tối ưu Pareto Frontier.
    """
    __tablename__ = "pareto_solutions"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("ai_pipeline_runs.id", ondelete="CASCADE"), nullable=False)
    option_name = Column(String(100), nullable=False)
    option_index = Column(Integer, nullable=False)
    
    makespan_hours = Column(Numeric(10, 2), nullable=False)
    finish_datetime = Column(TIMESTAMP, nullable=True)
    base_project_cost = Column(Numeric(15, 2), nullable=False)
    penalty_cost = Column(Numeric(15, 2), default=0.0)
    bonus_amount = Column(Numeric(15, 2), default=0.0)
    total_cost = Column(Numeric(15, 2), nullable=False)
    risk_pct = Column(Numeric(5, 2), nullable=False)

    tasks_schedule = Column(JSON, default=dict)
    created_at = Column(TIMESTAMP, server_default=func.now())

    pipeline_run = relationship("AIPipelineRun", back_populates="pareto_solutions")


class TaskPrediction(Base):
    """
    Dự đoán AI cho từng Task (độ lệch tiến độ & độ bất định).
    """
    __tablename__ = "task_predictions"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("ai_pipeline_runs.id", ondelete="CASCADE"), nullable=False)
    project_id = Column(String(100), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    task_id = Column(String(100), nullable=False)
    duration_factor = Column(Numeric(8, 4), nullable=True)
    expected_delay = Column(Numeric(10, 4), nullable=True)
    uncertainty_sigma = Column(Numeric(10, 4), nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.now())
