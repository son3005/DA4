"""
Task ORM Model
=====================================================
Thư mục: backend/app/models/task.py
Dataset v5 Schema — 13 Cột Chuẩn Hóa
"""

from datetime import datetime
from typing import Optional, Any
from sqlalchemy import (
    Column, Integer, String, Numeric, TIMESTAMP, ForeignKey, Computed, Boolean, func
)
from sqlalchemy.orm import relationship
from app.db.database import Base


class Task(Base):
    """
    Quản lý Danh sách Công việc (tasks.csv) theo chuẩn Dataset v5.
    """
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(String(100), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    task_id = Column(String(100), nullable=False)
    task_name = Column(String(500), nullable=False)
    wbs = Column(String(50), nullable=True)
    baseline_start = Column(TIMESTAMP, nullable=True)
    duration_hours = Column(Numeric(10, 2), nullable=False)
    resource_cost = Column(Numeric(15, 2), default=0.0)
    fixed_cost = Column(Numeric(15, 2), default=0.0)
    variable_cost = Column(Numeric(15, 2), default=0.0)
    is_crashable = Column(Boolean, nullable=False, default=True, server_default="true")
    total_direct_cost = Column(
        Numeric(15, 2),
        Computed("resource_cost + fixed_cost + variable_cost", persisted=True)
    )
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

    project = relationship("AppProject", back_populates="tasks")

    @property
    def baseline_end(self) -> Optional[datetime]:
        """Thời điểm kết thúc cơ sở (tính toán động từ baseline_start + duration_hours)."""
        if self.baseline_start and self.duration_hours:
            from datetime import timedelta
            return self.baseline_start + timedelta(hours=float(self.duration_hours))
        return None

    @baseline_end.setter
    def baseline_end(self, val: Any) -> None:
        """Cho phép gán tương thích, giá trị thực tế suy ra từ baseline_start + duration_hours."""
        pass
