from django.conf import settings
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.http import HttpResponse
from functools import wraps

from django.urls import include, path, re_path
from django.views.generic import RedirectView

from core.health import health
from core.browser import portal
from core.errors import error_response
from accounts.enrollment import signup
from accounts.forms import CampusLoginForm
from accounts.views import me
from accounts.permissions import can_read_all, uses_admin_workspace
from .admin import workspace
from incidents.dashboard import dashboard
from incidents.batches import batch_command, batch_recovery, batch_status
from incidents.ticket_priority import ticket_priority
from incidents.views import agents, classification, incident_detail, incidents, matches, members, review_queue
from publications.views import preview_publication, publications
from tickets.views import categories, detail, submissions, tickets
from tickets.evidence import ticket_files, ticket_image
from tickets.workflow import change_status, history


admin.site.site_url = "/admin/"


def regular_api(view):
    @wraps(view)
    def guarded(request, *args, **kwargs):
        if uses_admin_workspace(request.user):
            return error_response(request, 403, "admin_workspace_required", "Use the Admin workspace for this account.")
        return view(request, *args, **kwargs)

    return guarded


def admin_api(view):
    @wraps(view)
    def guarded(request, *args, **kwargs):
        if not admin.site.has_permission(request) or not can_read_all(request.user):
            return error_response(request, 403, "FORBIDDEN", "Administrator access required.")
        return view(request, *args, **kwargs)

    return guarded


def api_not_found(request, _unmatched=""):
    if not request.user.is_authenticated:
        return error_response(request, 403)
    return error_response(request, 404, "NOT_FOUND", "Endpoint not found.")


api_patterns = [
    path("health/", health),
    path("me/", me),
    path("categories/", categories),
    path("support/dashboard/", dashboard, {"mode": "summary"}),
    path("support/queue/", dashboard, {"mode": "queue"}),
    path("support/tickets/", dashboard, {"mode": "tickets"}),
    path("support/refresh/", dashboard, {"mode": "refresh"}),
    path("support/agents/", agents),
    path("support/review/", review_queue),
    path("incidents/<str:incident_id>/start/", batch_command, {"action": "start"}),
    path("incidents/<str:incident_id>/resolve/", batch_command, {"action": "resolve"}),
    path("incidents/<str:incident_id>/batches/<str:batch_id>/retry-item/", batch_recovery,
         {"action": "retry_batch_item"}),
    path("incidents/<str:incident_id>/batches/<str:batch_id>/abort/", batch_recovery,
         {"action": "abort_batch"}),
    path("batches/<str:batch_id>/", batch_status),
    path("batches/<str:batch_id>/retry/", batch_status, {"retry": True}),
    path("publications/", publications),
    path("publications/<str:publication_id>/", publications),
    path("support/publications/", publications, {"editor": True}),
    path("support/publications/preview/", preview_publication),
    path("support/publications/<str:publication_id>/", publications, {"editor": True}),
    path("incidents/", incidents),
    path("incidents/<str:incident_id>/", incident_detail),
    path("incidents/<str:incident_id>/members/", members),
    path("tickets/", tickets),
    path("tickets/submission/", submissions),
    path("tickets/<str:ticket_id>/", detail),
    path("tickets/<str:ticket_id>/priority/", ticket_priority),
    path("tickets/<str:ticket_id>/status/", change_status),
    path("tickets/<str:ticket_id>/matches/", matches),
    path("tickets/<str:ticket_id>/classification/", classification),
    path("tickets/<str:ticket_id>/history/", history),
    path("tickets/<str:ticket_id>/files/", ticket_files),
    path("tickets/<str:ticket_id>/files/<str:file_id>/", ticket_image),
]

admin_api_patterns = [
    path("support/dashboard/", admin_api(dashboard), {"mode": "admin_summary"}),
    *[
        path(str(route.pattern), admin_api(route.callback), route.default_args)
        for route in api_patterns if str(route.pattern) != "support/dashboard/"
    ],
    path("", admin_api(api_not_found)),
    path("<path:_unmatched>", admin_api(api_not_found)),
]

def favicon(request):
    icon = (settings.BASE_DIR / "accounts/static/accounts/favicon.svg").read_bytes()
    return HttpResponse(icon, content_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


urlpatterns = [
    path("favicon.ico", favicon),
    path("accounts/login/", LoginView.as_view(authentication_form=CampusLoginForm,
                                                extra_context={"roster_signup_enabled": settings.ROSTER_SIGNUP_ENABLED}), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("accounts/signup/", signup, name="signup"),
    path("accounts/activate/", RedirectView.as_view(pattern_name="signup")),
    path("api/", include([
        path(str(route.pattern), regular_api(route.callback), route.default_args)
        for route in api_patterns
    ] + [path("", regular_api(api_not_found)), path("<path:_unmatched>", regular_api(api_not_found))])),
    path("admin/api/", include(admin_api_patterns)),
    re_path(r"^admin/(?:support|tickets)(?:/.*)?$", admin.site.admin_view(workspace)),
    path("admin/", admin.site.urls),
]

if settings.FRONTEND_DIST:
    urlpatterns += [re_path(r"^(?!api(?:/|$)|admin(?:/|$)|accounts(?:/|$)|static(?:/|$)).*$", portal)]

handler400 = "core.errors.bad_request_view"
handler403 = "core.errors.permission_denied_view"
handler404 = "core.errors.page_not_found_view"
handler500 = "core.errors.server_error_view"
