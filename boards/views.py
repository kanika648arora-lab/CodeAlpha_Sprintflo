import json
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Max, Q
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .models import (
    Comment,
    Notification,
    Project,
    Subtask,
    Task,
    UserProfile,
    default_avatar_color,
)
from .services import (
    broadcast_board_event,
    create_and_push_notification,
    get_or_create_profile,
    log_task_activity,
    push_unread_sync,
    serialize_comment,
    serialize_notification,
    serialize_project,
    serialize_subtask,
    serialize_task,
    serialize_user,
)


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}


def _require_project_access(request, project: Project, api: bool = False):
    if not project.user_has_access(request.user):
        if api:
            return JsonResponse({'error': 'You do not have access to this private project.'}, status=403)
        raise PermissionDenied('You do not have access to this private project.')
    return None


def _parse_due_date(value) -> date | None:
    if not value:
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        return None


def _project_stats(project: Project) -> dict:
    total = project.tasks.count()
    shipped = project.tasks.filter(status=Task.STATUS_SHIPPED).count()
    percent = int((shipped * 100) / total) if total else 0
    return {
        'total_tasks': total,
        'shipped_tasks': shipped,
        'completion_percent': percent,
    }


def _rebalance_column(project: Project, status: str, moved_task_id: int | None = None, target_pos: int | None = None):
    tasks = list(project.tasks.filter(status=status).order_by('position', 'id'))
    if moved_task_id is not None and target_pos is not None:
        moved = None
        others = []
        for t in tasks:
            if t.id == moved_task_id:
                moved = t
            else:
                others.append(t)
        if moved is not None:
            clamped = max(0, min(int(target_pos), len(others)))
            others.insert(clamped, moved)
            tasks = others

    for idx, t in enumerate(tasks):
        if t.position != idx:
            Task.objects.filter(pk=t.id).update(position=idx)


# ---------------------------------------------------------------------------
# Public & Auth Views
# ---------------------------------------------------------------------------

def home_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return redirect('login')


@require_http_methods(['GET', 'POST'])
def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    error = None
    identifier = ''
    if request.method == 'POST':
        identifier = request.POST.get('username', '').strip().lstrip('@')
        password = request.POST.get('password', '')

        auth_username = identifier
        if '@' in identifier:
            matched_user = User.objects.filter(email__iexact=identifier).first()
            if matched_user:
                auth_username = matched_user.username

        user = authenticate(request, username=auth_username, password=password)
        if user is not None:
            login(request, user)
            next_url = request.POST.get('next') or request.GET.get('next') or 'dashboard'
            return redirect(next_url)
        error = 'Invalid username/email or password. Try aisha / Password@123.'

    return render(request, 'boards/login.html', {
        'error': error,
        'identifier': identifier,
        'next': request.GET.get('next', ''),
    })


@require_http_methods(['GET', 'POST'])
def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    roles = [choice[0] for choice in UserProfile.ROLE_CHOICES]
    form_data = {
        'full_name': '',
        'username': '',
        'email': '',
        'role': UserProfile.ROLE_BACKEND,
    }
    error = None

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        raw_username = request.POST.get('username', '').strip().lstrip('@').lower()
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        role = request.POST.get('role', UserProfile.ROLE_FULLSTACK).strip()

        if role not in roles:
            role = UserProfile.ROLE_FULLSTACK

        form_data = {
            'full_name': full_name,
            'username': raw_username,
            'email': email,
            'role': role,
        }

        if not full_name or not raw_username or not email or not password:
            error = 'All fields are required to create your SprintFlo account.'
        elif len(password) < 6:
            error = 'Password must be at least 6 characters long.'
        elif User.objects.filter(username__iexact=raw_username).exists():
            error = f'Username "@{raw_username}" is already taken.'
        elif User.objects.filter(email__iexact=email).exists():
            error = 'An account with this email already exists.'
        else:
            name_parts = full_name.split(None, 1)
            first_name = name_parts[0]
            last_name = name_parts[1] if len(name_parts) > 1 else ''
            with transaction.atomic():
                user = User.objects.create_user(
                    username=raw_username,
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                )
                profile = get_or_create_profile(user)
                profile.role = role
                profile.avatar_color = default_avatar_color(raw_username)
                profile.save()
            login(request, user)
            return redirect('dashboard')

    return render(request, 'boards/register.html', {
        'roles': roles,
        'form_data': form_data,
        'error': error,
    })


