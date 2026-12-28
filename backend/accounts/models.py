import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **fields):
        user = self.model(email=email, **fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **fields):
        fields.setdefault("is_staff", True)
        fields.setdefault("is_superuser", True)
        if not fields["is_staff"] or not fields["is_superuser"]:
            raise ValueError("A superuser requires both administrator flags")
        return self.create_user(email, password, **fields)


class User(AbstractUser):
    username = None
    email = models.EmailField(unique=True)
    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    department = models.CharField(max_length=80, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    def clean(self):
        super().clean()
        self.email = self.email.strip().lower()
        validate_email(self.email)

    def save(self, *args, **kwargs):
        if not self._state.adding and (kwargs.get("update_fields") is None or "uuid" in kwargs["update_fields"]):
            if type(self).objects.filter(pk=self.pk).exclude(uuid=self.uuid).exists():
                raise ValidationError({"uuid": "The requester identity cannot be changed."})
        self.email = (self.email or "").strip().lower()
        validate_email(self.email)
        super().save(*args, **kwargs)
