from django.contrib import admin
from .models import Achievement, UserAchievement, PointTransaction, Certificate, Reward


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "points", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "description")


@admin.register(UserAchievement)
class UserAchievementAdmin(admin.ModelAdmin):
    list_display = ("user", "achievement", "awarded_by", "awarded_at")
    list_filter = ("achievement", "awarded_at")
    search_fields = ("user__email", "achievement__name")
    readonly_fields = ("awarded_at",)


@admin.register(PointTransaction)
class PointTransactionAdmin(admin.ModelAdmin):
    list_display = ("user", "transaction_type", "points", "reason", "created_at")
    list_filter = ("transaction_type", "created_at")
    search_fields = ("user__email", "reason")
    readonly_fields = ("created_at",)


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ("certificate_number", "user", "title", "status", "issued_at")
    list_filter = ("status", "issued_at")
    search_fields = ("certificate_number", "user__email", "title")
    readonly_fields = ("certificate_number", "issued_at")


@admin.register(Reward)
class RewardAdmin(admin.ModelAdmin):
    list_display = ("name", "points_required", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)

# Register your models here.
