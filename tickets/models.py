from django.core.exceptions import ValidationError
from django.db import models

from organizations.models import Membership


class Ticket(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT
    )
    requester = models.ForeignKey(
        Membership, on_delete=models.PROTECT, related_name="requested_tickets"
    )
    assignee = models.ForeignKey(
        Membership,
        on_delete=models.PROTECT,
        related_name="assigned_tickets",
        null=True,
        blank=True,
    )
    subject = models.CharField(max_length=200)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    priority = models.CharField(
        max_length=10, choices=Priority.choices, default=Priority.NORMAL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["id", "organization"],
                name="unique_ticket_id_organization",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}

        for field in ("requester", "assignee"):
            membership_id = getattr(self, f"{field}_id")
            if self.organization_id and membership_id:
                belongs_to_organization = Membership.objects.filter(
                    pk=membership_id,
                    organization_id=self.organization_id,
                ).exists()
                if not belongs_to_organization:
                    errors[field] = "Choose a membership from this ticket's organization."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.subject

class TicketMessage(models.Model):
    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public reply"
        INTERNAL = "internal", "Internal note"

    ticket = models.ForeignKey(
        Ticket, on_delete=models.PROTECT, related_name="messages"
    )
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT
    )
    author = models.ForeignKey(Membership, on_delete=models.PROTECT)
    visibility = models.CharField(
        max_length=10, choices=Visibility.choices, default=Visibility.PUBLIC
    )
    body = models.TextField(max_length=5000)
    created_at = models.DateTimeField(auto_now_add=True)

class TicketStatusEvent(models.Model):
    ticket = models.ForeignKey(
        Ticket, on_delete=models.PROTECT, related_name="status_events"
    )
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT
    )
    actor = models.ForeignKey(Membership, on_delete=models.PROTECT)
    from_status = models.CharField(max_length=20, choices=Ticket.Status.choices)
    to_status = models.CharField(max_length=20, choices=Ticket.Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)

class SLAPolicy(models.Model):
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT
    )
    priority = models.CharField(max_length=10, choices=Ticket.Priority.choices)
    first_response_minutes = models.PositiveIntegerField()
    resolution_minutes = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "priority"],
                name="unique_sla_policy_per_org_priority",
            ),
            models.CheckConstraint(
                condition=models.Q(first_response_minutes__gte=1),
                name="sla_first_response_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    resolution_minutes__gte=models.F("first_response_minutes")
                ),
                name="sla_resolution_at_least_first_response",
            ),
        ]


class SLACycle(models.Model):
    ticket = models.ForeignKey(
        Ticket, on_delete=models.PROTECT, related_name="sla_cycles"
    )
    policy = models.ForeignKey(SLAPolicy, on_delete=models.PROTECT)
    started_at = models.DateTimeField()
    first_response_due_at = models.DateTimeField()
    resolution_due_at = models.DateTimeField()
    first_response_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["ticket"],
                condition=models.Q(ended_at__isnull=True),
                name="unique_active_sla_cycle_per_ticket",
            ),
        ]

class SLABreach(models.Model):
    class Kind(models.TextChoices):
        FIRST_RESPONSE = "first_response", "First response"
        RESOLUTION = "resolution", "Resolution"

    cycle = models.ForeignKey(
        SLACycle, on_delete=models.PROTECT, related_name="breaches"
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    deadline = models.DateTimeField()
    detected_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cycle", "kind"],
                name="unique_sla_breach_per_cycle_kind",
            ),
        ]