@require_http_methods(['GET', 'POST'])
def logout_view(request):
    logout(request)
    return redirect('login')


# ---------------------------------------------------------------------------
# Authenticated Workspace Pages
# ---------------------------------------------------------------------------

@login_required
def dashboard_view(request):
    user = request.user
    projects_qs = (
        Project.objects.filter(
            Q(owner=user) | Q(members=user) | Q(visibility=Project.VISIBILITY_WORKSPACE)
        )
        .distinct()
        .prefetch_related('members__profile', 'tasks')
        .order_by('-updated_at', 'name')
    )
    projects = [serialize_project(p) for p in projects_qs]
    return render(request, 'boards/dashboard.html', {
        'projects': projects,
        'projects_json': json.dumps(projects),
        'active_nav': 'projects',
        'duration_choices': [c[0] for c in Project.DURATION_CHOICES],
        'visibility_choices': [c[0] for c in Project.VISIBILITY_CHOICES],
    })


@login_required
def project_board_view(request, project_id: int):
    project = get_object_or_404(Project, pk=project_id)
    if not project.user_has_access(request.user):
        return HttpResponseForbidden(
            render(request, 'boards/403.html', {'project': project}).content
        )

    tasks_qs = (
        project.tasks.select_related('assignee__profile', 'reporter__profile')
        .prefetch_related('subtasks', 'comments')
        .order_by('position', 'id')
    )
    tasks_data = [serialize_task(t) for t in tasks_qs]
    project_data = serialize_project(project)

    initial_task_id = request.GET.get('task')
    return render(request, 'boards/board.html', {
        'project': project,
        'project_data': project_data,
        'tasks_data': tasks_data,
        'project_json': json.dumps(project_data),
        'tasks_json': json.dumps(tasks_data),
        'initial_task_id': initial_task_id or '',
        'status_choices': Task.STATUS_CHOICES,
        'priority_choices': Task.PRIORITY_CHOICES,
        'tag_choices': [c[0] for c in Task.TAG_CHOICES],
        'visibility_choices': [c[0] for c in Project.VISIBILITY_CHOICES],
        'duration_choices': [c[0] for c in Project.DURATION_CHOICES],
        'is_owner': project.owner_id == request.user.id,
        'active_nav': f'project_{project.id}',
    })


@login_required
def assigned_to_me_view(request):
    tasks_qs = (
        Task.objects.filter(assignee=request.user)
        .select_related('project', 'assignee__profile', 'reporter__profile')
        .prefetch_related('subtasks', 'comments')
        .order_by('status', 'due_date', '-updated_at')
    )
    grouped = {
        'in_progress': {'label': 'In Progress', 'tasks': []},
        'in_review': {'label': 'In Review', 'tasks': []},
        'backlog': {'label': 'Backlog', 'tasks': []},
        'shipped': {'label': 'Shipped', 'tasks': []},
    }
    for task in tasks_qs:
        if task.project.user_has_access(request.user):
            item = serialize_task(task)
            item['project_name'] = task.project.name
            item['project_accent'] = task.project.accent_color
            grouped[task.status]['tasks'].append(item)

    return render(request, 'boards/assigned.html', {
        'grouped_tasks': grouped,
        'total_assigned': sum(len(g['tasks']) for g in grouped.values()),
        'active_nav': 'assigned',
    })


