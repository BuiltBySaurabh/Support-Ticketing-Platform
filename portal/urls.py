from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView

from . import onboarding, views


app_name = "portal"

urlpatterns = [
    path(
        "",
        LoginView.as_view(
            template_name="portal/login.html",
            next_page="portal:my-tickets",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("signup/", onboarding.customer_signup, name="customer-signup"),
    path(
        "signup/<str:token>/",
        onboarding.customer_signup,
        name="accept-customer-invitation",
    ),
    path(
        "tickets/",
        login_required(
            TemplateView.as_view(template_name="portal/my_tickets.html"),
            login_url="portal:login",
        ),
        name="my-tickets",
    ),
    path(
        "organizations/<slug:slug>/tickets/new/",
        views.new_ticket,
        name="new-ticket",
    ),
    path(
        "organizations/<slug:slug>/tickets/<int:pk>/",
        views.ticket_detail,
        name="ticket-detail",
    ),
    path(
        "organizations/<slug:slug>/invite-customer/",
        onboarding.invite_customer,
        name="invite-customer",
    ),
    path(
        "organizations/<slug:slug>/dashboard/",
        views.organization_dashboard,
        name="organization-dashboard",
    ),
    path(
        "organizations/<slug:slug>/queue/<int:pk>/",
        views.staff_ticket_detail,
        name="staff-ticket-detail",
    ),
    path(
        "logout/",
        LogoutView.as_view(next_page="portal:login"),
        name="logout",
    ),
]
