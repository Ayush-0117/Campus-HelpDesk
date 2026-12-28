from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.decorators.cache import never_cache

from core.health import health
from accounts.views import me
from incidents.dashboard import dashboard
from incidents.batches import batch_command, batch_status
from incidents.ticket_priority import ticket_priority
from incidents.views import agents, classification, incident_detail, incidents, matches, members, review_queue
from publications.views import publications
from tickets.views import categories, detail, tickets
from tickets.evidence import ticket_files, ticket_image
from tickets.workflow import change_status, history


admin.site.site_header = "Campus Helpdesk administration"

admin.site.site_title = "Campus account administration"
admin.site.index_title = "Accounts and permissions"
admin.site.site_url = "/"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", LoginView.as_view(), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("api/health/", never_cache(health)),
    path("api/me/", never_cache(me)),
    path("api/categories/", never_cache(categories)),
    path("api/support/dashboard/", never_cache(dashboard), {"mode": "summary"}),
    path("api/support/queue/", never_cache(dashboard), {"mode": "queue"}),
    path("api/support/tickets/", never_cache(dashboard), {"mode": "tickets"}),
    path("api/support/refresh/", never_cache(dashboard), {"mode": "refresh"}),
    path("api/support/agents/", never_cache(agents)),
    path("api/support/review/", never_cache(review_queue)),
    path("api/incidents/<str:incident_id>/start/", never_cache(batch_command), {"action": "start"}),
    path("api/incidents/<str:incident_id>/resolve/", never_cache(batch_command), {"action": "resolve"}),
    path("api/batches/<str:batch_id>/", never_cache(batch_status)),
    path("api/batches/<str:batch_id>/retry/", never_cache(batch_status), {"retry": True}),
    path("api/publications/", never_cache(publications)),
    path("api/publications/<str:publication_id>/", never_cache(publications)),
    path("api/support/publications/", never_cache(publications), {"editor": True}),
    path("api/support/publications/<str:publication_id>/", never_cache(publications), {"editor": True}),
    path("api/incidents/", never_cache(incidents)),
    path("api/incidents/<str:incident_id>/", never_cache(incident_detail)),
    path("api/incidents/<str:incident_id>/members/", never_cache(members)),
    path("api/tickets/", never_cache(tickets)),
    path("api/tickets/<str:ticket_id>/", never_cache(detail)),
    path("api/tickets/<str:ticket_id>/priority/", never_cache(ticket_priority)),
    path("api/tickets/<str:ticket_id>/status/", never_cache(change_status)),
    path("api/tickets/<str:ticket_id>/matches/", never_cache(matches)),
    path("api/tickets/<str:ticket_id>/classification/", never_cache(classification)),
    path("api/tickets/<str:ticket_id>/history/", never_cache(history)),
    path("api/tickets/<str:ticket_id>/files/", never_cache(ticket_files)),
    path("api/tickets/<str:ticket_id>/files/<str:file_id>/", never_cache(ticket_image)),
]
