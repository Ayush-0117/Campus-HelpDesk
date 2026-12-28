from rest_framework.decorators import api_view
from rest_framework.response import Response

from .permissions import can_read_all, group_names


@api_view(["GET"])
def me(request):
    user = request.user
    return Response({
        "uuid": user.uuid,
        "email": user.email,
        "display_name": user.get_full_name() or user.email,
        "groups": sorted(group_names(user)),
        "capabilities": {"read_all_tickets": can_read_all(user), "admin": user.is_staff and user.has_module_perms("accounts")},
    })
