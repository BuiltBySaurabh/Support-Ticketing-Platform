from functools import cached_property

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import GenericAPIView, ListCreateAPIView, RetrieveAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from organizations.models import Membership

from .models import Ticket, TicketMessage
from .serializers import (
    TicketAssignmentSerializer,
    TicketCreateSerializer,
    TicketDetailSerializer,
    TicketListSerializer,
    TicketMessageSerializer,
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


class TicketAssignmentView(TicketAccessMixin, GenericAPIView):
    serializer_class = TicketAssignmentSerializer

    def get_queryset(self):
        return super().get_queryset().select_for_update()

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        membership = self.membership
        if membership.role not in (Membership.Role.AGENT, Membership.Role.ADMIN):
            raise PermissionDenied("Only staff can assign tickets.")

        ticket = self.get_object()
        if ticket.status not in (Ticket.Status.OPEN, Ticket.Status.IN_PROGRESS):
            return Response(
                {"detail": "Only open or in-progress tickets can be assigned."},
                status=status.HTTP_409_CONFLICT,
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignee_id = serializer.validated_data.get("assignee_id")

        if membership.role == Membership.Role.AGENT:
            if assignee_id is not None and assignee_id != membership.pk:
                raise PermissionDenied("Agents can only claim tickets for themselves.")
            if ticket.assignee_id not in (None, membership.pk):
                return Response(
                    {"detail": "This ticket is already assigned to someone else."},
                    status=status.HTTP_409_CONFLICT,
                )
            assignee_id = membership.pk
        else:
            if assignee_id is None:
                raise ValidationError({"assignee_id": "Select a staff membership."})
            if not Membership.objects.filter(
                pk=assignee_id,
                organization_id=membership.organization_id,
                role__in=(Membership.Role.AGENT, Membership.Role.ADMIN),
                is_active=True,
                user__is_active=True,
            ).exists():
                raise ValidationError(
                    {"assignee_id": "Select an active staff member in this organization."}
                )

        if ticket.assignee_id != assignee_id:
            ticket.assignee_id = assignee_id
            ticket.save(update_fields=["assignee", "updated_at"])

        return Response(TicketDetailSerializer(ticket).data)


class TicketMessageListCreateView(TicketAccessMixin, ListCreateAPIView):
    serializer_class = TicketMessageSerializer
    pagination_class = TicketPagination

    def get_ticket(self, *, lock=False):
        tickets = super().get_queryset()
        if lock:
            tickets = tickets.select_for_update()
        return get_object_or_404(tickets, pk=self.kwargs["pk"])

    def get_queryset(self):
        ticket = self.get_ticket()
        messages = ticket.messages.order_by("created_at", "pk")

        if self.membership.role == Membership.Role.CUSTOMER:
            messages = messages.filter(visibility=TicketMessage.Visibility.PUBLIC)

        return messages

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        ticket = self.get_ticket(lock=True)
        if ticket.status not in (Ticket.Status.OPEN, Ticket.Status.IN_PROGRESS):
            return Response(
                {"detail": "Only active tickets can receive messages."},
                status=status.HTTP_409_CONFLICT,
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        visibility = serializer.validated_data.get(
            "visibility", TicketMessage.Visibility.PUBLIC
        )

        if (
            self.membership.role == Membership.Role.CUSTOMER
            and visibility == TicketMessage.Visibility.INTERNAL
        ):
            raise PermissionDenied("Customers can only post public replies.")

        serializer.save(
            ticket=ticket,
            organization_id=ticket.organization_id,
            author=self.membership,
            visibility=visibility,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)
