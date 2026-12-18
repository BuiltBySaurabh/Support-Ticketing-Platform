from datetime import timedelta
from hashlib import sha256
from secrets import token_urlsafe

from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from organizations.models import CustomerInvitation, Membership

from .forms import CustomerInvitationForm, CustomerSignupForm
from .views import get_portal_membership


INVITATION_LIFETIME = timedelta(days=2)


def token_digest(token):
    return sha256(token.encode("utf-8")).hexdigest()


@login_required(login_url="portal:login")
@never_cache
@require_http_methods(["GET", "POST"])
def invite_customer(request, slug):
    membership = get_portal_membership(request.user, slug, Membership.Role.ADMIN)
    form = CustomerInvitationForm(request.POST if request.method == "POST" else None)
    invitation_url = None
    if form.is_valid():
        token = token_urlsafe(32)
        CustomerInvitation.objects.create(
            organization=membership.organization,
            created_by=membership,
            email=form.cleaned_data["email"],
            token_digest=token_digest(token),
            expires_at=timezone.now() + INVITATION_LIFETIME,
        )
        invitation_url = request.build_absolute_uri(
            reverse("portal:accept-customer-invitation", kwargs={"token": token})
        )

    return render(request, "portal/invite_customer.html", {
        "organization": membership.organization,
        "form": form,
        "invitation_url": invitation_url,
    })


@sensitive_post_parameters("password1", "password2")
@never_cache
@require_http_methods(["GET", "POST"])
def customer_signup(request, token=None):
    if token is None:
        return render(request, "portal/customer_signup.html")

    available = CustomerInvitation.objects.filter(
        token_digest=token_digest(token),
        used_at__isnull=True,
        expires_at__gt=timezone.now(),
        organization__is_active=True,
    )
    invitation = available.select_related("organization").first()
    if invitation is None:
        return render(request, "portal/customer_signup.html", {
            "invalid_invitation": True,
        }, status=404)

    if request.user.is_authenticated:
        return render(request, "portal/customer_signup.html", {
            "invitation": invitation,
        })

    form = CustomerSignupForm(request.POST if request.method == "POST" else None)
    form.instance.email = invitation.email

    if form.is_valid():
        try:
            with transaction.atomic():
                invitation = available.select_for_update(of=("self",)).first()
                if invitation is None or invitation.expires_at <= timezone.now():
                    return render(request, "portal/customer_signup.html", {
                        "invalid_invitation": True,
                    }, status=404)

                user = form.save()
                Membership.objects.create(
                    organization_id=invitation.organization_id,
                    user=user,
                    role=Membership.Role.CUSTOMER,
                )
                invitation.used_at = timezone.now()
                invitation.save(update_fields=["used_at"])
        except IntegrityError:
            username = form.cleaned_data["username"]
            if not get_user_model().objects.filter(username__iexact=username).exists():
                raise
            form.add_error("username", "A user with that username already exists.")
        else:
            login(request, user)
            return redirect("portal:my-tickets")

    response = render(request, "portal/customer_signup.html", {
        "form": form,
        "invitation": invitation,
    })
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
