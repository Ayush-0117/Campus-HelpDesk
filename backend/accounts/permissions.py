from rest_framework.permissions import BasePermission


CAMPUS_GROUPS = ("Student", "Staff", "Support", "Admin")


def group_names(user):
    return set(user.groups.values_list("name", flat=True))


def uses_admin_workspace(user):
    return bool(user and user.is_authenticated and user.is_active and (
        user.is_staff or user.is_superuser or "Admin" in group_names(user)
    ))


def can_read_all(user):
    return bool(user and user.is_authenticated and user.is_active and (
        user.is_superuser or bool(group_names(user) & {"Support", "Admin"})
    ))


class CampusAccess(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return user.is_authenticated and user.is_active and (
            user.is_superuser or bool(group_names(user).intersection(CAMPUS_GROUPS))
        )
