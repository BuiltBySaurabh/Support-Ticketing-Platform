from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework.test import APITestCase

from organizations.models import Membership, Organization

from .models import Ticket


class TicketModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model().objects.create_user(username="alex")
        cls.northwind = Organization.objects.create(name="Northwind", slug="northwind")
        contoso = Organization.objects.create(name="Contoso", slug="contoso")

        cls.requester = Membership.objects.create(
            user=user, organization=cls.northwind, role=Membership.Role.CUSTOMER
        )
        cls.other_membership = Membership.objects.create(
            user=user, organization=contoso, role=Membership.Role.AGENT
        )

    def make_ticket(self):
        return Ticket(
            organization=self.northwind,
            requester=self.requester,
            subject="Cannot sign in",
            description="The login page keeps returning me to the form.",
        )

    def test_new_ticket_is_open_normal_and_unassigned(self):
        ticket = self.make_ticket()
        ticket.full_clean()
        ticket.save()
        ticket.refresh_from_db()

        self.assertEqual(ticket.status, Ticket.Status.OPEN)
        self.assertEqual(ticket.priority, Ticket.Priority.NORMAL)
        self.assertIsNone(ticket.assignee_id)

    def test_database_rejects_cross_organization_memberships(self):
        for field in ("requester", "assignee"):
            with self.subTest(field=field):
                ticket = self.make_ticket()
                setattr(ticket, field, self.other_membership)

                with self.assertRaises(IntegrityError) as result:
                    with transaction.atomic():
                        ticket.save()

                self.assertEqual(
                    result.exception.__cause__.diag.constraint_name,
                    f"ticket_{field}_same_organization_fk",
                )
    def test_rejects_memberships_from_another_organization(self):
        for field in ("requester", "assignee"):
            with self.subTest(field=field):
                ticket = self.make_ticket()
                setattr(ticket, field, self.other_membership)
                with self.assertRaises(ValidationError) as result:
                    ticket.full_clean()
                self.assertIn(field, result.exception.message_dict)

class TicketListTests(APITestCase):
    def test_customer_sees_only_their_own_tickets(self):
        users = get_user_model()
        alex = users.objects.create_user(username="alex-list")
        sam = users.objects.create_user(username="sam-list")
        organization = Organization.objects.create(
            name="Northwind", slug="northwind"
        )
        alex_membership = Membership.objects.create(
            user=alex, organization=organization, role=Membership.Role.CUSTOMER
        )
        sam_membership = Membership.objects.create(
            user=sam, organization=organization, role=Membership.Role.CUSTOMER
        )

        alex_ticket = Ticket.objects.create(
            organization=organization,
            requester=alex_membership,
            subject="Cannot sign in",
            description="The login page keeps reloading.",
        )
        Ticket.objects.create(
            organization=organization,
            requester=sam_membership,
            subject="Invoice question",
            description="I need a copy of my invoice.",
        )

        self.client.force_login(alex)
        response = self.client.get(reverse("ticket-list", kwargs={"slug": "northwind"}))

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual([ticket["id"] for ticket in payload["results"]], [alex_ticket.pk])

    def _create_customer_ticket(self, organization, username):
        user = get_user_model().objects.create_user(username=username)
        membership = Membership.objects.create(
            user=user, organization=organization, role=Membership.Role.CUSTOMER
        )
        return Ticket.objects.create(
            organization=organization,
            requester=membership,
            subject=f"Support request from {username}",
            description="I need help with my account.",
        )

    def test_agent_sees_only_their_organization_queue(self):
        northwind = Organization.objects.create(name="Northwind", slug="northwind")
        contoso = Organization.objects.create(name="Contoso", slug="contoso")
        agent = get_user_model().objects.create_user(username="northwind-agent")
        Membership.objects.create(
            user=agent, organization=northwind, role=Membership.Role.AGENT
        )
        first = self._create_customer_ticket(northwind, "alex")
        second = self._create_customer_ticket(northwind, "sam")
        self._create_customer_ticket(contoso, "casey")

        self.client.force_login(agent)
        response = self.client.get(
            reverse("ticket-list", kwargs={"slug": northwind.slug})
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["count"], 2)
        self.assertCountEqual(
            [ticket["id"] for ticket in payload["results"]],
            [first.pk, second.pk],
        )

    def test_agent_from_another_organization_gets_404(self):
        northwind = Organization.objects.create(name="Northwind", slug="northwind")
        contoso = Organization.objects.create(name="Contoso", slug="contoso")
        agent = get_user_model().objects.create_user(username="contoso-agent")
        Membership.objects.create(
            user=agent, organization=contoso, role=Membership.Role.AGENT
        )
        self._create_customer_ticket(northwind, "alex")

        self.client.force_login(agent)
        response = self.client.get(
            reverse("ticket-list", kwargs={"slug": northwind.slug})
        )

        self.assertEqual(response.status_code, 404)