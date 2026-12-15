from uuid import uuid4

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from knowledge.embeddings import embed_texts
from knowledge.indexing import index_published_revision
from knowledge.models import KnowledgeDocument, KnowledgeRevision
from knowledge.retrieval import search_published_chunks
from organizations.models import Organization


# Each case has an article slug, article text, and two questions it answers.
CASES = [
    (
        "password-reset",
        "Select Forgot password on the sign-in page, enter your account email, "
        "and follow the reset link.",
        "I forgot my password. What do I do?",
        "Where do I request a password reset link?",
    ),
    (
        "change-email",
        "Open Account Settings, select Email, enter your new address, and verify "
        "it using the confirmation email.",
        "How do I update the address on my account?",
        "I no longer use the email on my profile. Can I replace it?",
    ),
    (
        "cancel-plan",
        "Open Billing, choose Manage Plan, and select Cancel subscription. "
        "Access remains active until the billing cycle ends.",
        "How can I stop my subscription from renewing?",
        "Where do I cancel my paid plan?",
    ),
    (
        "download-invoice",
        "Open Billing History, select the relevant charge, and choose Download "
        "invoice to save the PDF.",
        "Where can I get a PDF receipt for last month?",
        "How do I download a copy of an invoice?",
    ),
    (
        "update-payment",
        "Open Billing, go to Payment Methods, and add the new card before "
        "removing the old card.",
        "My card expired. How can I replace it?",
        "Where do I enter new card details for future charges?",
    ),
    (
        "invite-teammate",
        "Open Workspace Members, select Invite, choose a role, and send the "
        "invitation to the teammate by email.",
        "How can I add a colleague to our workspace?",
        "Where do I send a team invitation?",
    ),
    (
        "remove-member",
        "Workspace admins can open Members, select the person, and choose "
        "Remove access.",
        "How can an admin revoke a former teammate's access?",
        "Someone left the team. How do I remove them from our workspace?",
    ),
    (
        "export-data",
        "Open Privacy Settings and select Request export. A download link will "
        "arrive by email when the archive is ready.",
        "How do I get a copy of my stored data?",
        "Where can I request a downloadable archive of my account?",
    ),
    (
        "notification-settings",
        "Open Settings, select Notifications, and turn off weekly summary emails "
        "or other alerts.",
        "How do I stop weekly digest emails?",
        "Where can I turn off account alerts?",
    ),
    (
        "enable-mfa",
        "Open Security Settings, select Two-factor authentication, and scan "
        "the QR code with an authenticator app.",
        "How do I protect my account with an authenticator app?",
        "Where do I set up a second verification step for sign-in?",
    ),
]

UNANSWERABLE = [
    "How do I get a refund for my last subscription payment?",
    "How do I recover my account after losing my authenticator?",
    "Can I export my teammates' private messages?",
    "What are your phone support hours?",
]


class Command(BaseCommand):
    help = "Measure retrieval on a temporary synthetic knowledge base."

    def handle(self, *args, **options):
        questions = [
            (slug, question)
            for slug, _, first, second in CASES
            for question in (first, second)
        ]
        questions.extend((None, question) for question in UNANSWERABLE)
        vectors = embed_texts([question for _, question in questions])

        top_one_hits = 0
        top_three_hits = 0

        with transaction.atomic():
            organization = Organization.objects.create(
                name="Retrieval evaluation",
                slug=f"retrieval-eval-{uuid4().hex}",
            )
            slug_by_revision = {}

            for slug, body, _, _ in CASES:
                document = KnowledgeDocument.objects.create(
                    organization=organization,
                    slug=slug,
                    title=slug.replace("-", " ").capitalize(),
                )
                revision = KnowledgeRevision.objects.create(
                    document=document,
                    number=1,
                    body=body,
                    status=KnowledgeRevision.Status.PUBLISHED,
                )
                if not index_published_revision(revision.pk):
                    raise CommandError(f"No chunks were indexed for {slug}.")
                slug_by_revision[revision.pk] = slug

            for (expected, question), vector in zip(questions, vectors, strict=True):
                chunks = search_published_chunks(
                    organization_id=organization.pk,
                    embedding=vector,
                    limit=3,
                )
                ranked = [slug_by_revision[chunk.revision_id] for chunk in chunks]
                distances = ", ".join(
                    f"{slug} ({chunk.distance:.3f})"
                    for slug, chunk in zip(ranked, chunks, strict=True)
                )

                if expected is None:
                    label = "UNANSWERABLE"
                else:
                    top_one_hits += ranked[:1] == [expected]
                    top_three_hits += expected in ranked
                    label = "HIT" if expected in ranked else "MISS"

                self.stdout.write(f"{label} | {question} | {distances or 'no results'}")

            transaction.set_rollback(True)

        total = len(questions) - len(UNANSWERABLE)
        self.stdout.write(f"Hit@1: {top_one_hits}/{total} ({top_one_hits / total:.0%})")
        self.stdout.write(
            f"Hit@3: {top_three_hits}/{total} ({top_three_hits / total:.0%})"
        )