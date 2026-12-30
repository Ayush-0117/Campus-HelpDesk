import logging

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .models import CampusEnrollment, User

LOGGER = logging.getLogger(__name__)


CAMPUS_ID_PATTERN = r"\A[A-Za-z0-9][A-Za-z0-9._/-]{0,63}\Z"
MISMATCH = "These details could not be used to create an account. Check your campus ID and assigned email, or sign in if you already have an account."


class CampusIdentityForm(forms.Form):
    role = forms.ChoiceField(choices=CampusEnrollment.Role.choices, label="Campus role")
    campus_id = forms.RegexField(CAMPUS_ID_PATTERN, max_length=64, label="Student or Staff ID")
    email = forms.EmailField(max_length=254, label="Campus email", widget=forms.EmailInput(attrs={"autocomplete": "username"}))
    def clean_campus_id(self):
        return self.cleaned_data["campus_id"].upper()

    def clean_email(self):
        return self.cleaned_data["email"].lower()


class SignupForm(CampusIdentityForm):
    password = forms.CharField(min_length=8, max_length=128, strip=False,
                               help_text="Use 8 or more characters with an uppercase letter, a number and a symbol such as ! or @.",
                               widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    confirm_password = forms.CharField(max_length=128, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def clean(self):
        data = super().clean()
        password = data.get("password")
        confirm = data.get("confirm_password")
        if password and confirm and password != confirm:
            self.add_error("confirm_password", "Passwords do not match.")
        if password:
            if not (any(c.isupper() for c in password) and any(c.isdigit() for c in password)
                    and any(not c.isalnum() and not c.isspace() for c in password)):
                self.add_error("password", "Use at least 8 characters, an uppercase letter, a number and a symbol such as ! or @.")
            try:
                validate_password(password, User(email=data.get("email", "")))
            except ValidationError as error:
                self.add_error("password", error)
        return data


def create_account(data):
    try:
        with transaction.atomic():
            entry = CampusEnrollment.objects.select_for_update().filter(
                campus_id=data["campus_id"], role=data["role"], roster_verified=True, enrolled_user__isnull=True,
            ).first()
            # Match the approved identity exactly after normalization, independent of database collation.
            if entry is None or (entry.campus_id, entry.email) != (data["campus_id"], data["email"]):
                raise ValidationError(MISMATCH)
            if User.objects.filter(email=entry.email).exists():
                raise ValidationError(MISMATCH)
            group = Group.objects.get(name=entry.role)
            user = User.objects.create_user(email=entry.email, password=data["password"])
            user.groups.add(group)
            entry.enrolled_user = user
            entry.save(update_fields=["enrolled_user"])
    except IntegrityError as error:
        # An administrator may create the same email while the entry is being redeemed.
        if User.objects.filter(email=data["email"]).exists():
            raise ValidationError(MISMATCH) from error
        raise


@never_cache
@sensitive_post_parameters("password", "confirm_password")
@csrf_protect
@require_http_methods(["GET", "POST"])
def signup(request):
    if not settings.ROSTER_SIGNUP_ENABLED:
        raise Http404
    form = SignupForm(request.POST if request.method == "POST" else None, label_suffix="")
    if form.is_bound and form.is_valid():
        try:
            create_account(form.cleaned_data)
        except ValidationError as error:
            LOGGER.info("Signup validation rejected", extra={"request_id": getattr(request, "request_id", None)})
            form.add_error(None, error)
        else:
            messages.success(request, "Account created. Sign in with your campus email and new password.")
            return redirect("login")
    return render(request, "registration/signup.html", {"form": form})
