from rest_framework import serializers

from .models import Ticket, TicketMessage, TicketStatusEvent, SLABreach


class TicketListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("id", "subject", "status", "priority", "created_at")
        read_only_fields = fields


class TicketCreateSerializer(serializers.ModelSerializer):
    requester_id = serializers.IntegerField(min_value=1, required=False, write_only=True)

    class Meta:
        model = Ticket
        fields = ("id", "subject", "description", "status", "priority", "requester_id")
        read_only_fields = ("id", "status", "priority")


class TicketAssignmentSerializer(serializers.Serializer):
    assignee_id = serializers.IntegerField(min_value=1, required=False)


class TicketDetailSerializer(serializers.ModelSerializer):
    assignee_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = Ticket
        fields = (
            "id",
            "subject",
            "description",
            "status",
            "priority",
            "assignee_id",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields
class TicketMessageSerializer(serializers.ModelSerializer):
    author_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = TicketMessage
        fields = ("id", "author_id", "visibility", "body", "created_at")
        read_only_fields = ("id", "author_id", "created_at")

class TicketTransitionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Ticket.Status.choices)
    resolution = serializers.CharField(max_length=5000, required=False)


class TicketStatusEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = TicketStatusEvent
        fields = ("id", "actor_id", "from_status", "to_status", "created_at")
        read_only_fields = fields

class SLABreachSerializer(serializers.ModelSerializer):
    ticket_id = serializers.IntegerField(source="cycle.ticket_id", read_only=True)

    class Meta:
        model = SLABreach
        fields = ("id", "ticket_id", "kind", "deadline", "detected_at")
        read_only_fields = fields