import csv

from django.contrib import admin
from django.http import HttpResponse

from .models import SLABreach, SLAPolicy, Ticket, TicketStatusEvent


class ReadOnlyAdmin(admin.ModelAdmin):
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Ticket)
class TicketAdmin(ReadOnlyAdmin):
    list_display = (
        "id", "subject", "organization", "status", "priority", "created_at",
    )
    list_filter = ("organization", "status", "priority")
    list_select_related = ("organization",)
    search_fields = ("subject",)
    ordering = ("-created_at", "-pk")


@admin.register(TicketStatusEvent)
class TicketStatusEventAdmin(ReadOnlyAdmin):
    list_display = ("ticket", "organization", "from_status", "to_status", "created_at")
    list_filter = ("organization", "to_status")
    list_select_related = ("ticket", "organization")
    ordering = ("-created_at", "-pk")


@admin.register(SLAPolicy)
class SLAPolicyAdmin(admin.ModelAdmin):
    list_display = (
        "organization", "priority", "first_response_minutes", "resolution_minutes",
    )
    list_filter = ("organization", "priority")
    list_select_related = ("organization",)

    def get_readonly_fields(self, request, obj=None):
        if obj is not None:
            return ("organization", "priority")
        return ()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SLABreach)
class SLABreachAdmin(ReadOnlyAdmin):
    list_display = ("ticket_number", "kind", "deadline", "detected_at")
    list_filter = ("cycle__ticket__organization", "kind")
    list_select_related = ("cycle",)
    ordering = ("-detected_at", "-pk")
    actions = ("export_selected_breaches",)

    @admin.display(description="Ticket ID")
    def ticket_number(self, breach):
        return breach.cycle.ticket_id

    @admin.action(description="Export selected breaches as CSV", permissions=["view"])
    def export_selected_breaches(self, request, queryset):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="sla-breaches.csv"'
        writer = csv.writer(response)
        writer.writerow(("breach_id", "ticket_id", "kind", "deadline", "detected_at"))

        for breach_id, ticket_id, kind, deadline, detected_at in queryset.values_list(
            "pk", "cycle__ticket_id", "kind", "deadline", "detected_at"
        ).iterator():
            writer.writerow(
                (breach_id, ticket_id, kind, deadline.isoformat(), detected_at.isoformat())
            )

        return response