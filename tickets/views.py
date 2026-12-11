from functools import cached_property

from django.shortcuts import get_object_or_404
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import ListCreateAPIView, RetrieveAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated

from organizations.models import Membership

from .models import Ticket
from .serializers import (
    TicketCreateSerializer,
    TicketDetailSerializer,
    TicketListSerializer,
)


class TicketPagination(PageNumberPagination):
    page_size = 20


class TicketAccessMixin:
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    @cached_property
    def membership(self):
        return get_object_or_404(
            Membership,
            user=self.request.user,
            organization__slug=self.kwargs["slug"],
            organization__is_active=True,
            is_active=True,
        )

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


class TicketListCreateView(TicketAccessMixin, ListCreateAPIView):
    pagination_class = TicketPagination

    def get_serializer_class(self):
        if self.request.method == "POST":
            return TicketCreateSerializer
        return TicketListSerializer

    def create(self, request, *args, **kwargs):
        if self.membership.role not in Membership.Role.values:
            raise PermissionDenied("This membership cannot create tickets.")
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        membership = self.membership
        requester_id = serializer.validated_data.get("requester_id")

        if membership.role == Membership.Role.CUSTOMER:
            if requester_id is not None:
                raise ValidationError({"requester_id": "Customers create tickets for themselves."})
            requester_id = membership.pk
        else:
            if requester_id is None:
                raise ValidationError({"requester_id": "Select a customer membership."})
            if not Membership.objects.filter(
                pk=requester_id,
                organization_id=membership.organization_id,
                role=Membership.Role.CUSTOMER,
                is_active=True,
                user__is_active=True,
            ).exists():
                raise ValidationError(
                    {"requester_id": "Select an active customer in this organization."}
                )

        serializer.save(
            organization_id=membership.organization_id,
            requester_id=requester_id,
        )


class TicketDetailView(TicketAccessMixin, RetrieveAPIView):
    serializer_class = TicketDetailSerializer
