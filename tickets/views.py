from functools import cached_property

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import GenericAPIView, ListCreateAPIView, RetrieveAPIView, ListAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from knowledge.embeddings import embed_texts
from knowledge.draft_relevance import select_draft_chunks
from knowledge.retrieval import search_published_chunks
from organizations.models import Membership

from .models import Ticket, TicketMessage, TicketStatusEvent, SLABreach
from .reply_drafts import generate_reply_draft
from .serializers import (
    TicketAssignmentSerializer,
    TicketCreateSerializer,
    TicketDetailSerializer,
    TicketListSerializer,
    TicketMessageSerializer,
    TicketStatusEventSerializer,
    TicketTransitionSerializer,
    SLABreachSerializer,
)

from .sla import end_sla_cycle, record_first_staff_response, start_sla_cycle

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

    def get_queryset(self):
        tickets = super().get_queryset()
        status_filter = self.request.query_params.get("status")

        if not status_filter:
            return tickets

        if status_filter not in Ticket.Status.values:
            raise ValidationError({"status": "Select a valid ticket status."})

        return tickets.filter(status=status_filter)

    def get_serializer_class(self):
        if self.request.method == "POST":
            return TicketCreateSerializer
        return TicketListSerializer

    def create(self, request, *args, **kwargs):
        if self.membership.role not in Membership.Role.values:
            raise PermissionDenied("This membership cannot create tickets.")
        return super().create(request, *args, **kwargs)

    @transaction.atomic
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

        ticket = serializer.save(
            organization_id=membership.organization_id,
            requester_id=requester_id,
        )
        start_sla_cycle(ticket, started_at=ticket.created_at)


class TicketDetailView(TicketAccessMixin, RetrieveAPIView):
    serializer_class = TicketDetailSerializer


class TicketReplySuggestionView(TicketAccessMixin, APIView):
    def post(self, request, slug, pk):
        if self.membership.role not in (Membership.Role.AGENT, Membership.Role.ADMIN):
            raise PermissionDenied("Only agents and tenant admins can request suggestions.")

        ticket = get_object_or_404(self.get_queryset(), pk=pk)
        query = f"{ticket.subject}\n{ticket.description[:1000]}"
        embedding = embed_texts([query])[0]
        chunks = search_published_chunks(
            organization_id=ticket.organization_id,
            embedding=embedding,
        )

        accepted_chunks, draft_status = select_draft_chunks(query, chunks)
        sources = [
            {"chunk_id": chunk.pk, "text": chunk.text}
            for chunk in (accepted_chunks or chunks)
        ]

        suggestion = None
        if draft_status is None:
            suggestion, draft_status = generate_reply_draft(
                ticket_text=query,
                sources=sources,
            )
        return Response({
            "suggestion": suggestion,
            "draft_status": draft_status,
            "sources": sources,
        })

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

        message = serializer.save(
            ticket=ticket,
            organization_id=ticket.organization_id,
            author=self.membership,
            visibility=visibility,
        )
        record_first_staff_response(message)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

class TicketTransitionView(TicketAccessMixin, GenericAPIView):
    serializer_class = TicketTransitionSerializer
    transitions = {
        Ticket.Status.OPEN: {Ticket.Status.IN_PROGRESS, Ticket.Status.RESOLVED},
        Ticket.Status.IN_PROGRESS: {Ticket.Status.RESOLVED},
        Ticket.Status.RESOLVED: {Ticket.Status.OPEN, Ticket.Status.CLOSED},
    }

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        membership = self.membership
        ticket = get_object_or_404(
            self.get_queryset().select_for_update(), pk=kwargs["pk"]
        )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = serializer.validated_data["status"]
        resolution = serializer.validated_data.get("resolution")

        if membership.role == Membership.Role.CUSTOMER and target != Ticket.Status.OPEN:
            raise PermissionDenied("Customers can only reopen their resolved tickets.")

        previous = ticket.status
        if target not in self.transitions.get(previous, ()):
            return Response(
                {"detail": "This status transition is not allowed."},
                status=status.HTTP_409_CONFLICT,
            )

        if target == Ticket.Status.IN_PROGRESS and not Membership.objects.filter(
            pk=ticket.assignee_id,
            organization_id=ticket.organization_id,
            role__in=(Membership.Role.AGENT, Membership.Role.ADMIN),
            is_active=True,
            user__is_active=True,
        ).exists():
            return Response(
                {"detail": "Assign the ticket to an active staff member first."},
                status=status.HTTP_409_CONFLICT,
            )

        if target == Ticket.Status.RESOLVED and not resolution:
            raise ValidationError({"resolution": "Enter a public resolution message."})

        if resolution and target != Ticket.Status.RESOLVED:
            raise ValidationError({"resolution": "Supply a message only when resolving."})

        ticket.status = target
        ticket.save(update_fields=["status", "updated_at"])

        if target == Ticket.Status.RESOLVED:
            message = TicketMessage.objects.create(
                ticket=ticket,
                organization_id=ticket.organization_id,
                author=membership,
                visibility=TicketMessage.Visibility.PUBLIC,
                body=resolution,
            )
            record_first_staff_response(message)
            end_sla_cycle(ticket, resolved_at=message.created_at)

        event = TicketStatusEvent.objects.create(
            ticket=ticket,
            organization_id=ticket.organization_id,
            actor=membership,
            from_status=previous,
            to_status=target,
        )

        if target == Ticket.Status.OPEN:
            start_sla_cycle(ticket, started_at=event.created_at)

        return Response(TicketDetailSerializer(ticket).data)


class TicketStatusEventListView(TicketAccessMixin, ListAPIView):
    serializer_class = TicketStatusEventSerializer
    pagination_class = TicketPagination

    def get_queryset(self):
        ticket = get_object_or_404(super().get_queryset(), pk=self.kwargs["pk"])
        return ticket.status_events.order_by("created_at", "pk")

class SLABreachListView(TicketAccessMixin, ListAPIView):
    serializer_class = SLABreachSerializer
    pagination_class = TicketPagination

    def get_queryset(self):
        membership = self.membership
        if membership.role != Membership.Role.ADMIN:
            raise PermissionDenied("Only tenant administrators can view SLA breaches.")

        return (
            SLABreach.objects.filter(
                cycle__ticket__organization_id=membership.organization_id
            )
            .select_related("cycle")
            .order_by("-detected_at", "-pk")
        )
