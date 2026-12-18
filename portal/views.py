from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from organizations.models import Membership
from tickets.models import Ticket, TicketMessage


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
        "can_claim": can_claim,
        "can_start_work": can_start_work,
    })