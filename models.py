from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()

class RequestLog(models.Model):
    path = models.CharField(max_length=500)
    method = models.CharField(max_length=10)
    view_name = models.CharField(max_length=200, blank=True)
    status_code = models.PositiveSmallIntegerField()
    duration_ms = models.FloatField()
    db_queries = models.PositiveSmallIntegerField(default=0)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    timestamp = models.DateTimeField(default=timezone.now)
    body = models.JSONField(null=True, blank=True)
    request_id = models.CharField(max_length=50, unique=True)
    exception_message = models.TextField(blank=True, null=True)
    traceback = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.method} {self.path} [{self.status_code}] {self.duration_ms}ms"