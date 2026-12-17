from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from organizations.models import Membership
from tickets.models import Ticket, TicketMessage


def get_customer_membership(user, slug):
    return get_object_or_404(
        Membership.objects.select_related("organization"),
        user=user,
        organization__slug=slug,
        organization__is_active=True,
        role=Membership.Role.CUSTOMER,
        is_active=True,
    )


@login_required(login_url="portal:login")
@require_GET
def new_ticket(request, slug):
    membership = get_customer_membership(request.user, slug)
    return render(request, "portal/new_ticket.html", {
        "organization": membership.organization,
    })


@login_required(login_url="portal:login")
@require_GET
def ticket_detail(request, slug, pk):
    membership = get_customer_membership(request.user, slug)
    ticket = get_object_or_404(
        Ticket,
        pk=pk,
        organization=membership.organization,
        requester=membership,
    )
    replies = ticket.messages.filter(
        visibility=TicketMessage.Visibility.PUBLIC,
    ).order_by("-created_at", "-pk")
    reply_page = Paginator(replies, 20).get_page(request.GET.get("page"))

    return render(request, "portal/ticket_detail.html", {
        "organization": membership.organization,
        "ticket": ticket,
        "reply_page": reply_page,
    })