from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.db import IntegrityError, transaction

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

    def test_rejects_memberships_from_another_organization(self):
        for field in ("requester", "assignee"):
            with self.subTest(field=field):
                ticket = self.make_ticket()
                setattr(ticket, field, self.other_membership)

                with self.assertRaises(ValidationError) as result:
                    ticket.full_clean()

                self.assertIn(field, result.exception.message_dict)