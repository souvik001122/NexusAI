from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://nexusai:nexusai-dev-only@localhost:5432/nexusai"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    max_upload_bytes: int = 10 * 1024 * 1024
    chunk_size: int = 1000
    chunk_overlap: int = 150
    search_top_k: int = 5
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str | None = None
    llm_model: str = "gpt-4.1-mini"
    llm_timeout_seconds: float = 45
    mcp_host: str = "0.0.0.0"
    mcp_port: int = 8001
    nexusai_api_url: str = "http://api:8000"

    @model_validator(mode="after")
    def validate_limits(self) -> "Settings":
        if self.max_upload_bytes <= 0:
            raise ValueError("MAX_UPLOAD_BYTES must be greater than zero.")
        if self.chunk_size <= 0:
            raise ValueError("CHUNK_SIZE must be greater than zero.")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be between zero and CHUNK_SIZE - 1.")
        if self.search_top_k <= 0:
            raise ValueError("SEARCH_TOP_K must be greater than zero.")
        if self.llm_timeout_seconds <= 0:
            raise ValueError("LLM_TIMEOUT_SECONDS must be greater than zero.")
        if not 1 <= self.mcp_port <= 65535:
            raise ValueError("MCP_PORT must be between 1 and 65535.")
        return self


settings = Settings()
