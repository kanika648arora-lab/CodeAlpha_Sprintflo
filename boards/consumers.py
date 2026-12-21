from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import Notification, Project


class BoardConsumer(AsyncJsonWebsocketConsumer):
    """Real-time board updates scoped to authenticated project members."""

    async def connect(self):
        self.user = self.scope.get('user')
        self.project_id = self.scope['url_route']['kwargs']['project_id']
        self.group_name = f'board_{self.project_id}'

        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        has_access = await self._check_project_access(self.user.id, self.project_id)
        if not has_access:
            await self.close(code=4003)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        # Clients receive broadcasts from REST mutations; respond to heartbeat pings if sent.
        if content.get('type') == 'ping':
            await self.send_json({'event': 'pong'})

    async def board_event(self, event):
        """Relay broadcast events to the connected browser tab."""
        await self.send_json({
            'event': event.get('event'),
            'actor_id': event.get('actor_id'),
            'actor_name': event.get('actor_name'),
            'toast': event.get('toast'),
            'payload': event.get('payload', {}),
        })

    @database_sync_to_async
    def _check_project_access(self, user_id: int, project_id: str) -> bool:
        try:
            project = Project.objects.get(pk=project_id)
        except Project.DoesNotExist:
            return False
        from django.contrib.auth.models import User
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return False
        return project.user_has_access(user)


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    """Per-user WebSocket channel for real-time notifications and badge counts."""

    async def connect(self):
        self.user = self.scope.get('user')
        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        self.group_name = f'user_{self.user.id}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        unread_count = await self._get_unread_count(self.user.id)
        await self.send_json({
            'event': 'notifications_sync',
            'unread_count': unread_count,
        })

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get('type') == 'ping':
            await self.send_json({'event': 'pong'})

    async def notification_event(self, event):
        """Push notification payload and updated unread badge count to user."""
        await self.send_json({
            'event': event.get('event'),
            'unread_count': event.get('unread_count'),
            'notification': event.get('notification'),
            'toast': event.get('toast'),
        })

    @database_sync_to_async
    def _get_unread_count(self, user_id: int) -> int:
        return Notification.objects.filter(recipient_id=user_id, is_read=False).count()
