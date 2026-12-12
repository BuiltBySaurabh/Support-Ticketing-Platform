from django.db import IntegrityError, transaction
from django.test import TestCase

from organizations.models import Organization

from .models import KnowledgeDocument, KnowledgeRevision


class KnowledgeConstraintTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.northwind = Organization.objects.create(name="Northwind", slug="northwind")
        cls.contoso = Organization.objects.create(name="Contoso", slug="contoso")
        cls.document = KnowledgeDocument.objects.create(
            organization=cls.northwind,
            title="Reset your password",
            slug="password-reset",
        )

    def test_slug_is_unique_within_an_organization(self):
        other_document = KnowledgeDocument.objects.create(
            organization=self.contoso,
            title="Reset your password",
            slug=self.document.slug,
        )
        self.assertNotEqual(other_document.pk, self.document.pk)

        with self.assertRaises(IntegrityError), transaction.atomic():
            KnowledgeDocument.objects.create(
                organization=self.northwind,
                title="Duplicate article",
                slug=self.document.slug,
            )

    def test_revision_number_cannot_repeat_on_the_same_document(self):
        KnowledgeRevision.objects.create(
            document=self.document,
            number=1,
            body="Use the password reset link.",
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            KnowledgeRevision.objects.create(
                document=self.document,
                number=1,
                body="A duplicate revision.",
            )

    def test_only_one_revision_can_be_published_per_document(self):
        KnowledgeRevision.objects.create(
            document=self.document,
            number=1,
            body="Published instructions.",
            status=KnowledgeRevision.Status.PUBLISHED,
        )
        draft = KnowledgeRevision.objects.create(
            document=self.document,
            number=2,
            body="Revised instructions.",
        )
        self.assertEqual(draft.status, KnowledgeRevision.Status.DRAFT)

        with self.assertRaises(IntegrityError), transaction.atomic():
            KnowledgeRevision.objects.create(
                document=self.document,
                number=3,
                body="A second published revision.",
                status=KnowledgeRevision.Status.PUBLISHED,
            )