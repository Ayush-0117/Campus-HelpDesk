from django.conf import settings
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from functools import wraps

from django.urls import include, path, re_path
from django.views.generic import RedirectView
from django.views.decorators.cache import never_cache

from core.health import health
from core.browser import portal
from core.errors import error_response
from accounts.enrollment import signup
from accounts.forms import CampusLoginForm
from accounts.views import me
from accounts.permissions import can_read_all, uses_admin_workspace
from .admin import workspace
from incidents.dashboard import dashboard
from incidents.batches import batch_command, batch_status
from incidents.ticket_priority import ticket_priority
from incidents.views import agents, classification, incident_detail, incidents, matches, members, review_queue
from publications.views import publications
from tickets.views import categories, detail, submissions, tickets
from tickets.evidence import ticket_files, ticket_image
from tickets.workflow import change_status, history


admin.site.site_header = "Campus Helpdesk administration"

admin.site.site_title = "Campus account administration"
admin.site.index_title = "Administration overview"
admin.site.site_url = "/admin/"

def regular_api(view):
    @wraps(view)
    def guarded(request, *args, **kwargs):
        if uses_admin_workspace(request.user):
            return error_response(request, 403, "admin_workspace_required", "Use the Admin workspace for this account.")
        return view(request, *args, **kwargs)

    return never_cache(guarded)


def admin_api(view):
    @wraps(view)
    def guarded(request, *args, **kwargs):
        if not admin.site.has_permission(request) or not can_read_all(request.user):
            return error_response(request, 403, "FORBIDDEN", "Administrator access required.")
        return view(request, *args, **kwargs)

    return never_cache(guarded)


api_patterns = [
    path("health/", never_cache(health)),
    path("me/", never_cache(me)),
    path("categories/", never_cache(categories)),
    path("support/dashboard/", never_cache(dashboard), {"mode": "summary"}),
    path("support/queue/", never_cache(dashboard), {"mode": "queue"}),
    path("support/tickets/", never_cache(dashboard), {"mode": "tickets"}),
    path("support/refresh/", never_cache(dashboard), {"mode": "refresh"}),
    path("support/agents/", never_cache(agents)),
    path("support/review/", never_cache(review_queue)),
    path("incidents/<str:incident_id>/start/", never_cache(batch_command), {"action": "start"}),
    path("incidents/<str:incident_id>/resolve/", never_cache(batch_command), {"action": "resolve"}),
    path("batches/<str:batch_id>/", never_cache(batch_status)),
    path("batches/<str:batch_id>/retry/", never_cache(batch_status), {"retry": True}),
    path("publications/", never_cache(publications)),
    path("publications/<str:publication_id>/", never_cache(publications)),
    path("support/publications/", never_cache(publications), {"editor": True}),
    path("support/publications/<str:publication_id>/", never_cache(publications), {"editor": True}),
    path("incidents/", never_cache(incidents)),
    path("incidents/<str:incident_id>/", never_cache(incident_detail)),
    path("incidents/<str:incident_id>/members/", never_cache(members)),
    path("tickets/", never_cache(tickets)),
    path("tickets/submission/", never_cache(submissions)),
    path("tickets/<str:ticket_id>/", never_cache(detail)),
    path("tickets/<str:ticket_id>/priority/", never_cache(ticket_priority)),
    path("tickets/<str:ticket_id>/status/", never_cache(change_status)),
    path("tickets/<str:ticket_id>/matches/", never_cache(matches)),
    path("tickets/<str:ticket_id>/classification/", never_cache(classification)),
    path("tickets/<str:ticket_id>/history/", never_cache(history)),
    path("tickets/<str:ticket_id>/files/", never_cache(ticket_files)),
    path("tickets/<str:ticket_id>/files/<str:file_id>/", never_cache(ticket_image)),
]

admin_api_patterns = [
    path("support/dashboard/", admin_api(dashboard), {"mode": "admin_summary"}),
    *[
        path(str(route.pattern), admin_api(route.callback), route.default_args)
        for route in api_patterns if str(route.pattern) not in ("health/", "support/dashboard/")
    ],
]

urlpatterns = [
    path("accounts/login/", LoginView.as_view(authentication_form=CampusLoginForm,
                                                extra_context={"roster_signup_enabled": settings.ROSTER_SIGNUP_ENABLED}), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("accounts/signup/", signup, name="signup"),
    path("accounts/activate/", RedirectView.as_view(pattern_name="signup")),
    path("api/", include([
        path(str(route.pattern), regular_api(route.callback), route.default_args)
        for route in api_patterns
    ])),
    path("admin/api/", include(admin_api_patterns)),
    re_path(r"^admin/(?:support|tickets)(?:/.*)?$", admin.site.admin_view(workspace)),
    path("admin/", admin.site.urls),
]

if settings.FRONTEND_DIST:
    urlpatterns += [re_path(r"^(?!api(?:/|$)|admin(?:/|$)|accounts(?:/|$)|static(?:/|$)).*$", portal)]