@login_required
def notifications_view(request):
    tab = request.GET.get('tab', 'all')
    notifs_qs = Notification.objects.filter(recipient=request.user).select_related(
        'actor__profile', 'project', 'task'
    )
    if tab == 'unread':
        notifs_qs = notifs_qs.filter(is_read=False)

    notifs = [serialize_notification(n) for n in notifs_qs[:100]]
    return render(request, 'boards/notifications.html', {
        'notifications_list': notifs,
        'active_tab': tab,
        'active_nav': 'notifications',
    })


# ---------------------------------------------------------------------------
# JSON API Endpoints
# ---------------------------------------------------------------------------

@login_required
@require_GET
def api_user_search(request):
    query = request.GET.get('q', '').strip()
    project_id = request.GET.get('project_id')

    users_qs = User.objects.select_related('profile').order_by('first_name', 'username')
    if query:
        clean_q = query.lstrip('@')
        users_qs = users_qs.filter(
            Q(username__icontains=clean_q)
            | Q(first_name__icontains=clean_q)
            | Q(last_name__icontains=clean_q)
            | Q(email__icontains=clean_q)
        )

    exclude_ids = set()
    if project_id:
        project = Project.objects.filter(pk=project_id).first()
        if project and project.user_has_access(request.user):
            exclude_ids = set(project.members.values_list('id', flat=True))
            exclude_ids.add(project.owner_id)

    results = []
    for u in users_qs[:15]:
        if u.id in exclude_ids:
            continue
        results.append(serialize_user(u))

    return JsonResponse({'users': results})


@login_required
@require_POST
def api_project_create(request):
    data = _json_body(request)
    name = (data.get('name') or '').strip()
    if not name:
        return JsonResponse({'error': 'Project name is required.'}, status=400)

    description = (data.get('description') or '').strip()
    category_label = (data.get('category_label') or 'TEAM • SPRINT').strip().upper()[:60]
    sprint_duration = data.get('sprint_duration') or Project.DURATION_2W
    visibility = data.get('visibility') or Project.VISIBILITY_PRIVATE
    sprint_label = (data.get('sprint_label') or 'Sprint 1 • Core Features').strip()
    member_ids = data.get('member_ids') or []

    days_map = {
        Project.DURATION_1W: 7,
        Project.DURATION_2W: 14,
        Project.DURATION_4W: 28,
    }
    end_date = timezone.localdate() + timedelta(days=days_map.get(sprint_duration, 14))
    accent = default_avatar_color(name)

    with transaction.atomic():
        project = Project.objects.create(
            name=name,
            category_label=category_label,
            description=description,
            sprint_label=sprint_label,
            sprint_duration=sprint_duration,
            visibility=visibility,
            accent_color=accent,
            sprint_end_date=end_date,
            owner=request.user,
        )
        project.members.add(request.user)

        invited_users = User.objects.filter(id__in=member_ids).exclude(id=request.user.id)
        actor_profile = get_or_create_profile(request.user)
        for member in invited_users:
            project.members.add(member)
            create_and_push_notification(
                recipient=member,
                actor=request.user,
                project=project,
                message=f"{actor_profile.display_name.split()[0]} invited you to '{project.name}'",
                toast=f"You were invited to {project.name}",
            )

    return JsonResponse({
        'project': serialize_project(project),
        'redirect_url': f'/project/{project.id}/board/',
    }, status=201)


