import os
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    PROJECT_NAME: str = "Dhandhasuru Credit Guarantee Platform"
    VERSION: str = "1.0.0"
    API_PREFIX: str = "/api/v1"
    
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://localhost/dhandhasuru")
    
    SECRET_KEY: str = os.getenv("SESSION_SECRET", "dhandhasuru-secret-key-change-in-production")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    CORS_ORIGINS: list = ["*"]
    
    DEFAULT_CREDIT_LIMIT: float = 100000.0
    MIN_CREDIT_SCORE: int = 300
    MAX_CREDIT_SCORE: int = 900
    CREDIT_SCORE_THRESHOLD: int = 600
    
    GUARANTEE_RESERVE_PERCENTAGE: float = 100.0
    DEFAULT_DUE_DAYS: int = 30
    
    MOCK_KYC_DELAY_SECONDS: float = 0.5
    MOCK_PAYMENT_DELAY_SECONDS: float = 0.3
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
