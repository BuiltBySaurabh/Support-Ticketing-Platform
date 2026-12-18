from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from organizations.models import Membership, Organization
from tickets.models import SLACycle, SLAPolicy, Ticket


class OrganizationDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organization = Organization.objects.create(name="Northwind", slug="northwind")
        cls.outside = Organization.objects.create(name="Contoso", slug="contoso")

        def add_member(organization, username, role):
            user = get_user_model().objects.create_user(username=username)
            return Membership.objects.create(organization=organization, user=user, role=role)

        cls.admin = add_member(cls.organization, "northwind-admin", Membership.Role.ADMIN)
        cls.agent = add_member(cls.organization, "northwind-agent", Membership.Role.AGENT)
        cls.customer = add_member(cls.organization, "northwind-customer", Membership.Role.CUSTOMER)
        cls.outside_admin = add_member(cls.outside, "contoso-admin", Membership.Role.ADMIN)
        outside_customer = add_member(cls.outside, "contoso-customer", Membership.Role.CUSTOMER)
        outside_agent = add_member(cls.outside, "contoso-agent", Membership.Role.AGENT)
        cls.outside_agent_id = outside_agent.pk

        cls.overdue = Ticket.objects.create(
            organization=cls.organization,
            requester=cls.customer,
            assignee=cls.agent,
            subject="Overdue assigned ticket",
        )
        cls.resolved = Ticket.objects.create(
            organization=cls.organization,
            requester=cls.customer,
            subject="Resolved ticket",
            status=Ticket.Status.RESOLVED,
        )
        cls.unassigned = Ticket.objects.create(
            organization=cls.organization,
            requester=cls.customer,
            subject="Unassigned ticket",
            status=Ticket.Status.IN_PROGRESS,
        )
        Ticket.objects.create(
            organization=cls.outside,
            requester=outside_customer,
            assignee=outside_agent,
            subject="Outside organization ticket",
        )

        policy = SLAPolicy.objects.create(
            organization=cls.organization,
            priority=Ticket.Priority.NORMAL,
            first_response_minutes=15,
            resolution_minutes=30,
        )
        now = timezone.now()
        for ticket, ended_at in ((cls.overdue, None), (cls.resolved, now)):
            SLACycle.objects.create(
                ticket=ticket,
                policy=policy,
                started_at=now - timedelta(hours=2),
                first_response_due_at=now - timedelta(minutes=105),
                resolution_due_at=now - timedelta(minutes=90),
                ended_at=ended_at,
            )

    def setUp(self):
        self.url = reverse("portal:organization-dashboard", kwargs={"slug": self.organization.slug})

    def test_only_active_admin_membership_in_the_organization_can_open_dashboard(self):
        self.assertRedirects(
            self.client.get(self.url), f"/?next={self.url}", fetch_redirect_response=False
        )
        for membership in (self.agent, self.customer, self.outside_admin):
            with self.subTest(role=membership.role, organization=membership.organization.slug):
                self.client.force_login(membership.user)
                self.assertEqual(self.client.get(self.url).status_code, 404)

        self.admin.is_active = False
        self.admin.save(update_fields=["is_active"])
        self.client.force_login(self.admin.user)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_dashboard_shows_assignee_and_counts_currently_overdue_tickets_once(self):
        self.client.force_login(self.admin.user)
        response = self.client.get(self.url)
        self.assertContains(response, self.agent.user.username)
        self.assertContains(response, "First response and resolution")
        self.assertNotContains(response, "Outside organization ticket")
        self.assertEqual(response.context["summary"], {
            "open": 1, "in_progress": 1, "resolved": 1, "overdue": 1
        })
        tickets = {ticket.pk: ticket for ticket in response.context["ticket_page"]}
        self.assertTrue(tickets[self.overdue.pk].first_response_overdue)
        self.assertTrue(tickets[self.overdue.pk].resolution_overdue)
        self.assertFalse(tickets[self.resolved.pk].resolution_overdue)

    def test_dashboard_filters_by_status_assignee_and_overdue(self):
        self.client.force_login(self.admin.user)
        for params, expected in (
            ({"status": "resolved"}, [self.resolved.pk]),
            ({"assignee": str(self.agent.pk), "overdue_only": "on"}, [self.overdue.pk]),
            ({"assignee": "unassigned", "status": "in_progress"}, [self.unassigned.pk]),
            ({"assignee": str(self.outside_agent_id)}, []),
        ):
            with self.subTest(params=params):
                response = self.client.get(self.url, params)
                self.assertEqual(response.status_code, 200)
                self.assertEqual([ticket.pk for ticket in response.context["ticket_page"]], expected)
                self.assertEqual(response.context["summary"]["overdue"], 1)
