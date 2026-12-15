import logging
from functools import lru_cache
from math import isfinite

from .retrieval import DRAFT_MAX_SOURCE_DISTANCE


logger = logging.getLogger(__name__)

RELEVANCE_MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"
MIN_DRAFT_RELEVANCE_SCORE = -5.7


@lru_cache(maxsize=1)
def get_relevance_model(*, local_files_only=True):
    from sentence_transformers import CrossEncoder

    return CrossEncoder(
        RELEVANCE_MODEL,
        device="cpu",
        max_length=512,
        local_files_only=local_files_only,
    )


def score_passages(query, passages):
    from torch.nn import Identity

    return get_relevance_model().predict(
        [(query, passage) for passage in passages],
        activation_fn=Identity(),
        show_progress_bar=False,
    )


def select_draft_chunks(query, chunks):
    if not chunks:
        return [], "no_sources"

    candidates = [
        chunk for chunk in chunks
        if chunk.distance <= DRAFT_MAX_SOURCE_DISTANCE
    ]
    if not candidates:
        return [], "low_relevance"

    try:
        scores = score_passages(query, [chunk.text[:1500] for chunk in candidates])
        accepted = [
            chunk for chunk, score in zip(candidates, scores, strict=True)
            if isfinite(score) and score >= MIN_DRAFT_RELEVANCE_SCORE
        ]
    except (OSError, RuntimeError, ValueError) as exc:
        logger.warning("Draft relevance check failed (%s).", type(exc).__name__)
        return [], "relevance_unavailable"

    if not accepted:
        return [], "insufficient_context"

    return accepted, None