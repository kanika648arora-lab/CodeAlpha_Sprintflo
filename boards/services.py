from datetime import date

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone

from .models import Notification, Project, Task, TaskActivity, UserProfile, default_avatar_color


def get_or_create_profile(user) -> UserProfile:
    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={'avatar_color': default_avatar_color(user.username)},
    )
    return profile


def format_relative_time(dt) -> str:
    """Return compact human-readable relative time (e.g. '2m ago', '2 hours ago')."""
    if not dt:
        return 'just now'
    now = timezone.now()
    delta = now - dt
    seconds = int(delta.total_seconds())
    if seconds < 60:
        return 'just now'
    minutes = seconds // 60
    if minutes < 60:
        return f'{minutes}m ago'
    hours = minutes // 60
    if hours < 24:
        return '1 hour ago' if hours == 1 else f'{hours} hours ago'
    days = hours // 24
    if days < 7:
        return '1 day ago' if days == 1 else f'{days} days ago'
    weeks = days // 7
    if weeks < 5:
        return '1 week ago' if weeks == 1 else f'{weeks} weeks ago'
    return dt.strftime('%b %d, %Y')


def format_short_date(d: date) -> str:
    if not d:
        return ''
    return d.strftime('%b %d').replace(' 0', ' ')


def serialize_user(user) -> dict | None:
    if not user:
        return None
    profile = get_or_create_profile(user)
    return {
        'id': user.id,
        'username': user.username,
        'full_name': profile.display_name,
        'role': profile.role,
        'role_subtitle': profile.role_subtitle,
        'initials': profile.initials,
        'avatar_color': profile.avatar_color,
        'avatar_url': profile.avatar.url if profile.avatar else None,
    }


def serialize_subtask(subtask) -> dict:
    return {
        'id': subtask.id,
        'title': subtask.title,
        'is_completed': subtask.is_completed,
        'position': subtask.position,
    }


def serialize_activity(activity) -> dict:
    return {
        'id': activity.id,
        'actor': serialize_user(activity.actor),
        'action_text': activity.action_text,
        'created_at': activity.created_at.isoformat(),
        'relative_time': format_relative_time(activity.created_at),
    }


def serialize_comment(comment) -> dict:
    return {
        'id': comment.id,
        'author': serialize_user(comment.author),
        'body': comment.body,
        'created_at': comment.created_at.isoformat(),
        'relative_time': format_relative_time(comment.created_at),
    }


def serialize_task(task: Task, include_details: bool = False) -> dict:
    subtasks_list = list(task.subtasks.all())
    subtasks_total = len(subtasks_list)
    subtasks_done = sum(1 for st in subtasks_list if st.is_completed)
    comments_count = task.comments.count()

    data = {
        'id': task.id,
        'project_id': task.project_id,
        'ticket_key': task.ticket_key,
        'title': task.title,
        'description': task.description,
        'status': task.status,
        'status_label': task.get_status_display(),
        'priority': task.priority,
        'priority_label': task.get_priority_display(),
        'priority_weight': task.priority_weight,
        'tag': task.tag,
        'assignee': serialize_user(task.assignee),
        'assignee_id': task.assignee_id,
        'reporter': serialize_user(task.reporter),
        'reporter_id': task.reporter_id,
        'position': task.position,
        'due_date': task.due_date.isoformat() if task.due_date else '',
        'due_date_display': format_short_date(task.due_date) if task.due_date else '',
        'due_date_full': task.due_date.strftime('%b %d, %Y') if task.due_date else '',
        'is_overdue': task.is_overdue,
        'completed_at': task.completed_at.isoformat() if task.completed_at else None,
        'completed_at_display': format_short_date(task.completed_at.date()) if task.completed_at else '',
        'subtasks_total': subtasks_total,
        'subtasks_done': subtasks_done,
        'comments_count': comments_count,
        'created_at': task.created_at.isoformat(),
        'updated_at': task.updated_at.isoformat(),
    }

    if include_details:
        data['subtasks'] = [serialize_subtask(st) for st in subtasks_list]
        data['activities'] = [
            serialize_activity(act)
            for act in task.activities.select_related('actor', 'actor__profile').all()
        ]
        data['comments'] = [
            serialize_comment(cm)
            for cm in task.comments.select_related('author', 'author__profile').all()
        ]

    return data


