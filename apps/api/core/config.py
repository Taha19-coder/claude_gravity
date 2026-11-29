from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    REDIS_URL: str
    ANTHROPIC_API_KEY: str = ""
    CLAUDE_CLI_PATH: str = ""
    ANTIGRAVITY_CLI_PATH: str = "agy"
    ANTIGRAVITY_RUNTIME_CONFIG: str = ""
    MUSE_RUNTIME_PATH: str = ""
    MUSE_CONFIGURATION: str = ""
    DEFAULT_TOKEN_BUDGET: int = 100000
    DEFAULT_COST_BUDGET: float = 10.00
    DEFAULT_MAX_RETRIES: int = 2
    WORKSPACE_ROOT: str = "./workspaces"
    LOG_ROOT: str = "./logs"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    WEB_PORT: int = 3000
    SECRET_KEY: str = "change-this-in-production"
    ALLOWED_HOSTS: str = "localhost,127.0.0.1"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
