import re
from django.contrib.auth.models import User
from django.db import models, transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone


AVATAR_PALETTE = [
    '#4F46E5',
    '#0EA5E9',
    '#10B981',
    '#F59E0B',
    '#EC4899',
    '#8B5CF6',
]


def default_avatar_color(seed_str: str) -> str:
    """Return a deterministic avatar color hex from the SprintFlo palette."""
    if not seed_str:
        return AVATAR_PALETTE[0]
    total = sum(ord(ch) for ch in seed_str)
    return AVATAR_PALETTE[total % len(AVATAR_PALETTE)]


class UserProfile(models.Model):
    ROLE_FRONTEND = 'Frontend'
    ROLE_BACKEND = 'Backend'
    ROLE_AIML = 'AI/ML'
    ROLE_UIUX = 'UI/UX'
    ROLE_FULLSTACK = 'Full-Stack'

    ROLE_CHOICES = [
        (ROLE_FRONTEND, 'Frontend'),
        (ROLE_BACKEND, 'Backend'),
        (ROLE_AIML, 'AI/ML'),
        (ROLE_UIUX, 'UI/UX'),
        (ROLE_FULLSTACK, 'Full-Stack'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=32, choices=ROLE_CHOICES, default=ROLE_FULLSTACK)
    avatar_color = models.CharField(max_length=16, default='#4F46E5')
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)

    class Meta:
        ordering = ['user__first_name', 'user__username']

    def __str__(self):
        return f'{self.display_name} ({self.role})'

    @property
    def display_name(self) -> str:
        full_name = self.user.get_full_name().strip()
        return full_name if full_name else self.user.username

    @property
    def role_subtitle(self) -> str:
        if self.role == self.ROLE_UIUX:
            return 'UI/UX Designer'
        if self.role == self.ROLE_AIML:
            return 'AI/ML Engineer'
        return f'{self.role} Dev'

    @property
    def initials(self) -> str:
        name = self.display_name
        parts = [p for p in re.split(r'\s+', name) if p]
        if len(parts) >= 2:
            return f'{parts[0][0]}{parts[-1][0]}'.upper()
        cleaned = re.sub(r'[^A-Za-z0-9]', '', name)
        return (cleaned[:2] or 'SF').upper()


@receiver(post_save, sender=User)
def ensure_user_profile(sender, instance, created, **kwargs):
    """Ensure every Django User has a linked UserProfile."""
    if created:
        UserProfile.objects.get_or_create(
            user=instance,
            defaults={'avatar_color': default_avatar_color(instance.username)},
        )


