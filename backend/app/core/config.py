from pydantic_settings import BaseSettings
from typing import List
import os

class Settings(BaseSettings):
    API_V1_STR: str = "/api"
    PROJECT_NAME: str = "SecureForens-X"
    
    # Core Database Config
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5433/secureforens_db")
    
    # Application Modes
    DEMO_MODE: bool = os.getenv("DEMO_MODE", "True").lower() == "true"
    HARDWARE_SANITIZATION_ENABLED: bool = os.getenv("HARDWARE_SANITIZATION_ENABLED", "False").lower() == "true"
    # Redis & Celery Config
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    CELERY_TASK_TIMEOUT: int = int(os.getenv("CELERY_TASK_TIMEOUT", "3600"))
    CELERY_MAX_RETRIES: int = int(os.getenv("CELERY_MAX_RETRIES", "3"))
    
    # Security & CORS
    AUTH_ENABLED: bool = os.getenv("AUTH_ENABLED", "True").lower() == "true"
    JWT_SECRET: str
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_EXPIRATION_MINUTES: int = int(os.getenv("JWT_EXPIRATION_MINUTES", "1440"))

    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",  # Local React dev
        "http://127.0.0.1:5173",
        "http://localhost",
        # Add production origins here when deploying
    ]

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"

settings = Settings()
