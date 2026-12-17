from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView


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
    path(
        "tickets/",
        login_required(
            TemplateView.as_view(template_name="portal/my_tickets.html"),
            login_url="portal:login",
        ),
        name="my-tickets",
    ),
    path(
        "logout/",
        LogoutView.as_view(next_page="portal:login"),
        name="logout",
    ),
]
