import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "sqlite:///./journaling.db"
    
    # Encryption
    master_key_path: str = "./master.key"
    access_key_hash: str = ""
    
    # API Security
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # Logging
    decrypt_log_file: str = "./decrypt_audit.log"
    
    # Environment
    environment: str = "development"
    debug: bool = True
    
    model_config = {"env_file": ".env", "extra": "allow"}


settings = Settings()


def get_master_key_path() -> Path:
    """Get the path to the master encryption key."""
    return Path(settings.master_key_path)


def ensure_key_directory() -> None:
    """Ensure the directory for the master key exists."""
    key_path = get_master_key_path()
    key_path.parent.mkdir(parents=True, exist_ok=True)
