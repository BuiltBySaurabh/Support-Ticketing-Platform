from datetime import timedelta

from .models import SLACycle, SLAPolicy, Ticket, TicketMessage, SLABreach

from organizations.models import Membership

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

DEFAULT_SLA_MINUTES = {
    Ticket.Priority.URGENT: (15, 4 * 60),
    Ticket.Priority.HIGH: (60, 8 * 60),
    Ticket.Priority.NORMAL: (4 * 60, 24 * 60),
    Ticket.Priority.LOW: (8 * 60, 72 * 60),
}


def start_sla_cycle(ticket, *, started_at):
    response_minutes, resolution_minutes = DEFAULT_SLA_MINUTES[ticket.priority]
    policy, _ = SLAPolicy.objects.get_or_create(
        organization_id=ticket.organization_id,
        priority=ticket.priority,
        defaults={
            "first_response_minutes": response_minutes,
            "resolution_minutes": resolution_minutes,
        },
    )

    return SLACycle.objects.create(
        ticket=ticket,
        policy=policy,
        started_at=started_at,
        first_response_due_at=started_at + timedelta(
            minutes=policy.first_response_minutes
        ),
        resolution_due_at=started_at + timedelta(minutes=policy.resolution_minutes),
    )

def record_first_staff_response(message):
    if message.visibility != TicketMessage.Visibility.PUBLIC:
        return

    if message.author.role not in (Membership.Role.AGENT, Membership.Role.ADMIN):
        return

    SLACycle.objects.filter(
        ticket_id=message.ticket_id,
        ended_at__isnull=True,
        first_response_at__isnull=True,
    ).update(first_response_at=message.created_at)


def end_sla_cycle(ticket, *, resolved_at):
    ticket.sla_cycles.filter(ended_at__isnull=True).update(ended_at=resolved_at)
def scan_sla_breaches(*, observed_at=None):
    observed_at = observed_at if observed_at is not None else timezone.now()
    created_count = 0

    for kind, deadline_field, completed_field in (
        (SLABreach.Kind.FIRST_RESPONSE, "first_response_due_at", "first_response_at"),
        (SLABreach.Kind.RESOLUTION, "resolution_due_at", "ended_at"),
    ):
        candidates = (
            SLACycle.objects.filter(**{f"{deadline_field}__lt": observed_at})
            .filter(
                Q(**{f"{completed_field}__isnull": True})
                | Q(**{f"{completed_field}__gt": F(deadline_field)})
            )
            .exclude(breaches__kind=kind)
            .values_list("pk", "ticket_id")
        )

        for cycle_id, ticket_id in candidates.iterator(chunk_size=200):
            with transaction.atomic():
                Ticket.objects.select_for_update().get(pk=ticket_id)
                cycle = SLACycle.objects.get(pk=cycle_id)
                deadline = getattr(cycle, deadline_field)
                completed_at = getattr(cycle, completed_field)

                if completed_at is not None and completed_at <= deadline:
                    continue

                _, created = SLABreach.objects.get_or_create(
                    cycle=cycle,
                    kind=kind,
                    defaults={"deadline": deadline, "detected_at": observed_at},
                )
                created_count += int(created)

    return created_count