from django.core.exceptions import ValidationError
from django.utils.html import format_html
from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group
from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm, UserCreationForm, UserChangeForm

from .models import CampusEnrollment, User


class CampusUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email",)


class CampusUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User

    def clean(self):
        cleaned = super().clean()
        groups = cleaned.get("groups")
        is_staff = cleaned.get("is_staff", self.instance.is_staff)
        has_admin = (
            any(group.name == "Admin" for group in groups)
            if groups is not None
            else (self.instance.pk and self.instance.groups.filter(name="Admin").exists())
        )
        if has_admin and not is_staff:
            raise ValidationError(
                {"is_staff": "Admin-group accounts must have Staff status enabled so they can sign into /admin/."}
            )
        return cleaned


@admin.register(User)
class CampusUserAdmin(UserAdmin, ModelAdmin):
    change_password_form = AdminPasswordChangeForm
    add_form = CampusUserCreationForm
    form = CampusUserChangeForm
    readonly_fields = ("uuid", "last_login", "date_joined")
    fieldsets = (
        (None, {"fields": ("email", "password", "uuid")}),
        ("Profile", {"fields": ("first_name", "last_name", "department")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = ((None, {
        "classes": ("wide",), "fields": ("email", "usable_password", "password1", "password2"),
    }),)
    list_display = ("email", "first_name", "last_name", "department", "roles", "is_active")
    list_filter = ("is_active", "groups", "department")
    list_per_page = 30

    @admin.display(description="Campus roles")
    def roles(self, user):
        names = [group.name for group in user.groups.all()]
        roles = ", ".join(names)
        if user.is_staff or user.is_superuser or "Admin" in names:
            return format_html('<span class="admin-role" data-tone="admin">{}</span>', roles or "Administrator")
        return roles

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("groups")

    def has_delete_permission(self, request, obj=None):
        # Ticket ownership and audit references outlive active accounts.
        return False

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        if request.user.is_superuser:
            return fields
        return (*fields, "is_staff", "is_superuser", "user_permissions", "groups")

    def has_change_permission(self, request, obj=None):
        if obj and not request.user.is_superuser:
            if obj.is_staff or obj.is_superuser or obj.groups.filter(name__in=("Admin", "Support")).exists():
                return False
        return super().has_change_permission(request, obj)
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)


admin.site.unregister(Group)


@admin.register(Group)
class CampusGroupAdmin(GroupAdmin, ModelAdmin):
    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(CampusEnrollment)
class CampusRosterAdmin(ModelAdmin):
    list_display = ("campus_id", "role", "email", "roster_verified", "activated")
    list_filter = ("role", "roster_verified")
    search_fields = ("email", "campus_id")
    ordering = ("campus_id",)
    readonly_fields = ("campus_id", "role", "email", "roster_verified", "enrolled_user")

    @admin.display(boolean=True, description="Account created")
    def activated(self, entry):
        return entry.enrolled_user_id is not None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
