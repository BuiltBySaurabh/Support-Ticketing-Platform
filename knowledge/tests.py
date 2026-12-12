from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from organizations.models import Membership, Organization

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
