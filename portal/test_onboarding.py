from datetime import timedelta
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from organizations.models import CustomerInvitation, Membership, Organization


class CustomerSignupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organization = Organization.objects.create(name="Northwind", slug="northwind")
        cls.other_organization = Organization.objects.create(name="Contoso", slug="contoso")

        def member(organization, username, role):
            user = get_user_model().objects.create_user(username=username)
            return Membership.objects.create(organization=organization, user=user, role=role)

        cls.admin = member(cls.organization, "northwind-admin", Membership.Role.ADMIN)
        cls.agent = member(cls.organization, "northwind-agent", Membership.Role.AGENT)
        cls.other_admin = member(cls.other_organization, "contoso-admin", Membership.Role.ADMIN)

    def setUp(self):
        self.invite_url = reverse("portal:invite-customer", kwargs={"slug": self.organization.slug})
        self.signup_data = {
            "username": "new-customer",
            "first_name": "New",
            "last_name": "Customer",
            "password1": "River-Canvas-65-Maple",
            "password2": "River-Canvas-65-Maple",
        }

    def issue_invitation(self):
        self.client.force_login(self.admin.user)
        response = self.client.post(self.invite_url, {"email": "new@example.test"})
        self.assertContains(response, "Invitation link")
        self.client.logout()
        return urlsplit(response.context["invitation_url"]).path

    def test_only_the_organizations_admin_can_issue_invitations(self):
        for membership in (self.agent, self.other_admin):
            with self.subTest(role=membership.role, organization=membership.organization.slug):
                self.client.force_login(membership.user)
                response = self.client.post(self.invite_url, {"email": "new@example.test"})
                self.assertEqual(response.status_code, 404)
        self.assertFalse(CustomerInvitation.objects.exists())

    def test_signup_uses_the_invited_email_and_organization_and_consumes_the_link_once(self):
        url = self.issue_invitation()
        invitation = CustomerInvitation.objects.get()
        raw_token = url.rstrip("/").split("/")[-1]
        self.assertNotEqual(invitation.token_digest, raw_token)
        self.assertContains(self.client.get(url), "Join Northwind as a customer.")

        response = self.client.post(url, {
            **self.signup_data,
            "organization": self.other_organization.pk,
            "email": "other@example.test",
            "role": Membership.Role.ADMIN,
        })
        self.assertRedirects(response, reverse("portal:my-tickets"))
        user = get_user_model().objects.get(username="new-customer")
        self.assertEqual(user.email, invitation.email)
        self.assertEqual(user.first_name, "New")
        self.assertTrue(user.check_password(self.signup_data["password1"]))
        self.assertEqual(str(user.pk), self.client.session["_auth_user_id"])
        membership = Membership.objects.get(user=user)
        self.assertEqual(membership.organization, self.organization)
        self.assertEqual(membership.role, Membership.Role.CUSTOMER)
        invitation.refresh_from_db()
        self.assertIsNotNone(invitation.used_at)

        self.client.logout()
        response = self.client.post(url, {**self.signup_data, "username": "second-customer"})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(get_user_model().objects.filter(username="second-customer").exists())

    def test_expired_invitations_and_direct_signup_cannot_create_accounts(self):
        url = self.issue_invitation()
        CustomerInvitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.client.post(url, self.signup_data).status_code, 404)
        response = self.client.post(reverse("portal:customer-signup"), self.signup_data)
        self.assertContains(response, "Ask your organization admin for an invitation link")
        self.assertFalse(get_user_model().objects.filter(username="new-customer").exists())

    def test_failed_validation_and_missing_csrf_leave_the_invitation_available(self):
        url = self.issue_invitation()
        visitor = Client(enforce_csrf_checks=True)
        self.assertEqual(visitor.post(url, self.signup_data).status_code, 403)

        response = self.client.post(url, {**self.signup_data, "password2": "mismatch"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors["password2"])
        self.assertIsNone(CustomerInvitation.objects.get().used_at)
        self.assertFalse(get_user_model().objects.filter(username="new-customer").exists())
