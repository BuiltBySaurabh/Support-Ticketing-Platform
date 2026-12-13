from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from organizations.models import Membership, Organization

from .models import EMBEDDING_DIMENSIONS, KnowledgeChunk, KnowledgeDocument, KnowledgeRevision
from .retrieval import search_published_chunks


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


class KnowledgePublicationTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        northwind = Organization.objects.create(name="Northwind", slug="northwind")
        contoso = Organization.objects.create(name="Contoso", slug="contoso")
        users = get_user_model()

        cls.admin = users.objects.create_user(username="publish-northwind-admin")
        cls.agent = users.objects.create_user(username="publish-northwind-agent")
        cls.outside_admin = users.objects.create_user(username="publish-contoso-admin")
        Membership.objects.create(
            user=cls.admin, organization=northwind, role=Membership.Role.ADMIN
        )
        Membership.objects.create(
            user=cls.agent, organization=northwind, role=Membership.Role.AGENT
        )
        Membership.objects.create(
            user=cls.outside_admin, organization=contoso, role=Membership.Role.ADMIN
        )

        cls.document = KnowledgeDocument.objects.create(
            organization=northwind, title="Reset your password", slug="password-reset"
        )
        cls.previous = KnowledgeRevision.objects.create(
            document=cls.document,
            number=1,
            body="Old instructions.",
            status=KnowledgeRevision.Status.PUBLISHED,
        )
        cls.draft = KnowledgeRevision.objects.create(
            document=cls.document, number=2, body="Updated instructions."
        )

    def publish_url(self, number=2, organization_slug="northwind"):
        return reverse(
            "knowledge-publish",
            kwargs={
                "slug": organization_slug,
                "document_slug": self.document.slug,
                "number": number,
            },
        )

    def test_publishing_replaces_the_previous_revision_and_can_be_retried(self):
        self.client.force_login(self.admin)

        for _ in range(2):
            response = self.client.post(self.publish_url(), {}, format="json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["revision_number"], 2)
            self.assertEqual(response.json()["status"], "published")

        self.previous.refresh_from_db()
        self.draft.refresh_from_db()
        self.assertEqual(self.previous.status, KnowledgeRevision.Status.ARCHIVED)
        self.assertEqual(self.draft.status, KnowledgeRevision.Status.PUBLISHED)

    def test_agents_and_outside_admins_cannot_publish(self):
        for user, slug, expected_status in (
            (self.agent, "northwind", 403),
            (self.outside_admin, "northwind", 404),
            (self.outside_admin, "contoso", 404),
        ):
            with self.subTest(username=user.username, organization=slug):
                self.client.force_login(user)
                response = self.client.post(
                    self.publish_url(organization_slug=slug), {}, format="json"
                )
                self.assertEqual(response.status_code, expected_status)

        self.previous.refresh_from_db()
        self.draft.refresh_from_db()
        self.assertEqual(self.previous.status, KnowledgeRevision.Status.PUBLISHED)
        self.assertEqual(self.draft.status, KnowledgeRevision.Status.DRAFT)

    def test_archived_revision_cannot_be_published_again(self):
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.post(self.publish_url(), {}, format="json").status_code, 200
        )

        response = self.client.post(self.publish_url(number=1), {}, format="json")

        self.assertEqual(response.status_code, 409)
        self.previous.refresh_from_db()
        self.draft.refresh_from_db()
        self.assertEqual(self.previous.status, KnowledgeRevision.Status.ARCHIVED)
        self.assertEqual(self.draft.status, KnowledgeRevision.Status.PUBLISHED)

class KnowledgeRetrievalTests(TestCase):
    def test_search_ranks_only_published_chunks_in_the_requested_organization(self):
        northwind = Organization.objects.create(name="Northwind", slug="northwind")
        contoso = Organization.objects.create(name="Contoso", slug="contoso")
        query = [1.0, 0.0] + [0.0] * (EMBEDDING_DIMENSIONS - 2)
        near = [0.8, 0.6] + [0.0] * (EMBEDDING_DIMENSIONS - 2)
        far = [0.0, 1.0] + [0.0] * (EMBEDDING_DIMENSIONS - 2)

        document = KnowledgeDocument.objects.create(
            organization=northwind, title="Reset your password", slug="password-reset"
        )
        published = KnowledgeRevision.objects.create(
            document=document, number=1, body="Published guidance.", status="published"
        )
        closest_allowed = KnowledgeChunk.objects.create(
            revision=published, position=0, text="Reset your password.", embedding=near
        )
        farther_allowed = KnowledgeChunk.objects.create(
            revision=published, position=1, text="Check your email.", embedding=far
        )

        for number, status in ((2, "draft"), (3, "archived")):
            revision = KnowledgeRevision.objects.create(
                document=document, number=number, body="Excluded guidance.", status=status
            )
            KnowledgeChunk.objects.create(
                revision=revision, position=0, text="Excluded passage.", embedding=query
            )

        outside_document = KnowledgeDocument.objects.create(
            organization=contoso, title="Reset your password", slug="password-reset"
        )
        outside_revision = KnowledgeRevision.objects.create(
            document=outside_document, number=1, body="Contoso guidance.", status="published"
        )
        KnowledgeChunk.objects.create(
            revision=outside_revision, position=0, text="Contoso passage.", embedding=query
        )

        results = search_published_chunks(
            organization_id=northwind.pk, embedding=query
        )

        self.assertEqual(
            [chunk.pk for chunk in results],
            [closest_allowed.pk, farther_allowed.pk],
        )
        self.assertLess(results[0].distance, results[1].distance)

    def test_search_rejects_a_wrong_size_or_zero_vector(self):
        for embedding in ([1.0], [0.0] * EMBEDDING_DIMENSIONS):
            with self.subTest(length=len(embedding)), self.assertRaises(ValueError):
                search_published_chunks(organization_id=1, embedding=embedding)

class KnowledgeIndexingTests(TestCase):
    def test_command_indexes_only_published_revisions_for_one_organization(self):
        northwind = Organization.objects.create(name="Northwind", slug="northwind")
        contoso = Organization.objects.create(name="Contoso", slug="contoso")
        document = KnowledgeDocument.objects.create(
            organization=northwind, title="Password reset", slug="password-reset"
        )
        published = KnowledgeRevision.objects.create(
            document=document, number=1, body="Published guidance.", status="published"
        )
        KnowledgeRevision.objects.create(
            document=document, number=2, body="Draft guidance."
        )
        outside_document = KnowledgeDocument.objects.create(
            organization=contoso, title="Password reset", slug="password-reset"
        )
        KnowledgeRevision.objects.create(
            document=outside_document, number=1, body="Contoso guidance.", status="published"
        )

        vector = [1.0] + [0.0] * (EMBEDDING_DIMENSIONS - 1)
        with (
            patch("knowledge.indexing.chunk_article", side_effect=lambda body: [body]),
            patch("knowledge.indexing.embed_texts", return_value=[vector]),
        ):
            call_command("index_knowledge", "northwind", stdout=StringIO())
            first_chunk = KnowledgeChunk.objects.get()
            self.assertEqual(first_chunk.revision_id, published.pk)
            self.assertEqual(first_chunk.text, published.body)

            call_command("index_knowledge", "northwind", stdout=StringIO())
            self.assertEqual(KnowledgeChunk.objects.get().pk, first_chunk.pk)