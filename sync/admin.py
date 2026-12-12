from django.contrib import admin
from .models import SyncOperation

@admin.register(SyncOperation)
class SyncOperationAdmin(admin.ModelAdmin):
    list_display = ("operation_id", "user", "operation_type", "status", "created_at", "processed_at")
    list_filter = ("status", "operation_type", "created_at")
    search_fields = ("user__email", "operation_type", "operation_id")
    readonly_fields = ("id", "user", "operation_id", "operation_type", "payload",
                       "status", "error_message", "created_at", "processed_at")
