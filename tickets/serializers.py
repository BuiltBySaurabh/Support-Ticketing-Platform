from rest_framework import serializers

from .models import Ticket


class TicketListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("id", "subject", "status", "priority", "created_at")
        read_only_fields = fields


class TicketCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("id", "subject", "description", "status", "priority")
        read_only_fields = ("id", "status", "priority")


class TicketDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = (
            "id", "subject", "description", "status", "priority",
            "created_at", "updated_at",
        )
        read_only_fields = fields
