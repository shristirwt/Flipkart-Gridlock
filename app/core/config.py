from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    # App Metadata
    PROJECT_NAME: str = "ClearWay AI API"
    PROJECT_VERSION: str = "1.0.0"
    API_PREFIX: str = "/api"
    
    # File Paths (Can be overridden by a .env file in production)
    SCORES_DATASET_PATH: str = "./dataset/dynamic_zone_scores.json"
    
    # Security / CORS
    # In production, you would change this to ["http://localhost:8501", "https://your-streamlit-app.com"]
    ALLOWED_CORS_ORIGINS: List[str] = ["*"] 

    class Config:
        case_sensitive = True
        env_file = ".env" # Tells Pydantic to look for a .env file

# Instantiate the settings object to be imported elsewhere
settings = Settings()