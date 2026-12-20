from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    # AWS Configuration
    aws_region: str = "us-east-1"
    aws_access_key_id: SecretStr
    aws_secret_access_key: SecretStr

    # AWS S3
    s3_bucket: str

    # Render PostgreSQL
    database_url: SecretStr

    # Pinecone Configuration
    pinecone_api_key: SecretStr
    pinecone_index_name: str
    pinecone_index_host: str
    pinecone_cloud: str = 'aws'
    pinecone_region: str = "us-east-1"
    pinecone_ready_timeout: int = 180
    pinecone_namespace: str = "groq-dev"

    # Embedding Model
    pinecone_embed_model: str = "llama-text-embed-v2"
    embed_dim: int = 1024

    # Groq LLM
    groq_api_key: SecretStr
    groq_chat_model: str = "openai/gpt-oss-20b"

    # RAG Configuration
    max_upload_bytes: int = 10485760
    min_relevance: float = 0.25
    hitl_enabled: bool = True
    memory_turns: int = 6

    # Observability - GlassFlow Rius
    rius_apikey: SecretStr | None = None
    rius_service_name: str = "production-rag"
    rius_disabled: bool = True
    rius_capture_content: bool = False


@lru_cache
def settings() -> Settings:
    return Settings()
