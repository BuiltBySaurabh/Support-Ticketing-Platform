from functools import cached_property

from django.shortcuts import get_object_or_404
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import ListCreateAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated

from organizations.models import Membership

from .models import Ticket
from .serializers import TicketCreateSerializer, TicketListSerializer


class TicketPagination(PageNumberPagination):
    page_size = 20


class TicketListCreateView(ListCreateAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    pagination_class = TicketPagination

    @cached_property
    def membership(self):
        return get_object_or_404(
            Membership,
            user=self.request.user,
            organization__slug=self.kwargs["slug"],
            organization__is_active=True,
            is_active=True,
        )

    def get_serializer_class(self):
        if self.request.method == "POST":
            return TicketCreateSerializer
        return TicketListSerializer

    def get_queryset(self):
        membership = self.membership
        tickets = Ticket.objects.filter(
            organization_id=membership.organization_id
        ).order_by("-created_at", "-pk")

        if membership.role == Membership.Role.CUSTOMER:
            return tickets.filter(requester_id=membership.pk)

        if membership.role in (Membership.Role.AGENT, Membership.Role.ADMIN):
            return tickets

        raise PermissionDenied("This membership cannot view tickets.")

    def create(self, request, *args, **kwargs):
        if self.membership.role != Membership.Role.CUSTOMER:
            raise PermissionDenied("Only customers can create tickets on this endpoint.")
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(
            organization_id=self.membership.organization_id,
            requester=self.membership,
        )