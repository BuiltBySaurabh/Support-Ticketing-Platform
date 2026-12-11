from rest_framework import serializers

from .models import Ticket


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


class TicketDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = (
            "id", "subject", "description", "status", "priority",
            "created_at", "updated_at",
        )
        read_only_fields = fields
