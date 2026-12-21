from django.db.models import Q

from .models import Notification, Project, Task
from .services import serialize_user


def workspace_context(request):
    """Provide shared sidebar navigation data and notification counts."""
    if not request.user.is_authenticated:
        return {}

    user = request.user
    accessible_projects = (
        Project.objects.filter(
            Q(owner=user) | Q(members=user) | Q(visibility=Project.VISIBILITY_WORKSPACE)
        )
        .distinct()
        .order_by('-updated_at', 'name')
    )
    unread_count = Notification.objects.filter(recipient=user, is_read=False).count()
    assigned_count = Task.objects.filter(
        assignee=user,
    ).exclude(status=Task.STATUS_SHIPPED).count()

    return {
        'sidebar_projects': accessible_projects,
        'unread_notifications_count': unread_count,
        'assigned_to_me_count': assigned_count,
        'current_user_profile': serialize_user(user),
    }
