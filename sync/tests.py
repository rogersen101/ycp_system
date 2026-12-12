from uuid import uuid4
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from .models import SyncOperation

User = get_user_model()

class SyncOperationAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="sync-user@example.test", password="Test-password-12345",
            full_name="Sync User"
        )
        self.other_user = User.objects.create_user(
            email="other-user@example.test", password="Test-password-12345",
            full_name="Other User"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_unauthenticated_request_is_rejected(self):
        response = APIClient().get("/sync/api/operations/")
        self.assertEqual(response.status_code, 401)

    def test_create_and_deduplicate_operation(self):
        operation_id = uuid4()
        body = {"operation_id": str(operation_id), "operation_type": "learning.progress",
                "payload": {"completed": True}}
        first = self.client.post("/sync/api/operations/", body, format="json")
        second = self.client.post("/sync/api/operations/", body, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(SyncOperation.objects.filter(
            user=self.user, operation_id=operation_id).count(), 1)

    def test_user_cannot_read_another_users_operation(self):
        obj = SyncOperation.objects.create(
            user=self.other_user, operation_id=uuid4(),
            operation_type="learning.progress", payload={"completed": True}
        )
        response = self.client.get(f"/sync/api/operations/{obj.operation_id}/")
        self.assertEqual(response.status_code, 404)
