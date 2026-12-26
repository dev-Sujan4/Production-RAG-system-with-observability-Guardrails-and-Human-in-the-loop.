from app.observability import trace
import logging
import time
from functools import lru_cache
from pinecone import Pinecone, ServerlessSpec
from app.config import settings


log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def index():
    """Return an initialized Pinecone index. Safe for repeated requests in one process."""
    s = settings()
    if not s.pinecone_api_key.get_secret_value():
        raise RuntimeError("PINECONE_API_KEY is missing from .env")
    if not s.pinecone_index_name:
        raise RuntimeError("PINECONE_INDEX_NAME is missing from .env")
    pc = Pinecone(api_key=s.pinecone_api_key.get_secret_value())
    name = s.pinecone_index_name
    # Describe rather than list: avoids listing every index and works for existing indexes.
    try:
        info = pc.describe_index(name)
    except Exception as exc:
        # Only create on an actual 404; never hide auth/network failures.
        if getattr(exc, "status", None) != 404:
            raise
        log.info(
            "Creating Pinecone index %s (dimension=%d, metric=cosine)",
            name,
            s.embed_dim,
        )
        try:
            pc.create_index(
                name=name,
                dimension=s.embed_dim,
                metric="cosine",
                spec=ServerlessSpec(cloud=s.pinecone_cloud, region=s.pinecone_region),
            )
        except Exception as create_exc:
            # Another process may have created the index concurrently.
            if getattr(create_exc, "status", None) != 409:
                raise
        info = pc.describe_index(name)
    if int(info.dimension) != s.embed_dim:
        raise ValueError(
            f"Pinecone index {name} dimension={info.dimension}, expected {s.embed_dim}. "
            "Use a different index name or matching EMBED_DIM."
        )
    if str(info.metric).lower() != "cosine":
        raise ValueError(
            f"Pinecone index {name} must use cosine metric, got {info.metric}"
        )
    deadline = time.monotonic() + s.pinecone_ready_timeout
    while not pc.describe_index(name).status["ready"]:
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"Pinecone index {name} was not ready within {s.pinecone_ready_timeout}s"
            )
        time.sleep(3)
    log.info("Pinecone index %s ready", name)
    return pc.Index(name)


def namespace(tenant):
    return "tenant-" + tenant


@trace("upsert")
def upsert(tenant, records):
    return index().documents.upsert(namespace=namespace(tenant), documents=records)


@trace("search")
def search(tenant, query, groups, owner, limit=5):
    acl = {"$or": [
        {"allowed_groups": {"$in": list(groups)}},
        {"owner_sub": {"$eq": owner}},
    ]}
    result = index().documents.search(
        namespace=namespace(tenant),
        top_k=limit,
        score_by=[{"type": "embed", "fields": ["chunk_text"], "query": query}],
        filter=acl,
        include_fields=["document_id", "title", "page", "text"],
    )
    return [
        {
            "id": match.id,
            "score": match.score,
            "metadata": {
                "document_id": match.document_id,
                "title": match.title,
                "page": match.page,
                "text": getattr(match, "text", ""),
            },
        }
        for match in result.matches
    ]


def delete_document(tenant, ids):
    if ids:
        index().delete(ids=ids, namespace=namespace(tenant))
