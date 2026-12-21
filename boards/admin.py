from django.contrib import admin

from .models import Comment, Notification, Project, Subtask, Task, TaskActivity, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'display_name', 'role', 'avatar_color')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'user__email')


class SubtaskInline(admin.TabularInline):
    model = Subtask
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'category_label', 'sprint_label', 'visibility', 'owner', 'updated_at')
    list_filter = ('visibility', 'sprint_duration')
    search_fields = ('name', 'category_label', 'description', 'owner__username')
    filter_horizontal = ('members',)


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('ticket_key', 'title', 'project', 'status', 'priority', 'tag', 'assignee', 'due_date')
    list_filter = ('status', 'priority', 'tag', 'project')
    search_fields = ('ticket_key', 'title', 'description', 'assignee__username')
    inlines = [SubtaskInline]


@admin.register(Subtask)
class SubtaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'task', 'is_completed', 'position')
    list_filter = ('is_completed',)
    search_fields = ('title', 'task__ticket_key', 'task__title')


@admin.register(TaskActivity)
class TaskActivityAdmin(admin.ModelAdmin):
    list_display = ('task', 'actor', 'action_text', 'created_at')
    search_fields = ('task__ticket_key', 'action_text', 'actor__username')


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('task', 'author', 'short_body', 'created_at')
    search_fields = ('task__ticket_key', 'author__username', 'body')

    @staticmethod
    def short_body(obj):
        return obj.body[:60]


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'actor', 'project', 'task', 'message', 'is_read', 'created_at')
    list_filter = ('is_read', 'project')
    search_fields = ('recipient__username', 'message')
