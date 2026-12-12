from django.core.management.base import BaseCommand

from tickets.sla import scan_sla_breaches


class Command(BaseCommand):
    help = "Record overdue first-response and resolution SLA breaches."

    def handle(self, *args, **options):
        count = scan_sla_breaches()
        self.stdout.write(self.style.SUCCESS(f"Recorded {count} new SLA breach(es)."))
