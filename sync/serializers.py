import json
from rest_framework import serializers
from .models import SyncOperation

class SyncOperationCreateSerializer(serializers.Serializer):
    operation_id = serializers.UUIDField()
    operation_type = serializers.RegexField(regex=r"^[a-z][a-z0-9_.-]{1,99}$", max_length=100)
    payload = serializers.DictField()

    def validate_payload(self, value):
        try:
            encoded = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
        except (TypeError, ValueError):
            raise serializers.ValidationError("Payload must contain valid JSON data.")
        if len(encoded.encode("utf-8")) > 256 * 1024:
            raise serializers.ValidationError("Payload is too large. Maximum size is 256 KB.")
        return value

class SyncOperationReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = SyncOperation
        fields = ("id", "operation_id", "operation_type", "payload", "status",
                  "error_message", "created_at", "processed_at")
        read_only_fields = fields
