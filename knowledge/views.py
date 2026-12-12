from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from organizations.models import Membership

from .models import KnowledgeDocument, KnowledgeRevision


class KnowledgePublishView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, slug, document_slug, number):
        membership = get_object_or_404(
            Membership,
            user=request.user,
            organization__slug=slug,
            organization__is_active=True,
            is_active=True,
        )
        if membership.role != Membership.Role.ADMIN:
            raise PermissionDenied("Only tenant administrators can publish articles.")

        document = get_object_or_404(
            KnowledgeDocument.objects.select_for_update(),
            organization_id=membership.organization_id,
            slug=document_slug,
        )
        revision = get_object_or_404(document.revisions.all(), number=number)

        if revision.status == KnowledgeRevision.Status.ARCHIVED:
            return Response(
                {"detail": "Create a new draft to publish archived content again."},
                status=status.HTTP_409_CONFLICT,
            )

        if revision.status == KnowledgeRevision.Status.DRAFT:
            document.revisions.filter(
                status=KnowledgeRevision.Status.PUBLISHED
            ).update(status=KnowledgeRevision.Status.ARCHIVED)
            revision.status = KnowledgeRevision.Status.PUBLISHED
            revision.save(update_fields=["status"])

        return Response(
            {
                "document_slug": document.slug,
                "revision_number": revision.number,
                "status": revision.status,
            }
        )