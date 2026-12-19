from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Exists, OuterRef, Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from organizations.models import Membership
from tickets.models import SLACycle, Ticket, TicketMessage

from .forms import OrganizationTicketFilterForm


def get_portal_membership(user, slug, *roles):
    return get_object_or_404(
        Membership.objects.select_related("organization"),
        user=user,
        organization__slug=slug,
        organization__is_active=True,
        role__in=roles,
        is_active=True,
    )


@login_required(login_url="portal:login")
@require_GET
def new_ticket(request, slug):
    membership = get_portal_membership(
        request.user, slug, Membership.Role.CUSTOMER
    )
    return render(request, "portal/new_ticket.html", {
        "organization": membership.organization,
    })


@login_required(login_url="portal:login")
@require_GET
def ticket_detail(request, slug, pk):
    membership = get_portal_membership(
        request.user, slug, Membership.Role.CUSTOMER
    )
    ticket = get_object_or_404(
        Ticket,
        pk=pk,
        organization=membership.organization,
        requester=membership,
    )
    return render_ticket_detail(request, membership.organization, ticket)


@login_required(login_url="portal:login")
@require_GET
def organization_dashboard(request, slug):
    membership = get_portal_membership(request.user, slug, Membership.Role.ADMIN)
    organization = membership.organization
    now = timezone.now()
    active_cycles = SLACycle.objects.filter(
        ticket_id=OuterRef("pk"),
        ticket__status__in=(Ticket.Status.OPEN, Ticket.Status.IN_PROGRESS),
        ended_at__isnull=True,
    )
    tickets = Ticket.objects.filter(organization=organization).annotate(
        first_response_overdue=Exists(active_cycles.filter(
            first_response_at__isnull=True,
            first_response_due_at__lt=now,
        )),
        resolution_overdue=Exists(active_cycles.filter(resolution_due_at__lt=now)),
    )
    overdue = Q(first_response_overdue=True) | Q(resolution_overdue=True)
    summary = tickets.aggregate(
        open=Count("pk", filter=Q(status=Ticket.Status.OPEN)),
        in_progress=Count("pk", filter=Q(status=Ticket.Status.IN_PROGRESS)),
        resolved=Count("pk", filter=Q(status=Ticket.Status.RESOLVED)),
        overdue=Count("pk", filter=overdue),
    )

    assignees = Membership.objects.filter(
        organization=organization,
        assigned_tickets__isnull=False,
    ).select_related("user").order_by("user__username", "pk").distinct()
    filters = OrganizationTicketFilterForm(request.GET, assignees=assignees)
    if filters.is_valid():
        selected = filters.cleaned_data
        if selected["status"]:
            tickets = tickets.filter(status=selected["status"])
        if selected["assignee"] == "unassigned":
            tickets = tickets.filter(assignee__isnull=True)
        elif selected["assignee"]:
            tickets = tickets.filter(assignee_id=selected["assignee"])
        if selected["overdue_only"]:
            tickets = tickets.filter(overdue)
    else:
        tickets = tickets.none()

    tickets = tickets.select_related("assignee__user").order_by("-created_at", "-pk")
    ticket_page = Paginator(tickets, 20).get_page(request.GET.get("page"))
    page_params = request.GET.copy()
    page_params.pop("page", None)
    page_query = page_params.urlencode()

    return render(request, "portal/organization_dashboard.html", {
        "organization": organization,
        "summary": summary,
        "filters": filters,
        "ticket_page": ticket_page,
        "page_query": f"{page_query}&" if page_query else "",
    })


@login_required(login_url="portal:login")
@require_GET
def staff_ticket_detail(request, slug, pk):
    membership = get_portal_membership(
        request.user, slug, Membership.Role.AGENT, Membership.Role.ADMIN
    )
    ticket = get_object_or_404(
        Ticket.objects.select_related("assignee__user"),
        pk=pk,
        organization=membership.organization,
    )
    return render_ticket_detail(
        request, membership.organization, ticket, staff_membership=membership
    )


def render_ticket_detail(request, organization, ticket, *, staff_membership=None):
    staff_view = staff_membership is not None
    messages = ticket.messages.order_by("-created_at", "-pk")
    if not staff_view:
        messages = messages.filter(visibility=TicketMessage.Visibility.PUBLIC)

    active_ticket = ticket.status in (Ticket.Status.OPEN, Ticket.Status.IN_PROGRESS)
    can_work_ticket = staff_view and active_ticket
    can_assign = can_work_ticket and staff_membership.role == Membership.Role.ADMIN
    assignment_candidates = ()
    if can_assign:
        assignment_candidates = Membership.objects.filter(
            organization=organization,
            role__in=(Membership.Role.AGENT, Membership.Role.ADMIN),
            is_active=True,
            user__is_active=True,
        ).select_related("user").order_by("user__username", "pk")
    can_claim = (
        can_work_ticket
        and staff_membership.role == Membership.Role.AGENT
        and ticket.assignee_id is None
    )
    can_start_work = (
        staff_view
        and ticket.status == Ticket.Status.OPEN
        and ticket.assignee_id is not None
    )

    reply_page = Paginator(messages, 20).get_page(request.GET.get("page"))
    return render(request, "portal/ticket_detail.html", {
        "organization": organization,
        "ticket": ticket,
        "reply_page": reply_page,
        "staff_view": staff_view,
        "can_work_ticket": can_work_ticket,
        "can_customer_reply": not staff_view and active_ticket,
        "can_claim": can_claim,
        "can_assign": can_assign,
        "assignment_candidates": assignment_candidates,
        "can_start_work": can_start_work,
    })
