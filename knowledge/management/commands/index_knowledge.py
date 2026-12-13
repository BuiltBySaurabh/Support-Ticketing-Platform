from django.core.management.base import BaseCommand, CommandError

from knowledge.indexing import index_published_revision
from knowledge.models import KnowledgeRevision
from organizations.models import Organization


class Command(BaseCommand):
    help = "Generate embeddings for published knowledge in one active organization."

    def add_arguments(self, parser):
        parser.add_argument("organization_slug")

    def handle(self, *args, **options):
        slug = options["organization_slug"]
        organization = Organization.objects.filter(slug=slug, is_active=True).first()
        if organization is None:
            raise CommandError(f"No active organization with slug '{slug}'.")

        revision_ids = (
            KnowledgeRevision.objects.filter(
                document__organization=organization,
                status=KnowledgeRevision.Status.PUBLISHED,
            )
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        count = sum(index_published_revision(pk) for pk in revision_ids)
        self.stdout.write(self.style.SUCCESS(f"Indexed {count} passage(s) for {slug}."))