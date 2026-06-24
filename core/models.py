from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    ROLE_ADMIN = "admin"
    ROLE_STAFF = "staff"
    ROLE_CHOICES = [
        (ROLE_ADMIN, "Admin"),
        (ROLE_STAFF, "Staff"),
    ]

    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=ROLE_STAFF)

    @property
    def is_admin_user(self):
        return self.role == self.ROLE_ADMIN or self.is_superuser

    @property
    def is_staff_user(self):
        return self.role in (self.ROLE_STAFF, self.ROLE_ADMIN) or self.is_superuser

    def __str__(self):
        return self.email or self.username
