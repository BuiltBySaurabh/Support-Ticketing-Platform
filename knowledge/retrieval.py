from math import isfinite

from pgvector.django import CosineDistance

from .models import (
    EMBEDDING_DIMENSIONS,
    EMBEDDING_MODEL,
    KnowledgeChunk,
    KnowledgeRevision,
)

DRAFT_MAX_SOURCE_DISTANCE = 0.65
def search_published_chunks(*, organization_id, embedding, limit=3):
    vector = list(embedding)
    if len(vector) != EMBEDDING_DIMENSIONS:
        raise ValueError(f"Expected {EMBEDDING_DIMENSIONS} embedding dimensions.")
    if not all(isfinite(value) for value in vector) or not any(vector):
        raise ValueError("The embedding must be finite and nonzero.")
    if not 1 <= limit <= 20:
        raise ValueError("The result limit must be between 1 and 20.")

    return list(
        KnowledgeChunk.objects.filter(
            revision__document__organization_id=organization_id,
            revision__document__organization__is_active=True,
            revision__status=KnowledgeRevision.Status.PUBLISHED,
            embedding_model=EMBEDDING_MODEL,
        )
        .annotate(distance=CosineDistance("embedding", vector))
        .order_by("distance", "pk")[:limit]
    )