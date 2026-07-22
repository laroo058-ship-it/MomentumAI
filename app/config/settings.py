from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "App"
    database_url: str = "sqlite:///./data/app.db"
    regime_name: str = "default"
    log_level: str = "INFO"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