@login_required
@require_http_methods(['PATCH', 'DELETE'])
def api_project_detail(request, project_id: int):
    project = get_object_or_404(Project, pk=project_id)
    denied = _require_project_access(request, project, api=True)
    if denied:
        return denied

    if project.owner_id != request.user.id:
        return JsonResponse({'error': 'Only the project owner can modify or delete this project.'}, status=403)

    if request.method == 'DELETE':
        project.delete()
        return JsonResponse({'deleted': True, 'redirect_url': '/dashboard/'})

    data = _json_body(request)
    for field in ['name', 'category_label', 'description', 'sprint_label', 'sprint_duration', 'visibility']:
        if field in data and data[field] is not None:
            val = str(data[field]).strip()
            if field == 'name' and not val:
                return JsonResponse({'error': 'Project name cannot be empty.'}, status=400)
            setattr(project, field, val)
    if 'sprint_end_date' in data:
        project.sprint_end_date = _parse_due_date(data['sprint_end_date'])
    project.save()

    return JsonResponse({'project': serialize_project(project)})


@login_required
@require_POST
def api_project_add_members(request, project_id: int):
    project = get_object_or_404(Project, pk=project_id)
    denied = _require_project_access(request, project, api=True)
    if denied:
        return denied

    data = _json_body(request)
    member_ids = data.get('member_ids') or []
    if data.get('user_id'):
        member_ids.append(data['user_id'])

    users_to_add = list(User.objects.filter(id__in=member_ids).select_related('profile'))
    actor_profile = get_or_create_profile(request.user)
    added = []
    for member in users_to_add:
        if not project.members.filter(id=member.id).exists():
            project.members.add(member)
            member_payload = serialize_user(member)
            added.append(member_payload)
            create_and_push_notification(
                recipient=member,
                actor=request.user,
                project=project,
                message=f"{actor_profile.display_name.split()[0]} invited you to '{project.name}'",
                toast=f"Added to {project.name} by {actor_profile.display_name}",
            )
            broadcast_board_event(
                project.id,
                'member_added',
                request.user,
                {'member': member_payload, 'members': [serialize_user(m) for m in project.get_all_members()]},
                toast=f"Live update: {member_payload['full_name']} joined the board",
            )

    return JsonResponse({
        'added': added,
        'members': [serialize_user(m) for m in project.get_all_members()],
    })


@login_required
@require_GET
def api_board_data(request, project_id: int):
    project = get_object_or_404(Project, pk=project_id)
    denied = _require_project_access(request, project, api=True)
    if denied:
        return denied

    tasks_qs = (
        project.tasks.select_related('assignee__profile', 'reporter__profile')
        .prefetch_related('subtasks', 'comments')
        .order_by('position', 'id')
    )
    return JsonResponse({
        'project': serialize_project(project),
        'tasks': [serialize_task(t) for t in tasks_qs],
    })


@login_required
@require_POST
def api_task_create(request, project_id: int):
    project = get_object_or_404(Project, pk=project_id)
    denied = _require_project_access(request, project, api=True)
    if denied:
        return denied

    data = _json_body(request)
    title = (data.get('title') or '').strip()
    if not title:
        return JsonResponse({'error': 'Task title is required.'}, status=400)

    status = data.get('status') or Task.STATUS_BACKLOG
    valid_statuses = {c[0] for c in Task.STATUS_CHOICES}
    if status not in valid_statuses:
        status = Task.STATUS_BACKLOG

    priority = data.get('priority') or Task.PRIORITY_NORMAL
    if priority not in {c[0] for c in Task.PRIORITY_CHOICES}:
        priority = Task.PRIORITY_NORMAL

    tag = data.get('tag') or Task.TAG_BACKEND
    if tag not in {c[0] for c in Task.TAG_CHOICES}:
        tag = Task.TAG_BACKEND

    assignee = None
    assignee_id = data.get('assignee_id')
    if assignee_id:
        assignee = User.objects.filter(pk=assignee_id).first()
        if assignee and not project.user_has_access(assignee):
            assignee = None

    max_pos = project.tasks.filter(status=status).aggregate(Max('position'))['position__max']
    next_pos = 0 if max_pos is None else max_pos + 1

    with transaction.atomic():
        task = Task.objects.create(
            project=project,
            title=title,
            description=(data.get('description') or '').strip(),
            status=status,
            priority=priority,
            tag=tag,
            assignee=assignee,
            reporter=request.user,
            position=next_pos,
            due_date=_parse_due_date(data.get('due_date')),
        )

        subtasks = data.get('subtasks') or []
        for idx, st_title in enumerate(subtasks):
            clean_st = str(st_title).strip()
            if clean_st:
                Subtask.objects.create(task=task, title=clean_st, position=idx)

        log_task_activity(task, request.user, f'Created task in {task.get_status_display()}')
        if assignee:
            assignee_profile = get_or_create_profile(assignee)
            log_task_activity(task, request.user, f'Assigned to {assignee_profile.display_name}')
            actor_profile = get_or_create_profile(request.user)
            create_and_push_notification(
                recipient=assignee,
                actor=request.user,
                project=project,
                task=task,
                message=f"{actor_profile.display_name.split()[0]} assigned you '{task.title}'",
            )

    task_payload = serialize_task(task, include_details=True)
    actor_profile = get_or_create_profile(request.user)
    broadcast_board_event(
        project.id,
        'task_created',
        request.user,
        {
            'task': task_payload,
            'project_stats': _project_stats(project),
        },
        toast=f"Live update: '{task.title}' added by {actor_profile.display_name.split()[0]}",
    )

    return JsonResponse({'task': task_payload, 'project_stats': _project_stats(project)}, status=201)


