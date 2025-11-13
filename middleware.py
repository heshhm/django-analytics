import time
import uuid
import json
import traceback
from django.db import connection
from django.utils.deprecation import MiddlewareMixin
from .models import RequestLog

class AnalyticsMiddleware(MiddlewareMixin):
    def process_request(self, request):
        request._analytics = {
            "start_time": time.time(),
            "db_start": len(connection.queries),
            "request_id": str(uuid.uuid4())[:12],
        }

    def process_exception(self, request, exception):
        analytics = getattr(request, "_analytics", {})
        analytics["exception"] = exception
        analytics["traceback"] = traceback.format_exc()
        return None

    def process_response(self, request, response):
        analytics = getattr(request, "_analytics", None)
        if not analytics:
            return response

        duration_ms = (time.time() - analytics["start_time"]) * 1000
        db_queries = len(connection.queries) - analytics.get("db_start", 0)

        # Parse body
        try:
            if request.content_type and "json" in request.content_type.lower():
                body = json.loads(request.body) if request.body else None
            else:
                body = dict(request.POST) or None
        except Exception:
            body = None

        view_name = "unknown"
        if hasattr(request, "resolver_match") and request.resolver_match:
            view_name = request.resolver_match.view_name or "unknown"

        RequestLog.objects.create(
            path=request.path,
            method=request.method,
            view_name=view_name,
            status_code=response.status_code,
            duration_ms=round(duration_ms, 2),
            db_queries=db_queries,
            user=request.user if request.user.is_authenticated else None,
            ip=request.META.get("REMOTE_ADDR"),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
            body=body,
            request_id=analytics["request_id"],
            exception_message=str(analytics.get("exception", "")) if analytics.get("exception") else None,
            traceback=analytics.get("traceback"),
        )

        return response