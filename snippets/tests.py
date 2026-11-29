from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Snippet


class SnippetAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", password="StrongPass123!")
        self.other_user = User.objects.create_user(username="other", password="StrongPass123!")
        self.snippet = Snippet.objects.create(
            owner=self.owner,
            title="Hello Python",
            code="print('Hello, world!')",
            language="python",
            style="friendly",
        )
        self.list_url = reverse("snippet-list")
        self.detail_url = reverse("snippet-detail", args=[self.snippet.pk])
        self.highlight_url = reverse("snippet-highlight", args=[self.snippet.pk])

    def test_api_root_is_available(self):
        response = self.client.get("/api/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("snippets", response.data)
        self.assertIn("users", response.data)

    def test_anonymous_user_can_read_snippets(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_anonymous_user_cannot_create_snippet(self):
        response = self.client.post(
            self.list_url,
            {"title": "No access", "code": "print(1)", "language": "python", "style": "friendly"},
            format="json",
        )
        self.assertIn(response.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_authenticated_user_can_create_snippet_and_becomes_owner(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(
            self.list_url,
            {"title": "Created by API", "code": "print(2)", "language": "python", "style": "friendly"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created = Snippet.objects.get(title="Created by API")
        self.assertEqual(created.owner, self.owner)
        self.assertTrue(created.highlighted)

    def test_only_owner_can_update_snippet(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.patch(
            self.detail_url,
            {"title": "Changed by another user"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.snippet.refresh_from_db()
        self.assertEqual(self.snippet.title, "Hello Python")

    def test_owner_can_update_snippet(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(
            self.detail_url,
            {"title": "Updated title"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.snippet.refresh_from_db()
        self.assertEqual(self.snippet.title, "Updated title")

    def test_highlight_endpoint_returns_html(self):
        response = self.client.get(self.highlight_url, HTTP_ACCEPT="text/html")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("text/html", response["Content-Type"])
        self.assertIn("Hello, world", response.content.decode("utf-8"))

    def test_other_user_cannot_delete_snippet(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Snippet.objects.filter(pk=self.snippet.pk).exists())

    def test_owner_can_delete_snippet(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.delete(self.detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Snippet.objects.filter(pk=self.snippet.pk).exists())

    def test_users_endpoint_is_read_only(self):
        users_url = reverse("user-list")
        response = self.client.get(users_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.post(users_url, {"username": "new-user"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