@login_required
@require_http_methods(['GET', 'PATCH', 'DELETE'])
def api_task_detail(request, task_id: int):
    task = get_object_or_404(Task.objects.select_related('project', 'assignee__profile', 'reporter__profile'), pk=task_id)
    project = task.project
    denied = _require_project_access(request, project, api=True)
    if denied:
        return denied

    if request.method == 'GET':
        return JsonResponse({'task': serialize_task(task, include_details=True)})

    if request.method == 'DELETE':
        deleted_id = task.id
        deleted_title = task.title
        task.delete()
        _rebalance_column(project, task.status)
        actor_profile = get_or_create_profile(request.user)
        broadcast_board_event(
            project.id,
            'task_deleted',
            request.user,
            {
                'task_id': deleted_id,
                'project_stats': _project_stats(project),
            },
            toast=f"Live update: '{deleted_title}' deleted by {actor_profile.display_name.split()[0]}",
        )
        return JsonResponse({'deleted': True, 'task_id': deleted_id, 'project_stats': _project_stats(project)})

    # PATCH update / move
    data = _json_body(request)
    actor_profile = get_or_create_profile(request.user)
    actor_first = actor_profile.display_name.split()[0]

    old_status = task.status
    old_status_label = task.get_status_display()
    old_assignee_id = task.assignee_id
    old_priority = task.priority
    old_title = task.title
    old_due = task.due_date
    old_tag = task.tag

    new_activities = []
    moved = False

    if 'title' in data:
        new_title = str(data['title']).strip()
        if not new_title:
            return JsonResponse({'error': 'Task title cannot be empty.'}, status=400)
        if new_title != task.title:
            task.title = new_title

    if 'description' in data:
        task.description = str(data['description'] or '').strip()

    if 'priority' in data and data['priority'] in {c[0] for c in Task.PRIORITY_CHOICES}:
        task.priority = data['priority']

    if 'tag' in data and data['tag'] in {c[0] for c in Task.TAG_CHOICES}:
        task.tag = data['tag']

    if 'due_date' in data:
        task.due_date = _parse_due_date(data['due_date'])

    if 'assignee_id' in data:
        raw_assignee = data['assignee_id']
        if not raw_assignee:
            task.assignee = None
        else:
            candidate = User.objects.filter(pk=raw_assignee).first()
            if candidate and project.user_has_access(candidate):
                task.assignee = candidate

    target_status = data.get('status', task.status)
    if target_status not in {c[0] for c in Task.STATUS_CHOICES}:
        target_status = task.status

    if target_status != old_status or 'position' in data:
        moved = target_status != old_status
        task.status = target_status

    target_pos = data.get('position')
    if target_pos is not None:
        try:
            task.position = int(target_pos)
        except (TypeError, ValueError):
            pass

    with transaction.atomic():
        task.save()
        if moved:
            _rebalance_column(project, old_status)
            _rebalance_column(project, task.status, moved_task_id=task.id, target_pos=target_pos if target_pos is not None else 9999)
        elif 'position' in data:
            _rebalance_column(project, task.status, moved_task_id=task.id, target_pos=target_pos)

        # Log clear audit activities
        if moved:
            new_activities.append(
                log_task_activity(task, request.user, f'Moved from {old_status_label} to {task.get_status_display()}')
            )
            # Notify assignee & reporter about movement
            notify_targets = {u for u in [task.assignee, task.reporter] if u and u.id != request.user.id}
            for recipient in notify_targets:
                create_and_push_notification(
                    recipient=recipient,
                    actor=request.user,
                    project=project,
                    task=task,
                    message=f"{actor_first} moved '{task.title}' to {task.get_status_display()}",
                )

        if task.assignee_id != old_assignee_id:
            if task.assignee:
                ap = get_or_create_profile(task.assignee)
                new_activities.append(log_task_activity(task, request.user, f'Assigned to {ap.display_name}'))
                create_and_push_notification(
                    recipient=task.assignee,
                    actor=request.user,
                    project=project,
                    task=task,
                    message=f"{actor_first} assigned you '{task.title}'",
                )
            else:
                new_activities.append(log_task_activity(task, request.user, 'Unassigned task'))

        if task.priority != old_priority:
            new_activities.append(
                log_task_activity(task, request.user, f'Changed priority to {task.get_priority_display()}')
            )

        if task.tag != old_tag:
            new_activities.append(log_task_activity(task, request.user, f'Changed tag to {task.tag}'))

        if task.due_date != old_due:
            due_txt = task.due_date.strftime('%b %d, %Y') if task.due_date else 'None'
            new_activities.append(log_task_activity(task, request.user, f'Set due date to {due_txt}'))

        if task.title != old_title:
            new_activities.append(log_task_activity(task, request.user, f'Renamed task to "{task.title}"'))

    task.refresh_from_db()
    task_payload = serialize_task(task, include_details=True)

    event_name = 'task_moved' if moved else 'task_updated'
    toast_msg = (
        f"Live update: Card moved to {task.get_status_display()} by {actor_first}"
        if moved
        else f"Live update: '{task.title}' updated by {actor_first}"
    )

    broadcast_board_event(
        project.id,
        event_name,
        request.user,
        {
            'task': task_payload,
            'from_status': old_status,
            'to_status': task.status,
            'activities': new_activities,
            'project_stats': _project_stats(project),
        },
        toast=toast_msg,
    )

    return JsonResponse({
        'task': task_payload,
        'project_stats': _project_stats(project),
    })


