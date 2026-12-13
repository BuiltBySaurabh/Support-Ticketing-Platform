from django.db import models
from pgvector.django import VectorField


EMBEDDING_DIMENSIONS = 384
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

class KnowledgeDocument(models.Model):
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT
    )
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "slug"],
                name="unique_knowledge_slug_per_org",
            ),
        ]

    def __str__(self):
        return self.title


class KnowledgeRevision(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    document = models.ForeignKey(
        KnowledgeDocument, on_delete=models.PROTECT, related_name="revisions"
    )
    number = models.PositiveIntegerField()
    body = models.TextField(max_length=20000)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.DRAFT
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(number__gte=1),
                name="knowledge_revision_number_positive",
            ),
            models.UniqueConstraint(
                fields=["document", "number"],
                name="unique_knowledge_revision_number",
            ),
            models.UniqueConstraint(
                fields=["document"],
                condition=models.Q(status="published"),
                name="unique_published_revision_per_document",
            ),
        ]

    def __str__(self):
        return f"{self.document} (revision {self.number})"

class KnowledgeChunk(models.Model):
    revision = models.ForeignKey(
        KnowledgeRevision, on_delete=models.PROTECT, related_name="chunks"
    )
    position = models.PositiveIntegerField()
    text = models.TextField()
    embedding_model = models.CharField(max_length=120, default=EMBEDDING_MODEL)
    embedding = VectorField(dimensions=EMBEDDING_DIMENSIONS)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["revision", "position"],
                name="unique_knowledge_chunk_position",
            ),
        ]