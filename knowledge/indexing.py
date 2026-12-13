from django.db import transaction

from .embeddings import chunk_article, embed_texts
from .models import EMBEDDING_MODEL, KnowledgeChunk, KnowledgeDocument, KnowledgeRevision


def index_published_revision(revision_id):
    published = KnowledgeRevision.objects.filter(
        pk=revision_id,
        status=KnowledgeRevision.Status.PUBLISHED,
        document__organization__is_active=True,
    )
    revision = published.first()
    if revision is None:
        return 0

    passages = chunk_article(revision.body)
    vectors = embed_texts(passages) if passages else []
    chunks = [
        KnowledgeChunk(
            revision_id=revision.pk,
            position=position,
            text=passage,
            embedding_model=EMBEDDING_MODEL,
            embedding=vector,
        )
        for position, (passage, vector) in enumerate(
            zip(passages, vectors, strict=True)
        )
    ]

    with transaction.atomic():
        KnowledgeDocument.objects.select_for_update().get(pk=revision.document_id)
        if not published.filter(body=revision.body).exists():
            return 0

        if chunks:
            KnowledgeChunk.objects.bulk_create(
                chunks,
                update_conflicts=True,
                unique_fields=["revision", "position"],
                update_fields=["text", "embedding_model", "embedding"],
            )
        KnowledgeChunk.objects.filter(
            revision_id=revision.pk, position__gte=len(chunks)
        ).delete()

    return len(chunks)