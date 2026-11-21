"""
GLPO Backend - Project Repository
"""
from typing import Optional, Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AppProject
from app.repositories.base import BaseRepository
from app.schemas import PaginatedResponse, ProjectCreate, ProjectUpdate


class ProjectRepository(BaseRepository[AppProject, ProjectCreate, ProjectUpdate]):
    """
    Repository thao tác với bảng projects (Dataset v5).
    """

    async def search_projects(
        self,
        db: AsyncSession,
        q: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
        size_bucket: Optional[str] = None,
        project_type: Optional[str] = None
    ) -> PaginatedResponse[Any]:
        """
        Tìm kiếm Full-Text Search và Lọc theo quy mô (size_bucket) & trạng thái (status).
        """
        query = select(self.model)
        
        if q and q.strip():
            clean_q = q.strip()
            search_pattern = f"%{clean_q}%"
            
            query = query.filter(
                (self.model.project_name.ilike(search_pattern)) | 
                (self.model.id.ilike(search_pattern))
            )
            
        if size_bucket and size_bucket.strip():
            query = query.filter(self.model.size_bucket.ilike(size_bucket.strip()))
            
        if status and status.strip():
            query = query.filter(self.model.status.ilike(status.strip()))
            
        # Sắp xếp mới nhất lên đầu
        query = query.order_by(self.model.created_at.desc())
        
        return await self.paginate(db, query, page, page_size)


# Cung cấp instance Singleton
project_repo = ProjectRepository(AppProject)
