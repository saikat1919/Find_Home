from django.contrib.auth.models import User
from django.db import models


class UserProfile(models.Model):
    USER_TYPES = (
        ('renter', 'Renter'),
        ('owner', 'Owner'),
        ('admin', 'Admin'),
    )

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    user_type = models.CharField(max_length=10, choices=USER_TYPES)
    phone = models.CharField(max_length=15, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "home_userprofile"

    def __str__(self):
        return f"{self.user.username} - {self.user_type}"
