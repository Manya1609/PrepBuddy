"""
Qdrant client + collection management.

Collection vector sizes are derived from the configured embedding model so you
never need to manually keep them in sync — just change EMBEDDING_PROVIDER /
LOCAL_EMBEDDING_MODEL in .env and restart.
"""
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

from app.core.config import get_settings
from app.services.embedder import get_embedding_dim

settings = get_settings()

# One singleton client for the process
client = QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)

# All collections we manage.  Vector size is resolved at runtime.
COLLECTION_NAMES = ["documents"]


def get_qdrant() -> QdrantClient:
    return client


def ensure_collections() -> None:
    """
    Create Qdrant collections if they don't exist.
    Called once at app startup (see main.py lifespan).

    If the collection already exists with a *different* vector size (e.g. you
    switched embedding providers) a warning is logged — you'll need to drop &
    recreate the collection manually or migrate the vectors.
    """
    import logging
    logger = logging.getLogger(__name__)

    vector_size = get_embedding_dim()
    existing = {c.name: c for c in client.get_collections().collections}

    for name in COLLECTION_NAMES:
        if name not in existing:
            client.create_collection(
                collection_name=name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )
            logger.info("Created Qdrant collection '%s' (dim=%d)", name, vector_size)
        else:
            # Warn if dimension mismatch — use get_collection() for full info
            # (get_collections() only returns CollectionDescription with no vector config)
            try:
                info = client.get_collection(name)
                current_dim = info.config.params.vectors.size
                if current_dim != vector_size:
                    logger.warning(
                        "Collection '%s' has dim=%d but current model produces dim=%d. "
                        "Drop the collection and restart to rebuild.",
                        name,
                        current_dim,
                        vector_size,
                    )
            except Exception as exc:
                logger.warning("Could not verify dim for collection '%s': %s", name, exc)
