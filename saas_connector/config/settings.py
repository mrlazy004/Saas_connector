from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache

class Settings(BaseSettings):
    app_env: str = 'development'
    app_host: str = '0.0.0.0'
    app_port: int = 8000
    db_host: str = 'localhost'
    db_port: int = 3306
    db_user: str = 'root'
    db_password: str = 'secret'
    db_name: str = 'saas_connector'
    github_token: str = 'ghp_placeholder'
    github_base_url: str = 'https://api.github.com'
    openweather_api_key: str = 'ow_placeholder'
    openweather_base_url: str = 'https://api.openweathermap.org/data/2.5'
    connector_timeout: int = 10
    connector_max_retries: int = 3
    connector_backoff_wait: int = 2
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', case_sensitive=False)

    @property
    def database_url(self) -> str:
        return f'mysql+pymysql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}'

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
