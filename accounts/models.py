from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user model with role-based access control for Normal User and Admin/Verifier."""

    class Role(models.TextChoices):
        USER = 'USER', 'Normal User'
        ADMIN = 'ADMIN', 'Admin / Verifier'

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.USER,
    )

    @property
    def is_verifier(self) -> bool:
        """Return True if the user has Admin / Verifier privileges."""
        return self.role == self.Role.ADMIN or self.is_staff or self.is_superuser

    def __str__(self) -> str:
        return f"{self.username} ({self.get_role_display()})"
