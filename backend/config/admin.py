import json

from unfold.sites import UnfoldAdminSite
from django.contrib import admin
from django.contrib.admin import apps as admin_apps
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.views.decorators.http import require_safe

from accounts.permissions import can_read_all


class CampusAdminSite(UnfoldAdminSite):
    enable_nav_sidebar = False
    login_template = "admin/campus_login.html"

    @property
    def login_form(self):
        from accounts.forms import CampusAdminLoginForm
        return CampusAdminLoginForm

    def index(self, request, extra_context=None):
        return super().index(request, {
            **(extra_context or {}),
            "show_operations": can_read_all(request.user),
            "admin_section": "overview",
        })


class CampusAdminConfig(admin_apps.AdminConfig):
    default_site = "config.admin.CampusAdminSite"


@require_safe
def workspace(request):
    if not can_read_all(request.user):
        raise PermissionDenied
    path = request.path_info.removeprefix("/admin/").split("/")
    section = path[1] if path[0] == "support" and len(path) > 1 else path[0]
    if section == "publications":
        section = "report" if request.GET.get("kind") == "Report" else "notice"
    context = {
        **admin.site.each_context(request),
        "show_operations": True,
        "admin_section": section,
        "is_react_workspace": True,
    }
    if settings.FRONTEND_DIST:
        manifest = json.loads((settings.FRONTEND_DIST / ".vite" / "manifest.json").read_text())
        entry = manifest["src/main.jsx"]
        styles = list(entry.get("css", []))
        for imported in entry.get("imports", []):
            styles.extend(manifest[imported].get("css", []))
        context["workspace_script"] = f"campus/{entry['file']}"
        context["workspace_css"] = [f"campus/{file}" for file in dict.fromkeys(styles)]
    return render(request, "admin/workspace.html", context)