def serialize_project(project: Project) -> dict:
    members = project.get_all_members()
    total = project.tasks.count()
    shipped = project.tasks.filter(status=Task.STATUS_SHIPPED).count()
    percent = int((shipped * 100) / total) if total else 0
    return {
        'id': project.id,
        'name': project.name,
        'category_label': project.category_label,
        'description': project.description,
        'sprint_label': project.sprint_label,
        'sprint_duration': project.sprint_duration,
        'visibility': project.visibility,
        'accent_color': project.accent_color,
        'sprint_end_date': project.sprint_end_date.isoformat() if project.sprint_end_date else '',
        'sprint_end_display': format_short_date(project.sprint_end_date) if project.sprint_end_date else '',
        'owner_id': project.owner_id,
        'members': [serialize_user(m) for m in members],
        'total_tasks': total,
        'shipped_tasks': shipped,
        'completion_percent': percent,
        'updated_relative': format_relative_time(project.updated_at),
    }


def serialize_notification(notif: Notification) -> dict:
    target_url = f'/project/{notif.project_id}/board/' if notif.project_id else '/dashboard/'
    if notif.project_id and notif.task_id:
        target_url = f'/project/{notif.project_id}/board/?task={notif.task_id}'

    return {
        'id': notif.id,
        'message': notif.message,
        'is_read': notif.is_read,
        'project_id': notif.project_id,
        'project_name': notif.project.name if notif.project else '',
        'task_id': notif.task_id,
        'task_key': notif.task.ticket_key if notif.task else '',
        'actor': serialize_user(notif.actor),
        'created_at': notif.created_at.isoformat(),
        'relative_time': format_relative_time(notif.created_at),
        'target_url': target_url,
    }


def log_task_activity(task: Task, actor, action_text: str) -> dict:
    activity = TaskActivity.objects.create(task=task, actor=actor, action_text=action_text)
    return serialize_activity(activity)


def broadcast_board_event(project_id: int, event_name: str, actor, payload: dict, toast: str = ''):
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    actor_profile = get_or_create_profile(actor) if actor else None
    async_to_sync(channel_layer.group_send)(
        f'board_{project_id}',
        {
            'type': 'board_event',
            'event': event_name,
            'actor_id': actor.id if actor else None,
            'actor_name': actor_profile.display_name if actor_profile else 'System',
            'toast': toast,
            'payload': payload,
        },
    )


def push_unread_sync(user_id: int):
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    unread_count = Notification.objects.filter(recipient_id=user_id, is_read=False).count()
    async_to_sync(channel_layer.group_send)(
        f'user_{user_id}',
        {
            'type': 'notification_event',
            'event': 'notifications_read',
            'unread_count': unread_count,
            'notification': None,
            'toast': '',
        },
    )


def create_and_push_notification(recipient, actor, message: str, project=None, task=None, toast: str = ''):
    if not recipient:
        return None
    if actor and recipient.id == actor.id:
        return None

    notif = Notification.objects.create(
        recipient=recipient,
        actor=actor,
        project=project,
        task=task,
        message=message,
    )
    unread_count = Notification.objects.filter(recipient=recipient, is_read=False).count()
    serialized = serialize_notification(notif)

    channel_layer = get_channel_layer()
    if channel_layer:
        async_to_sync(channel_layer.group_send)(
            f'user_{recipient.id}',
            {
                'type': 'notification_event',
                'event': 'notification_created',
                'unread_count': unread_count,
                'notification': serialized,
                'toast': toast or message,
            },
        )
    return notif
