from django.conf import settings
from django.http import FileResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


@never_cache
@require_safe
def portal(request):
    return frontend_page("index.html")


def frontend_page(filename):
    return FileResponse((settings.FRONTEND_DIST / filename).open("rb"), content_type="text/html; charset=utf-8")
