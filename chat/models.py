from django.contrib.auth.models import User
from django.db import models

from listings.models import HouseListing


class ChatMessage(models.Model):
    listing = models.ForeignKey(HouseListing, on_delete=models.CASCADE)
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    client_id = models.UUIDField(null=True, editable=False)

    class Meta:
        db_table = "home_chatmessage"
        ordering = ['timestamp']
        constraints = [
            models.UniqueConstraint(fields=['sender', 'client_id'], name='chat_sender_client_id_unique'),
        ]