@login_required
@require_POST
def api_subtask_create(request, task_id: int):
    task = get_object_or_404(Task.objects.select_related('project'), pk=task_id)
    denied = _require_project_access(request, task.project, api=True)
    if denied:
        return denied

    data = _json_body(request)
    title = (data.get('title') or '').strip()
    if not title:
        return JsonResponse({'error': 'Subtask title is required.'}, status=400)

    max_pos = task.subtasks.aggregate(Max('position'))['position__max']
    subtask = Subtask.objects.create(
        task=task,
        title=title,
        position=0 if max_pos is None else max_pos + 1,
    )
    task_payload = serialize_task(task, include_details=True)
    actor_first = get_or_create_profile(request.user).display_name.split()[0]

    broadcast_board_event(
        task.project_id,
        'subtask_toggled',
        request.user,
        {'task': task_payload, 'subtask': serialize_subtask(subtask)},
        toast=f"Live update: Checklist updated on {task.ticket_key} by {actor_first}",
    )
    return JsonResponse({'subtask': serialize_subtask(subtask), 'task': task_payload}, status=201)


@login_required
@require_http_methods(['PATCH', 'DELETE'])
def api_subtask_detail(request, subtask_id: int):
    subtask = get_object_or_404(Subtask.objects.select_related('task__project'), pk=subtask_id)
    task = subtask.task
    denied = _require_project_access(request, task.project, api=True)
    if denied:
        return denied

    if request.method == 'DELETE':
        subtask.delete()
        task_payload = serialize_task(task, include_details=True)
        broadcast_board_event(
            task.project_id,
            'subtask_toggled',
            request.user,
            {'task': task_payload},
        )
        return JsonResponse({'deleted': True, 'task': task_payload})

    data = _json_body(request)
    if 'is_completed' in data:
        subtask.is_completed = bool(data['is_completed'])
    if 'title' in data and str(data['title']).strip():
        subtask.title = str(data['title']).strip()
    subtask.save()

    task_payload = serialize_task(task, include_details=True)
    actor_first = get_or_create_profile(request.user).display_name.split()[0]
    broadcast_board_event(
        task.project_id,
        'subtask_toggled',
        request.user,
        {'task': task_payload, 'subtask': serialize_subtask(subtask)},
        toast=f"Live update: Subtask updated on {task.ticket_key} by {actor_first}",
    )
    return JsonResponse({'subtask': serialize_subtask(subtask), 'task': task_payload})


