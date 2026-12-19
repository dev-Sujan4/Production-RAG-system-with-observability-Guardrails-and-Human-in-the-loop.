import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings

settings = get_settings()

print("AWS_REGION:", settings.aws_region)
print("AWS_ACCESS_KEY_ID:", settings.aws_access_key_id)
print("AWS_SECRET_ACCESS_KEY:", settings.aws_secret_access_key)
print("S3_BUCKET:", settings.s3_bucket)
print("DATABASE_URL:", settings.database_url)

print("PINECONE_API_KEY:", settings.pinecone_api_key)
print("PINECONE_INDEX_NAME:", settings.pinecone_index_name)
print("PINECONE_INDEX_HOST:", settings.pinecone_index_host)
print("PINECONE_CLOUD:", settings.pinecone_cloud)
print("PINECONE_REGION:", settings.pinecone_region)
print("PINECONE_READY_TIMEOUT:", settings.pinecone_ready_timeout)
print("PINECONE_NAMESPACE:", settings.pinecone_namespace)
print("PINECONE_EMBED_MODEL:", settings.pinecone_embed_model)
print("EMBED_DIM:", settings.embed_dim)

print("GROQ_API_KEY:", settings.groq_api_key)
print("GROQ_CHAT_MODEL:", settings.groq_chat_model)

print("MAX_UPLOAD_BYTES:", settings.max_upload_bytes)
print("MIN_RELEVANCE:", settings.min_relevance)
print("HITL_ENABLED:", settings.hitl_enabled)
print("MEMORY_TURNS:", settings.memory_turns)

print("RIUS_APIKEY:", settings.rius_apikey)
print("RIUS_SERVICE_NAME:", settings.rius_service_name)
print("RIUS_DISABLED:", settings.rius_disabled)
print("RIUS_CAPTURE_CONTENT:", settings.rius_capture_content)