class Project(models.Model):
    DURATION_1W = '1 Week'
    DURATION_2W = '2 Weeks (Sprint 1)'
    DURATION_4W = '4 Weeks'
    DURATION_CHOICES = [
        (DURATION_1W, '1 Week'),
        (DURATION_2W, '2 Weeks (Sprint 1)'),
        (DURATION_4W, '4 Weeks'),
    ]

    VISIBILITY_PRIVATE = 'Private (Team only)'
    VISIBILITY_WORKSPACE = 'Workspace'
    VISIBILITY_CHOICES = [
        (VISIBILITY_PRIVATE, 'Private (Team only)'),
        (VISIBILITY_WORKSPACE, 'Workspace'),
    ]

    name = models.CharField(max_length=120)
    category_label = models.CharField(max_length=60, default='TEAM • SPRINT')
    description = models.TextField(blank=True)
    sprint_label = models.CharField(max_length=80, default='Sprint 1 • Core Features')
    sprint_duration = models.CharField(max_length=40, choices=DURATION_CHOICES, default=DURATION_2W)
    visibility = models.CharField(max_length=40, choices=VISIBILITY_CHOICES, default=VISIBILITY_PRIVATE)
    accent_color = models.CharField(max_length=16, default='#4F46E5')
    sprint_end_date = models.DateField(null=True, blank=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='owned_projects')
    members = models.ManyToManyField(User, related_name='projects', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at', '-created_at']

    def __str__(self):
        return self.name

    def user_has_access(self, user: User) -> bool:
        if not user or not user.is_authenticated:
            return False
        if self.visibility == self.VISIBILITY_WORKSPACE:
            return True
        if self.owner_id == user.id:
            return True
        return self.members.filter(id=user.id).exists()

    def get_all_members(self):
        """Return distinct project members ordered with owner first."""
        member_qs = self.members.select_related('profile').order_by('first_name', 'username')
        members = list(member_qs)
        if self.owner_id and all(m.id != self.owner_id for m in members):
            members.insert(0, self.owner)
        return members

    @property
    def total_tasks_count(self) -> int:
        return self.tasks.count()

    @property
    def shipped_tasks_count(self) -> int:
        return self.tasks.filter(status=Task.STATUS_SHIPPED).count()

    @property
    def completion_percent(self) -> int:
        total = self.tasks.count()
        if total == 0:
            return 0
        shipped = self.tasks.filter(status=Task.STATUS_SHIPPED).count()
        return int((shipped * 100) / total)


class Task(models.Model):
    STATUS_BACKLOG = 'backlog'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_IN_REVIEW = 'in_review'
    STATUS_SHIPPED = 'shipped'

    STATUS_CHOICES = [
        (STATUS_BACKLOG, 'Backlog'),
        (STATUS_IN_PROGRESS, 'In Progress'),
        (STATUS_IN_REVIEW, 'In Review'),
        (STATUS_SHIPPED, 'Shipped'),
    ]

    PRIORITY_URGENT = 'urgent'
    PRIORITY_HIGH = 'high'
    PRIORITY_NORMAL = 'normal'

    PRIORITY_CHOICES = [
        (PRIORITY_URGENT, 'P0 Urgent'),
        (PRIORITY_HIGH, 'High'),
        (PRIORITY_NORMAL, 'Normal'),
    ]

    TAG_FRONTEND = 'Frontend'
    TAG_BACKEND = 'Backend'
    TAG_API = 'API'
    TAG_DATABASE = 'Database'
    TAG_HARDWARE = 'Hardware'
    TAG_SECURITY = 'Security'
    TAG_UIUX = 'UI/UX'
    TAG_BUG = 'Bug'

    TAG_CHOICES = [
        (TAG_FRONTEND, 'Frontend'),
        (TAG_BACKEND, 'Backend'),
        (TAG_API, 'API'),
        (TAG_DATABASE, 'Database'),
        (TAG_HARDWARE, 'Hardware'),
        (TAG_SECURITY, 'Security'),
        (TAG_UIUX, 'UI/UX'),
        (TAG_BUG, 'Bug'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tasks')
    ticket_key = models.CharField(max_length=20, blank=True, db_index=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_BACKLOG, db_index=True)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default=PRIORITY_NORMAL, db_index=True)
    tag = models.CharField(max_length=32, choices=TAG_CHOICES, default=TAG_BACKEND)
    assignee = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks',
    )
    reporter = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reported_tasks',
    )
    position = models.IntegerField(default=0)
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['position', 'id']

    def __str__(self):
        return f'{self.ticket_key or "SF"}: {self.title}'

    @classmethod
    def generate_next_ticket_key(cls) -> str:
        """Generate a unique SF-<number> key safely."""
        existing_keys = cls.objects.filter(ticket_key__startswith='SF-').values_list('ticket_key', flat=True)
        max_num = 100
        for key in existing_keys:
            match = re.match(r'^SF-(\d+)$', key or '')
            if match:
                max_num = max(max_num, int(match.group(1)))
        return f'SF-{max_num + 1}'

    def save(self, *args, **kwargs):
        if not self.ticket_key:
            with transaction.atomic():
                self.ticket_key = self.generate_next_ticket_key()
        if self.status == self.STATUS_SHIPPED and self.completed_at is None:
            self.completed_at = timezone.now()
        elif self.status != self.STATUS_SHIPPED and self.completed_at is not None:
            self.completed_at = None
        super().save(*args, **kwargs)
        # Touch project's updated_at timestamp cleanly
        Project.objects.filter(pk=self.project_id).update(updated_at=timezone.now())

    @property
    def is_overdue(self) -> bool:
        if not self.due_date or self.status == self.STATUS_SHIPPED:
            return False
        return self.due_date < timezone.localdate()

    @property
    def priority_weight(self) -> int:
        return {
            self.PRIORITY_URGENT: 0,
            self.PRIORITY_HIGH: 1,
            self.PRIORITY_NORMAL: 2,
        }.get(self.priority, 3)


class Subtask(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='subtasks')
    title = models.CharField(max_length=200)
    is_completed = models.BooleanField(default=False)
    position = models.IntegerField(default=0)

    class Meta:
        ordering = ['position', 'id']

    def __str__(self):
        return f'{self.title} ({"done" if self.is_completed else "open"})'


class TaskActivity(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='activities')
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='task_activities')
    action_text = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        verbose_name_plural = 'Task activities'

    def __str__(self):
        return f'{self.task.ticket_key}: {self.action_text}'


class Comment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='task_comments')
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f'Comment by {self.author.username} on {self.task.ticket_key}'


class Notification(models.Model):
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_notifications',
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='notifications',
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='notifications',
    )
    message = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'To {self.recipient.username}: {self.message}'
