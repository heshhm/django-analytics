# django_analytics/views.py
from django.http import HttpResponseRedirect
from django.shortcuts import render, reverse
from django.db.models import Avg, Count, Max, Q
from django.core.paginator import Paginator
from django.utils import timezone
from datetime import timedelta
from functools import lru_cache
from .models import RequestLog

# === CACHED VIEW DISCOVERY ===
@lru_cache(maxsize=1)
def _discover_views():
    from django.urls import get_resolver
    resolver = get_resolver()
    views = {}
    def collect(patterns, namespace=""):
        for pattern in patterns:
            if hasattr(pattern, 'url_patterns'):
                ns = (namespace + pattern.namespace + ":") if pattern.namespace else namespace
                collect(pattern.url_patterns, ns)
            elif hasattr(pattern, 'callback') and pattern.callback:
                name = pattern.name or "unknown"
                full_name = f"{namespace}{name}"
                views[full_name] = {
                    'name': full_name,
                    'url': str(pattern.pattern),
                }
    collect(resolver.url_patterns)
    return views

# === MAIN VIEWS ===
def dashboard(request):
    """Full page load"""
    return render(request, "django_analytics/dashboard.html", {
        'content_url': reverse('django_analytics:tab_content'),
        'active_tab': request.GET.get('tab', 'dashboard'),
    })

def tab_content(request):
    """HTMX partials only — BLOCK DIRECT ACCESS"""
    if not request.headers.get('HX-Request'):
        # Redirect to main dashboard with tab
        url = reverse('django_analytics:dashboard')
        tab = request.GET.get('tab', 'dashboard')
        return HttpResponseRedirect(f"{url}?tab={tab}")

    tab = request.GET.get('tab', 'dashboard')
    context = {'active_tab': tab}

    if tab == 'dashboard':
        return _render_dashboard_tab(request, context)
    elif tab == 'views':
        return _render_views_tab(request, context)
    else:
        return render(request, "django_analytics/partials/empty.html", context)

# === TAB RENDERERS ===
def _render_dashboard_tab(request, context):
    # Pagination
    page_num = int(request.GET.get('page', 1) or 1)
    recent_qs = RequestLog.objects.select_related('user').all()
    paginator = Paginator(recent_qs, 25)
    page_obj = paginator.get_page(page_num)
    recent = page_obj.object_list
    last_hour = timezone.now() - timedelta(hours=1)
    stats = RequestLog.objects.filter(timestamp__gte=last_hour).aggregate(
        total=Count('id'),
        errors=Count('id', filter=Q(status_code__gte=500)),
        avg_duration=Avg('duration_ms'),
        avg_db=Avg('db_queries'),
    )
    error_rate = (stats['errors'] / stats['total'] * 100) if stats['total'] else 0

    context.update({
        "recent": recent,
        "page_obj": page_obj,
        # ensure partial templates can build HX links
        "content_url": reverse('django_analytics:tab_content'),
        "error_rate": round(error_rate, 2),
        "avg_duration": round(stats['avg_duration'] or 0, 2),
        "total_requests": stats['total'],
        "avg_db": round(stats['avg_db'] or 0, 1),
    })
    return render(request, "django_analytics/partials/dashboard_tab.html", context)

def _render_views_tab(request, context):
    all_views = _discover_views()
    view_names = list(all_views.keys())

    stats = (
        RequestLog.objects
        .filter(view_name__in=view_names)
        .values('view_name')
        .annotate(
            avg_duration=Avg('duration_ms'),
            total_calls=Count('id'),
            error_rate=Count('id', filter=Q(status_code__gte=500)) * 100.0 / Count('id'),
            last_called=Max('timestamp'),
            db_avg=Avg('db_queries'),
        )
    )
    stats_dict = {s['view_name']: s for s in stats}

    view_list = []
    for name, info in all_views.items():
        # derive application/namespace (everything before the first ':')
        if ':' in name:
            app = name.split(':', 1)[0]
        else:
            app = 'root'
        stat = stats_dict.get(name, {})
        view_list.append({
            'app': app,
            'name': name,
            'url': info['url'],
            'avg_duration': round(stat.get('avg_duration') or 0, 2),
            'total_calls': stat.get('total_calls') or 0,
            'error_rate': round(stat.get('error_rate') or 0, 2),
            'last_called': stat.get('last_called'),
            'db_avg': round(stat.get('db_avg') or 0, 1),
        })
    # collect application list for frontend filter
    apps = sorted({v['app'] for v in view_list})
    context['apps'] = apps
    context['views'] = sorted(view_list, key=lambda x: x['total_calls'], reverse=True)
    return render(request, "django_analytics/partials/views_tab.html", context)