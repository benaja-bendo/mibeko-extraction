from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    """
    Configuration de l'application, chargée depuis les variables d'environnement
    ou un fichier .env.
    """
    PROJECT_NAME: str = "Mibeko Extraction Service"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = True
    LOG_LEVEL: str = "DEBUG"
    
    # MinerU Configuration
    MINERU_API_URL: str
    MINERU_API_KEY: str
    MINERU_TIMEOUT: int = 30
    
    # Security / Upload
    MAX_UPLOAD_SIZE: int = 50 * 1024 * 1024  # 50 MB
    CLAMAV_HOST: str = "clamav"
    CLAMAV_PORT: int = 3310
    CLAMAV_ENABLED: bool = False
    
    # RabbitMQ Configuration
    RABBITMQ_HOST: str = "rabbitmq"
    RABBITMQ_PORT: int = 5672
    RABBITMQ_USER: str = "guest"
    RABBITMQ_PASS: str = "guest"
    RABBITMQ_QUEUE_TASKS: str = "pdf_extraction_tasks"
    RABBITMQ_QUEUE_STATUS: str = "pdf_extraction_status"

    # MinIO Configuration
    MINIO_ENDPOINT: str = "minio:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_SECURE: bool = False
    MINIO_BUCKET_SOURCE: str = "pdfs"
    MINIO_BUCKET_DEST: str = "extractions"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=True)

settings = Settings()
