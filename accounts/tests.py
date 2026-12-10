from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from organizations.models import Membership, Organization


class CurrentUserTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.user = users.objects.create_user(username="alex")
        cls.other_user = users.objects.create_user(username="sam")

        northwind = Organization.objects.create(name="Northwind", slug="northwind")
        contoso = Organization.objects.create(name="Contoso", slug="contoso")
        archived = Organization.objects.create(
            name="Archived", slug="archived", is_active=False
        )
        private = Organization.objects.create(name="Private", slug="private")

        Membership.objects.create(
            user=cls.user, organization=northwind, role=Membership.Role.AGENT
        )
        Membership.objects.create(
            user=cls.user,
            organization=contoso,
            role=Membership.Role.CUSTOMER,
            is_active=False,
        )
        Membership.objects.create(
            user=cls.user, organization=archived, role=Membership.Role.CUSTOMER
        )
        Membership.objects.create(
            user=cls.other_user, organization=private, role=Membership.Role.ADMIN
        )

    def test_anonymous_request_is_denied(self):
        response = self.client.get(reverse("current-user"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_returns_only_my_active_memberships_in_active_organizations(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("current-user"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["username"], "alex")
        memberships = response.json()["memberships"]
        self.assertEqual(
            [(item["organization_slug"], item["role"]) for item in memberships],
            [("northwind", "agent")],
        )

    def test_user_without_memberships_gets_empty_list(self):
        user = get_user_model().objects.create_user(username="new-user")
        self.client.force_login(user)
        response = self.client.get(reverse("current-user"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["memberships"], [])