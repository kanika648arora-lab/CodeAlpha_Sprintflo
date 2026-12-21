from django.urls import path

from . import views

urlpatterns = [
    # Pages
    path('', views.home_view, name='home'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('project/<int:project_id>/board/', views.project_board_view, name='project_board'),
    path('assigned-to-me/', views.assigned_to_me_view, name='assigned_to_me'),
    path('notifications/', views.notifications_view, name='notifications'),

    # REST / JSON APIs
    path('api/users/search/', views.api_user_search, name='api_user_search'),
    path('api/projects/', views.api_project_create, name='api_project_create'),
    path('api/projects/<int:project_id>/', views.api_project_detail, name='api_project_detail'),
    path('api/projects/<int:project_id>/members/', views.api_project_add_members, name='api_project_add_members'),
    path('api/projects/<int:project_id>/board-data/', views.api_board_data, name='api_board_data'),
    path('api/projects/<int:project_id>/tasks/', views.api_task_create, name='api_task_create'),
    path('api/tasks/<int:task_id>/', views.api_task_detail, name='api_task_detail'),
    path('api/tasks/<int:task_id>/subtasks/', views.api_subtask_create, name='api_subtask_create'),
    path('api/subtasks/<int:subtask_id>/', views.api_subtask_detail, name='api_subtask_detail'),
    path('api/tasks/<int:task_id>/comments/', views.api_comment_create, name='api_comment_create'),
    path('api/notifications/', views.api_notifications_list, name='api_notifications_list'),
    path('api/notifications/mark-all-read/', views.api_notifications_mark_all_read, name='api_notifications_mark_all_read'),
    path('api/notifications/<int:notif_id>/read/', views.api_notification_mark_read, name='api_notification_mark_read'),
]
