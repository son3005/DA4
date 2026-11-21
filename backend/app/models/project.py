"""
App Project & Resource ORM Models
=====================================================
Thư mục: backend/app/models/project.py
Dataset v5 Schema — Chuẩn Hóa 87 Dự Án
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import (
    Column, String, Numeric, ForeignKey, TIMESTAMP, JSON, Integer, func
)
from sqlalchemy.orm import relationship
from app.db.database import Base


class AppProject(Base):
    """
    Quản lý thông tin Dự án & Tham số Hợp đồng theo chuẩn Dataset v5.
    Khóa chính `id` là Mã dự án (ví dụ 'C2011-07').
    """
    __tablename__ = "projects"

    id = Column(String(100), primary_key=True, index=True)
    project_name = Column(String(255), nullable=False)
    status = Column(String(50), default="Planning")
    
    target_deadline = Column(TIMESTAMP, nullable=True)
    penalty_per_day = Column(Numeric(15, 2), default=0.0)
    bonus_per_day = Column(Numeric(15, 2), default=0.0)
    
    base_cost = Column(Numeric(15, 2), default=0.0)
    total_cost = Column(Numeric(15, 2), default=0.0)
    num_tasks = Column(Integer, default=0)
    num_edges = Column(Integer, default=0)
    
    size_bucket = Column(String(2), default="S")
    data_version = Column(String(10), default="v5")
    
    metadata_json = Column(JSON, default=dict)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

    @property
    def project_code(self) -> str:
        return self.id

    @project_code.setter
    def project_code(self, val: str) -> None:
        self.id = val

    # Relationships
    calendar = relationship("ProjectCalendar", back_populates="project", uselist=False, cascade="all, delete-orphan")
    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")
    resources = relationship("Resource", back_populates="project", cascade="all, delete-orphan")
    logic_edges = relationship("TaskLogic", back_populates="project", cascade="all, delete-orphan")
    task_resources = relationship("TaskResource", back_populates="project", cascade="all, delete-orphan")
    pipeline_runs = relationship("AIPipelineRun", back_populates="project", cascade="all, delete-orphan")


class ProjectCalendar(Base):
    """
    Cấu hình Thời gian làm việc của Dự án (agenda.json).
    """
    __tablename__ = "project_calendars"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(String(100), ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False)
    weekly_schedule = Column(JSON, nullable=False, default=dict)
    holidays_list = Column(JSON, default=list)
    hours_per_day = Column(Numeric(5, 2), nullable=True)
    hours_per_week = Column(Numeric(6, 2), nullable=True)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

    project = relationship("AppProject", back_populates="calendar")


class Resource(Base):
    """
    Khai báo Tài nguyên (resources.csv) theo chuẩn Dataset v5 (11 cột).
    """
    __tablename__ = "resources"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(String(100), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    resource_id = Column(String(100), nullable=False)
    name = Column(String(255), nullable=False)
    type = Column(String(30), nullable=True)
    availability = Column(String(100), nullable=True)
    capacity = Column(Numeric(10, 2), nullable=True)
    cost_use = Column(Numeric(15, 2), default=0.0)
    cost_unit = Column(Numeric(15, 2), default=0.0)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

    project = relationship("AppProject", back_populates="resources")


class TaskLogic(Base):
    """
    Mối quan hệ Phụ thuộc Logic giữa các Tasks (logic.csv).
    """
    __tablename__ = "task_logic"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(String(100), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    predecessor_id = Column(String(100), nullable=False)
    successor_id = Column(String(100), nullable=False)
    dependency_type = Column(String(10), default="FS")
    lag_hours = Column(Numeric(10, 2), default=0.0)
    created_at = Column(TIMESTAMP, server_default=func.now())

    project = relationship("AppProject", back_populates="logic_edges")


class TaskResource(Base):
    """
    Phân bổ Tài nguyên cho Task (task_resources.csv).
    """
    __tablename__ = "task_resources"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(String(100), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    task_id = Column(String(100), nullable=False)
    resource_id = Column(String(100), nullable=False)
    request_quantity = Column(Numeric(10, 2), default=1.0)
    created_at = Column(TIMESTAMP, server_default=func.now())

    project = relationship("AppProject", back_populates="task_resources")
