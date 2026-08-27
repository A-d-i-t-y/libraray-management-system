from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user model that carries a role so JWT-authenticated requests
    can be routed to the correct dashboard/permissions.
    """

    class Role(models.TextChoices):
        AUTHOR = 'AUTHOR', 'Author'
        MEMBER = 'MEMBER', 'Member'

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=Role.choices)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    def __str__(self):
        return f"{self.email} ({self.role})"

    @property
    def is_author(self):
        return self.role == self.Role.AUTHOR

    @property
    def is_member(self):
        return self.role == self.Role.MEMBER
