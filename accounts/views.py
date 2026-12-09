from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from organizations.models import Membership


@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def current_user(request):
    memberships = (
        Membership.objects.filter(
            user=request.user,
            is_active=True,
            organization__is_active=True,
        )
        .select_related("organization")
        .order_by("organization__slug")
    )

    return Response(
        {
            "id": request.user.pk,
            "username": request.user.username,
            "memberships": [
                {
                    "organization_id": membership.organization_id,
                    "organization_name": membership.organization.name,
                    "organization_slug": membership.organization.slug,
                    "role": membership.role,
                }
                for membership in memberships
            ],
        }
    )