from django.db import models

class Email(models.Model):
    gmail_id = models.CharField(max_length=255, unique=True)
    subject = models.CharField(max_length=500)
    received_at = models.DateTimeField()
    received_for = models.EmailField(max_length = 254)
    gmail_url = models.URLField(max_length=500)