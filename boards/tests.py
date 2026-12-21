import json
from datetime import date, timedelta

from asgiref.sync import sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from boards.models import Notification, Project, Subtask, Task, TaskActivity, UserProfile
from sprintflo.asgi import application


class SprintFloFunctionalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_sprintflo')

    def test_seed_idempotency_and_counts(self):
        call_command('seed_sprintflo')
        self.assertEqual(User.objects.filter(username__in=['aisha', 'vaibhav', 'priya', 'rohan', 'ananya', 'aarav']).count(), 6)
        self.assertEqual(Project.objects.count(), 4)
        smart_iot = Project.objects.get(name='Smart Campus IoT')
        self.assertEqual(smart_iot.tasks.count(), 16)
        self.assertEqual(smart_iot.shipped_tasks_count, 12)
        self.assertEqual(smart_iot.completion_percent, 75)
        self.assertEqual(Notification.objects.filter(recipient__username='aisha', is_read=False).count(), 3)

    def test_auth_login_required_and_register_role_pill(self):
        client = Client()
        resp = client.get('/dashboard/')
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/login/', resp['Location'])

        reg_resp = client.post('/register/', {
            'full_name': 'Devika Rao',
            'username': '@devika_r',
            'email': 'devika@campus.edu',
            'password': 'Password@123',
            'role': 'AI/ML',
        })
        self.assertEqual(reg_resp.status_code, 302)
        self.assertEqual(reg_resp['Location'], '/dashboard/')

        user = User.objects.get(username='devika_r')
        self.assertEqual(user.profile.role, 'AI/ML')

        # New user cannot access private project Banking API v2
        banking = Project.objects.get(name='Banking API v2')
        board_resp = client.get(f'/project/{banking.id}/board/')
        self.assertEqual(board_resp.status_code, 403)
        api_resp = client.get(f'/api/projects/{banking.id}/board-data/')
        self.assertEqual(api_resp.status_code, 403)

    def test_project_creation_task_lifecycle_and_notifications(self):
        client = Client()
        self.assertTrue(client.login(username='aisha', password='Password@123'))

        priya = User.objects.get(username='priya')
        create_proj = client.post(
            '/api/projects/',
            data=json.dumps({
                'name': 'Campus Transit Tracker',
                'description': 'Live shuttle ETA board',
                'sprint_duration': '2 Weeks (Sprint 1)',
                'visibility': 'Private (Team only)',
                'member_ids': [priya.id],
            }),
            content_type='application/json',
        )
        self.assertEqual(create_proj.status_code, 201)
        proj_id = create_proj.json()['project']['id']
        self.assertTrue(Notification.objects.filter(recipient=priya, project_id=proj_id).exists())

        # Create task
        create_task = client.post(
            f'/api/projects/{proj_id}/tasks/',
            data=json.dumps({
                'title': 'Add GTFS Feed Parser',
                'status': 'backlog',
                'priority': 'urgent',
                'tag': 'Backend',
                'assignee_id': priya.id,
                'due_date': (date.today() + timedelta(days=3)).isoformat(),
            }),
            content_type='application/json',
        )
        self.assertEqual(create_task.status_code, 201)
        task_id = create_task.json()['task']['id']

        # Move task across columns via PATCH
        move_resp = client.patch(
            f'/api/tasks/{task_id}/',
            data=json.dumps({'status': 'in_progress', 'position': 0}),
            content_type='application/json',
        )
        self.assertEqual(move_resp.status_code, 200)
        self.assertEqual(move_resp.json()['task']['status'], 'in_progress')
        self.assertTrue(TaskActivity.objects.filter(task_id=task_id, action_text__icontains='Moved from Backlog to In Progress').exists())

        # Add and toggle subtask
        sub_create = client.post(
            f'/api/tasks/{task_id}/subtasks/',
            data=json.dumps({'title': 'Validate route stops'}),
            content_type='application/json',
        )
        self.assertEqual(sub_create.status_code, 201)
        sub_id = sub_create.json()['subtask']['id']

        sub_toggle = client.patch(
            f'/api/subtasks/{sub_id}/',
            data=json.dumps({'is_completed': True}),
            content_type='application/json',
        )
        self.assertEqual(sub_toggle.status_code, 200)
        self.assertEqual(sub_toggle.json()['task']['subtasks_done'], 1)

        # Post comment and verify notification sent to assignee priya
        cm_resp = client.post(
            f'/api/tasks/{task_id}/comments/',
            data=json.dumps({'body': 'Ready for **integration** check'}),
            content_type='application/json',
        )
        self.assertEqual(cm_resp.status_code, 201)
        self.assertTrue(Notification.objects.filter(recipient=priya, task_id=task_id, message__icontains='commented').exists())


class WebSocketRealtimeTests(TransactionTestCase):
    def setUp(self):
        call_command('seed_sprintflo')

    async def test_board_and_notification_websockets(self):
        aisha = await sync_to_async(User.objects.get)(username='aisha')
        ananya = await sync_to_async(User.objects.get)(username='ananya')
        smart_iot = await sync_to_async(Project.objects.get)(name='Smart Campus IoT')
        banking = await sync_to_async(Project.objects.get)(name='Banking API v2')

        # 1. Non-member (ananya) cannot connect to private Banking API v2 board socket
        unauth_comm = WebsocketCommunicator(application, f'/ws/board/{banking.id}/')
        unauth_comm.scope['user'] = ananya
        connected, code = await unauth_comm.connect()
        self.assertFalse(connected)

        # 2. Authenticated member (aisha) connects to Smart Campus IoT board socket
        board_comm = WebsocketCommunicator(application, f'/ws/board/{smart_iot.id}/')
        board_comm.scope['user'] = aisha
        connected, _ = await board_comm.connect()
        self.assertTrue(connected)

        # 3. Authenticated user connects to notification socket and receives initial sync
        notif_comm = WebsocketCommunicator(application, '/ws/notifications/')
        notif_comm.scope['user'] = aisha
        n_connected, _ = await notif_comm.connect()
        self.assertTrue(n_connected)
        sync_msg = await notif_comm.receive_json_from()
        self.assertEqual(sync_msg['event'], 'notifications_sync')
        self.assertEqual(sync_msg['unread_count'], 3)

        # 4. Simulate Priya moving SF-128 via REST client and verify Aisha receives live WS broadcast!
        priya_client = Client()
        await sync_to_async(priya_client.login)(username='priya', password='Password@123')
        sf128 = await sync_to_async(Task.objects.get)(ticket_key='SF-128')

        resp = await sync_to_async(priya_client.patch)(
            f'/api/tasks/{sf128.id}/',
            data=json.dumps({'status': 'in_review', 'position': 0}),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)

        ws_event = await board_comm.receive_json_from(timeout=5)
        self.assertEqual(ws_event['event'], 'task_moved')
        self.assertEqual(ws_event['payload']['task']['ticket_key'], 'SF-128')
        self.assertEqual(ws_event['payload']['task']['status'], 'in_review')
        self.assertIn('In Review', ws_event['toast'])

        await board_comm.disconnect()
        await notif_comm.disconnect()
