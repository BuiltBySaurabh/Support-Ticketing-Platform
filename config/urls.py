"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from accounts.views import current_user
from knowledge.views import KnowledgePublishView
from tickets.views import (
    TicketAssignmentView,
    TicketDetailView,
    TicketListCreateView,
    TicketMessageListCreateView,
    TicketTransitionView,
    TicketStatusEventListView,
    SLABreachListView,
    TicketReplySuggestionView,
)

urlpatterns = [
    path("", include("portal.urls")),
    path("admin/", admin.site.urls),
    path("api-auth/", include("rest_framework.urls")),
    path("api/v1/me/", current_user, name="current-user"),
    path(
        "api/v1/organizations/<slug:slug>/tickets/",
        TicketListCreateView.as_view(),
        name="ticket-list",
    ),
    path(
        "api/v1/organizations/<slug:slug>/tickets/<int:pk>/",
        TicketDetailView.as_view(),
        name="ticket-detail",
    ),
    path(
        "api/v1/organizations/<slug:slug>/tickets/<int:pk>/reply-suggestion/",
        TicketReplySuggestionView.as_view(),
        name="ticket-reply-suggestion",
    ),
    path(
        "api/v1/organizations/<slug:slug>/tickets/<int:pk>/assign/",
        TicketAssignmentView.as_view(),
        name="ticket-assign",
    ),
    path(
        "api/v1/organizations/<slug:slug>/tickets/<int:pk>/messages/",
        TicketMessageListCreateView.as_view(),
        name="ticket-messages",
    ),
    path(
    "api/v1/organizations/<slug:slug>/tickets/<int:pk>/transition/",
    TicketTransitionView.as_view(),
    name="ticket-transition",
    ),
    path(
        "api/v1/organizations/<slug:slug>/tickets/<int:pk>/events/",
        TicketStatusEventListView.as_view(),
        name="ticket-events",
    ),
    path(
        "api/v1/organizations/<slug:slug>/sla-breaches/",
        SLABreachListView.as_view(),
        name="sla-breaches",
    ),
    path(
        "api/v1/organizations/<slug:slug>/knowledge-documents/"
        "<slug:document_slug>/revisions/<int:number>/publish/",
        KnowledgePublishView.as_view(),
        name="knowledge-publish",
    ),
]
