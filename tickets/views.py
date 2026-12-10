from django.shortcuts import get_object_or_404
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated

from organizations.models import Membership

from .models import Ticket
from .serializers import TicketListSerializer


class TicketPagination(PageNumberPagination):
    page_size = 20


class TicketListView(ListAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = TicketListSerializer
    pagination_class = TicketPagination

    def get_queryset(self):
        membership = get_object_or_404(
            Membership,
            user=self.request.user,
            organization__slug=self.kwargs["slug"],
            organization__is_active=True,
            is_active=True,
        )

        tickets = Ticket.objects.filter(
            organization_id=membership.organization_id
        ).order_by("-created_at", "-pk")

        if membership.role == Membership.Role.CUSTOMER:
            return tickets.filter(requester_id=membership.pk)

        if membership.role in (Membership.Role.AGENT, Membership.Role.ADMIN):
            return tickets

        raise PermissionDenied("This membership cannot view tickets.")