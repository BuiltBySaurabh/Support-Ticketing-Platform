from functools import lru_cache

from .models import EMBEDDING_MODEL


@lru_cache(maxsize=1)
def get_embedding_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBEDDING_MODEL, device="cpu")


def chunk_article(text):
    offsets = get_embedding_model().tokenizer(
        text,
        add_special_tokens=False,
        return_offsets_mapping=True,
        truncation=False,
        verbose=False,
    )["offset_mapping"]

    passages = []
    for start in range(0, len(offsets), 175):
        end = min(start + 200, len(offsets))
        passage = text[offsets[start][0]:offsets[end - 1][1]].strip()
        if passage:
            passages.append(passage)
        if end == len(offsets):
            break

    return passages


def embed_texts(texts):
    return get_embedding_model().encode(
        texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    ).tolist()