@login_required
@require_POST
def api_comment_create(request, task_id: int):
    task = get_object_or_404(Task.objects.select_related('project', 'assignee', 'reporter'), pk=task_id)
    project = task.project
    denied = _require_project_access(request, project, api=True)
    if denied:
        return denied

    data = _json_body(request)
    body = (data.get('body') or '').strip()
    if not body:
        return JsonResponse({'error': 'Comment body cannot be empty.'}, status=400)

    comment = Comment.objects.create(task=task, author=request.user, body=body)
    comment_payload = serialize_comment(comment)
    task_payload = serialize_task(task, include_details=True)

    actor_profile = get_or_create_profile(request.user)
    actor_first = actor_profile.display_name.split()[0]

    notify_targets = {u for u in [task.assignee, task.reporter] if u and u.id != request.user.id}
    for recipient in notify_targets:
        create_and_push_notification(
            recipient=recipient,
            actor=request.user,
            project=project,
            task=task,
            message=f"{actor_first} commented on '{task.title}'",
        )

    broadcast_board_event(
        project.id,
        'comment_added',
        request.user,
        {
            'task_id': task.id,
            'comment': comment_payload,
            'comments_count': task_payload['comments_count'],
        },
        toast=f"Live update: {actor_first} commented on {task.ticket_key}",
    )

    return JsonResponse({'comment': comment_payload, 'task': task_payload}, status=201)


@login_required
@require_GET
def api_notifications_list(request):
    notifs_qs = (
        Notification.objects.filter(recipient=request.user)
        .select_related('actor__profile', 'project', 'task')
        .order_by('-created_at', '-id')[:25]
    )
    unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return JsonResponse({
        'notifications': [serialize_notification(n) for n in notifs_qs],
        'unread_count': unread_count,
    })


@login_required
@require_POST
def api_notification_mark_read(request, notif_id: int):
    notif = get_object_or_404(Notification, pk=notif_id, recipient=request.user)
    if not notif.is_read:
        notif.is_read = True
        notif.save(update_fields=['is_read'])
        push_unread_sync(request.user.id)
    unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return JsonResponse({
        'notification': serialize_notification(notif),
        'unread_count': unread_count,
    })


@login_required
@require_POST
def api_notifications_mark_all_read(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    push_unread_sync(request.user.id)
    return JsonResponse({'unread_count': 0})
