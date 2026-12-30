from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError

from .permissions import uses_admin_workspace


class CampusLoginForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if uses_admin_workspace(user):
            raise ValidationError("Use Admin login for this account.", code="admin_login_required")
