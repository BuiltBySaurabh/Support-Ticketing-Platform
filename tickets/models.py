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