from django.urls import path
from . import views

app_name = "django_analytics"

urlpatterns = [
    path("dj-analytics/", views.dashboard, name="dashboard"),
    path("dj-analytics/content/", views.tab_content, name="tab_content"),
]