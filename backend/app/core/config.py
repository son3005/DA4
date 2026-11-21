from __future__ import annotations

import os
from typing import List
from pydantic import BaseModel, Field


class Settings(BaseModel):
    PROJECT_NAME: str = Field(
        default_factory=lambda: os.getenv("PROJECT_NAME", "RCPSP Schedule Optimizer API")
    )
    VERSION: str = Field(default_factory=lambda: os.getenv("VERSION", "1.0.0"))
    DEBUG: bool = Field(
        default_factory=lambda: os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")
    )
    LOG_LEVEL: str = Field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    DATABASE_URL: str = Field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/da4_db"
        )
    )
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            i.strip()
            for i in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
            ).split(",")
            if i.strip()
        ]
    )
    AI_DATA_DIR: str = Field(
        default_factory=lambda: os.getenv("AI_DATA_DIR", "ai_pipeline/data/production")
    )

    @property
    def cors_origins(self) -> List[str]:
        return self.CORS_ORIGINS

    @property
    def database_url(self) -> str:
        return self.DATABASE_URL

    @property
    def ai_data_dir(self) -> str:
        return self.AI_DATA_DIR

    @property
    def log_level(self) -> str:
        return self.LOG_LEVEL

    @property
    def debug(self) -> bool:
        return self.DEBUG

    @property
    def version(self) -> str:
        return self.VERSION

    @property
    def project_name(self) -> str:
        return self.PROJECT_NAME

    model_config = {"extra": "ignore"}


settings = Settings()
