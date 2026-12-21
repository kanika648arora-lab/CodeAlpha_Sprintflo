from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from boards.models import (
    Comment,
    Notification,
    Project,
    Subtask,
    Task,
    TaskActivity,
    UserProfile,
)


DEMO_PASSWORD = 'Password@123'


class Command(BaseCommand):
    help = 'Seed realistic demo users, projects, tasks, subtasks, activity logs, comments, and notifications.'

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()

        users_spec = [
            ('aisha', 'Aisha', 'Sharma', 'aisha.sharma@sprintflo.dev', 'Full-Stack', '#4F46E5'),
            ('vaibhav', 'Vaibhav', 'S.', 'vaibhav@sprintflo.dev', 'Backend', '#0EA5E9'),
            ('priya', 'Priya', 'Sharma', 'priya@sprintflo.dev', 'Backend', '#10B981'),
            ('rohan', 'Rohan', 'Verma', 'rohan@sprintflo.dev', 'Frontend', '#F59E0B'),
            ('ananya', 'Ananya', 'Nair', 'ananya@sprintflo.dev', 'UI/UX', '#EC4899'),
            ('aarav', 'Aarav', 'Mehta', 'aarav@sprintflo.dev', 'AI/ML', '#8B5CF6'),
        ]

        users = {}
        for username, first_name, last_name, email, role, color in users_spec:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'first_name': first_name,
                    'last_name': last_name,
                    'email': email,
                },
            )
            user.first_name = first_name
            user.last_name = last_name
            user.email = email
            if created or not user.has_usable_password():
                user.set_password(DEMO_PASSWORD)
            user.save()

            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = role
            profile.avatar_color = color
            profile.save()
            users[username] = user

        # Ensure superuser access isn't accidentally needed, or give aisha staff access for Django Admin convenience
        if not users['aisha'].is_staff:
            users['aisha'].is_staff = True
            users['aisha'].is_superuser = True
            users['aisha'].save(update_fields=['is_staff', 'is_superuser'])

        projects_spec = [
            {
                'name': 'Smart Campus IoT',
                'category_label': 'HARDWARE • IOT',
                'description': 'ESP32 sensor mesh and cloud dashboard',
                'sprint_label': 'Sprint 4 • Core Features',
                'sprint_duration': Project.DURATION_2W,
                'visibility': Project.VISIBILITY_PRIVATE,
                'accent_color': '#4F46E5',
                'sprint_end_date': date(2026, 12, 24),
                'owner': users['aisha'],
                'members': ['aisha', 'vaibhav', 'priya', 'rohan', 'ananya', 'aarav'],
                'updated_offset': timedelta(hours=2),
            },
            {
                'name': 'AI Study Buddy',
                'category_label': 'AI • WEB APP',
                'description': 'Flashcard generator and syllabus web app',
                'sprint_label': 'Sprint 2 • RAG Pipeline',
                'sprint_duration': Project.DURATION_2W,
                'visibility': Project.VISIBILITY_PRIVATE,
                'accent_color': '#F59E0B',
                'sprint_end_date': date(2026, 12, 28),
                'owner': users['aarav'],
                'members': ['aisha', 'aarav', 'priya', 'ananya', 'vaibhav'],
                'updated_offset': timedelta(days=1),
            },
            {
                'name': 'Hackathon Portal',
                'category_label': 'FULL-STACK • EVENT',
                'description': 'Team registration and judging portal',
                'sprint_label': 'Sprint 3 • Launch Ready',
                'sprint_duration': Project.DURATION_4W,
                'visibility': Project.VISIBILITY_WORKSPACE,
                'accent_color': '#10B981',
                'sprint_end_date': date(2026, 12, 14),
                'owner': users['rohan'],
                'members': ['aisha', 'vaibhav', 'priya', 'rohan', 'ananya'],
                'updated_offset': timedelta(days=3),
            },
            {
                'name': 'Banking API v2',
                'category_label': 'BACKEND • FINTECH',
                'description': 'REST endpoints and transaction ledger',
                'sprint_label': 'Sprint 1 • Core Ledger',
                'sprint_duration': Project.DURATION_2W,
                'visibility': Project.VISIBILITY_PRIVATE,
                'accent_color': '#8B5CF6',
                'sprint_end_date': date(2026, 12, 30),
                'owner': users['vaibhav'],
                'members': ['aisha', 'vaibhav', 'priya', 'rohan'],
                'updated_offset': timedelta(minutes=45),
            },
        ]

        projects = {}
        for spec in projects_spec:
            project, created = Project.objects.get_or_create(
                name=spec['name'],
                defaults={
                    'category_label': spec['category_label'],
                    'description': spec['description'],
                    'sprint_label': spec['sprint_label'],
                    'sprint_duration': spec['sprint_duration'],
                    'visibility': spec['visibility'],
                    'accent_color': spec['accent_color'],
                    'sprint_end_date': spec['sprint_end_date'],
                    'owner': spec['owner'],
                },
            )
            for member_key in spec['members']:
                project.members.add(users[member_key])
            projects[spec['name']] = (project, spec['updated_offset'])

        # ------------------------------------------------------------------
        # 1. Smart Campus IoT: 16 tasks (12 Shipped = 75%, plus active cards)
        # ------------------------------------------------------------------
        smart_iot = projects['Smart Campus IoT'][0]
        iot_tasks_spec = [
            # Backlog (1)
            {
                'ticket_key': 'SF-125',
                'title': 'Setup PostgreSQL Database Schema',
                'description': 'Finalize normalized tables for campus telemetry nodes, alerts, and historical rollups.',
                'status': Task.STATUS_BACKLOG,
                'priority': Task.PRIORITY_NORMAL,
                'tag': Task.TAG_DATABASE,
                'assignee': 'vaibhav',
                'reporter': 'aisha',
                'due_date': date(2026, 12, 22),
                'subtasks': [
                    ('Define sensor node schema', True),
                    ('Add time-series partition indexes', True),
                    ('Write rollback migration script', True),
                    ('Verify foreign key cascades', True),
                ],
                'comments': [
                    ('vaibhav', 'Schema SQL and ERD reviewed with backend team.', timedelta(hours=6)),
                    ('aisha', 'Looks clean — ready to pull into active sprint.', timedelta(hours=4)),
                ],
                'activities': [
                    ('aisha', 'Created task in Backlog', timedelta(days=2)),
                ],
            },
            # In Progress (2)
            {
                'ticket_key': 'SF-128',
                'title': 'Build WebSocket Notification Service',
                'description': 'Broadcast live task moves, assignee changes, and comments to all connected teammates on the board.',
                'status': Task.STATUS_IN_PROGRESS,
                'priority': Task.PRIORITY_URGENT,
                'tag': Task.TAG_BACKEND,
                'assignee': 'priya',
                'reporter': 'aisha',
                'due_date': date(2026, 12, 18),
                'subtasks': [
                    ('Implement BoardConsumer auth guard', True),
                    ('Broadcast live move and comment events', True),
                    ('Add per-user NotificationConsumer channel', False),
                    ('Verify reconnect backoff on socket drop', False),
                ],
                'comments': [
                    ('aarav', 'Connection pooling looks stable now.', timedelta(minutes=45)),
                    ('priya', 'Pushing final tests to review shortly.', timedelta(minutes=15)),
                ],
                'activities': [
                    ('aisha', 'Moved from Backlog to In Progress', timedelta(hours=2)),
                    ('aisha', 'Assigned to Priya Sharma', timedelta(hours=1)),
                ],
            },
            {
                'ticket_key': 'SF-129',
                'title': 'Fix Auth Token Refresh Issue',
                'description': 'Resolve silent session timeout when long-lived WebSocket tabs remain open across token rotation.',
                'status': Task.STATUS_IN_PROGRESS,
                'priority': Task.PRIORITY_HIGH,
                'tag': Task.TAG_SECURITY,
                'assignee': 'vaibhav',
                'reporter': 'priya',
                'due_date': date(2026, 12, 15),  # Overdue relative to Dec 17, 2026
                'subtasks': [
                    ('Reproduce token expiry race condition', True),
                    ('Refresh CSRF header on reconnect', False),
                    ('Add regression unit test', False),
                ],
                'comments': [
                    ('priya', 'Assigned this to you so we unblock mobile telemetry clients.', timedelta(hours=3)),
                    ('vaibhav', 'Identified root cause in middleware cookie sync.', timedelta(hours=1)),
                ],
                'activities': [
                    ('priya', 'Moved from Backlog to In Progress', timedelta(hours=4)),
                    ('priya', 'Assigned to Vaibhav S.', timedelta(hours=3)),
                ],
            },
            # In Review (1)
            {
                'ticket_key': 'SF-130',
                'title': 'Implement Real-time WebSocket Handlers',
                'description': 'Wire frontend Drag-and-Drop events to Channels WebSocket handlers with optimistic UI sync.',
                'status': Task.STATUS_IN_REVIEW,
                'priority': Task.PRIORITY_HIGH,
                'tag': Task.TAG_API,
                'assignee': 'rohan',
                'reporter': 'aisha',
                'due_date': date(2026, 12, 19),
                'subtasks': [
                    ('Connect board_<id> group broadcast', True),
                    ('Sync card drag state across tabs', True),
                    ('Handle remote deletion cleanly', True),
                    ('Render dark bottom-right sync toast', False),
                    ('Run multi-tab integration check', False),
                ],
                'comments': [
                    ('rohan', 'Cross-tab drag sync is passing locally; awaiting final code review.', timedelta(minutes=30)),
                ],
                'activities': [
                    ('rohan', 'Moved from In Progress to In Review', timedelta(minutes=35)),
                ],
            },
            # Shipped (12)
            {
                'ticket_key': 'SF-101',
                'title': 'Set up Django User Authentication',
                'description': 'Implement login, registration with role pills, and session-protected workspace routes.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_HIGH,
                'tag': Task.TAG_BACKEND,
                'assignee': 'aisha',
                'reporter': 'aisha',
                'due_date': date(2026, 12, 12),
                'completed_offset': timedelta(days=5),
                'subtasks': [
                    ('Build UserProfile model with specialty role', True),
                    ('Create login & signup pages', True),
                    ('Add CSRF-safe logout route', True),
                    ('Verify role pill persistence', True),
                    ('Run auth test cases', True),
                ],
                'comments': [
                    ('aisha', 'Auth flow deployed and verified across all roles.', timedelta(days=5)),
                ],
                'activities': [
                    ('aisha', 'Moved from In Review to Shipped', timedelta(days=5)),
                ],
            },
            {
                'ticket_key': 'SF-102',
                'title': 'Create Project Board Layout',
                'description': 'Build four-column responsive Kanban board with clean Linear-inspired card hierarchy.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_NORMAL,
                'tag': Task.TAG_FRONTEND,
                'assignee': 'rohan',
                'reporter': 'ananya',
                'due_date': date(2026, 12, 14),
                'completed_offset': timedelta(days=3),
                'subtasks': [
                    ('Design 4-column grid layout', True),
                    ('Style semantic priority and domain tag pills', True),
                    ('Add column count pills and quick-add trigger', True),
                ],
                'comments': [
                    ('ananya', 'Spacing and border contrast match the Figma tokens.', timedelta(days=3)),
                ],
                'activities': [
                    ('rohan', 'Moved from In Review to Shipped', timedelta(days=3)),
                ],
            },
            {
                'ticket_key': 'SF-103',
                'title': 'Integrate ESP32 Telemetry',
                'description': 'Stream temperature, humidity, and power draw packets from campus ESP32 nodes.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_HIGH,
                'tag': Task.TAG_HARDWARE,
                'assignee': 'aarav',
                'reporter': 'aisha',
                'due_date': date(2026, 12, 11),
                'completed_offset': timedelta(days=6),
                'subtasks': [
                    ('Calibrate DHT22 sensor intervals', True),
                    ('Serialize compact JSON payload', True),
                    ('Validate retry queue on Wi-Fi drop', True),
                ],
            },
            {
                'ticket_key': 'SF-104',
                'title': 'Sensor Dashboard UI',
                'description': 'Interactive telemetry summary strip and live status cards for building nodes.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_NORMAL,
                'tag': Task.TAG_UIUX,
                'assignee': 'ananya',
                'reporter': 'rohan',
                'due_date': date(2026, 12, 13),
                'completed_offset': timedelta(days=4),
                'subtasks': [
                    ('Create responsive metric cards', True),
                    ('Add empty state illustrations', True),
                ],
            },
            {
                'ticket_key': 'SF-105',
                'title': 'Refactor MQTT Gateway',
                'description': 'Reduce broker reconnect latency and handle malformed device frames gracefully.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_NORMAL,
                'tag': Task.TAG_BACKEND,
                'assignee': 'priya',
                'reporter': 'vaibhav',
                'due_date': date(2026, 12, 10),
                'completed_offset': timedelta(days=7),
            },
            {
                'ticket_key': 'SF-106',
                'title': 'Design Login & Register UI',
                'description': 'Minimalist white auth cards with role/specialty selector chips.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_NORMAL,
                'tag': Task.TAG_FRONTEND,
                'assignee': 'ananya',
                'reporter': 'aisha',
                'due_date': date(2026, 12, 9),
                'completed_offset': timedelta(days=8),
            },
            {
                'ticket_key': 'SF-107',
                'title': 'API Rate Limiter',
                'description': 'Protect ingestion endpoints against burst traffic from misconfigured edge sensors.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_HIGH,
                'tag': Task.TAG_API,
                'assignee': 'vaibhav',
                'reporter': 'priya',
                'due_date': date(2026, 12, 11),
                'completed_offset': timedelta(days=6),
                'comments': [
                    ('rohan', 'Tested burst handling at 200 req/s — clean 429 headers.', timedelta(minutes=5)),
                ],
            },
            {
                'ticket_key': 'SF-108',
                'title': 'Draft REST API Documentation',
                'description': 'Document board, task, subtask, and comment JSON contracts for frontend integration.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_NORMAL,
                'tag': Task.TAG_API,
                'assignee': 'priya',
                'reporter': 'rohan',
                'due_date': date(2026, 12, 10),
                'completed_offset': timedelta(days=7),
            },
            {
                'ticket_key': 'SF-109',
                'title': 'Database Migration Script',
                'description': 'Idempotent schema migration and seed helper for staging environments.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_NORMAL,
                'tag': Task.TAG_DATABASE,
                'assignee': 'vaibhav',
                'reporter': 'aisha',
                'due_date': date(2026, 12, 9),
                'completed_offset': timedelta(days=8),
            },
            {
                'ticket_key': 'SF-110',
                'title': 'Add Dark Mode Board Theme Tokens',
                'description': 'Define semantic CSS custom properties for crisp contrast and badge accessibility.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_NORMAL,
                'tag': Task.TAG_UIUX,
                'assignee': 'ananya',
                'reporter': 'ananya',
                'due_date': date(2026, 12, 13),
                'completed_offset': timedelta(days=4),
            },
            {
                'ticket_key': 'SF-111',
                'title': 'Configure Channels ASGI Layer',
                'description': 'Configure Daphne ASGI server and InMemoryChannelLayer for zero-broker WebSockets.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_HIGH,
                'tag': Task.TAG_BACKEND,
                'assignee': 'aisha',
                'reporter': 'vaibhav',
                'due_date': date(2026, 12, 12),
                'completed_offset': timedelta(days=5),
            },
            {
                'ticket_key': 'SF-112',
                'title': 'Implement Role-Based Access Guards',
                'description': 'Reject non-member requests on private project boards and WebSocket handshakes.',
                'status': Task.STATUS_SHIPPED,
                'priority': Task.PRIORITY_URGENT,
                'tag': Task.TAG_SECURITY,
                'assignee': 'aisha',
                'reporter': 'priya',
                'due_date': date(2026, 12, 14),
                'completed_offset': timedelta(days=3),
            },
        ]
        self._seed_project_tasks(smart_iot, iot_tasks_spec, users, now)

        # ------------------------------------------------------------------
        # 2. AI Study Buddy: 12 tasks (6 Shipped = 50%)
        # ------------------------------------------------------------------
        study_buddy = projects['AI Study Buddy'][0]
        study_tasks_spec = [
            ('SF-201', 'Extract PDF Syllabus Headings', Task.STATUS_BACKLOG, Task.PRIORITY_NORMAL, Task.TAG_BACKEND, 'aarav', 'aisha', date(2026, 12, 23)),
            ('SF-202', 'Add Spaced Repetition Scheduler', Task.STATUS_BACKLOG, Task.PRIORITY_HIGH, Task.TAG_API, 'priya', 'aarav', date(2026, 12, 24)),
            ('SF-203', 'Build Flashcard Flip Interaction', Task.STATUS_IN_PROGRESS, Task.PRIORITY_HIGH, Task.TAG_FRONTEND, 'ananya', 'aisha', date(2026, 12, 19)),
            ('SF-204', 'Tune Prompt Template for Quizzes', Task.STATUS_IN_PROGRESS, Task.PRIORITY_URGENT, Task.TAG_BACKEND, 'aarav', 'aarav', date(2026, 12, 18)),
            ('SF-205', 'Review Quiz Grading Endpoint', Task.STATUS_IN_REVIEW, Task.PRIORITY_HIGH, Task.TAG_API, 'vaibhav', 'priya', date(2026, 12, 20)),
            ('SF-206', 'Polish Empty Deck Onboarding State', Task.STATUS_IN_REVIEW, Task.PRIORITY_NORMAL, Task.TAG_UIUX, 'ananya', 'ananya', date(2026, 12, 21)),
            ('SF-207', 'Setup Embedding Vector Store', Task.STATUS_SHIPPED, Task.PRIORITY_HIGH, Task.TAG_DATABASE, 'aarav', 'aarav', date(2026, 12, 11)),
            ('SF-208', 'Implement Deck CRUD Endpoints', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_API, 'priya', 'aisha', date(2026, 12, 12)),
            ('SF-209', 'Design Study Session Timer Bar', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_UIUX, 'ananya', 'ananya', date(2026, 12, 13)),
            ('SF-210', 'Add Markdown Note Import', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_FRONTEND, 'aisha', 'aarav', date(2026, 12, 13)),
            ('SF-211', 'Configure Syllabus Upload Validation', Task.STATUS_SHIPPED, Task.PRIORITY_HIGH, Task.TAG_SECURITY, 'vaibhav', 'priya', date(2026, 12, 14)),
            ('SF-212', 'Ship Export to Anki TSV', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_BACKEND, 'aisha', 'aarav', date(2026, 12, 15)),
        ]
        self._seed_simple_tasks(study_buddy, study_tasks_spec, users, now)

        # ------------------------------------------------------------------
        # 3. Hackathon Portal: 10 tasks (10 Shipped = 100%, Completed badge)
        # ------------------------------------------------------------------
        hackathon = projects['Hackathon Portal'][0]
        hack_tasks_spec = [
            ('SF-301', 'Team Registration Wizard', Task.STATUS_SHIPPED, Task.PRIORITY_HIGH, Task.TAG_FRONTEND, 'rohan', 'aisha', date(2026, 12, 6)),
            ('SF-302', 'Mentor Slot Booking API', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_API, 'priya', 'rohan', date(2026, 12, 7)),
            ('SF-303', 'Judge Rubric Scoring Matrix', Task.STATUS_SHIPPED, Task.PRIORITY_URGENT, Task.TAG_BACKEND, 'vaibhav', 'aisha', date(2026, 12, 8)),
            ('SF-304', 'QR Check-in Pass Generator', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_FRONTEND, 'ananya', 'rohan', date(2026, 12, 9)),
            ('SF-305', 'Live Leaderboard WebSocket Feed', Task.STATUS_SHIPPED, Task.PRIORITY_HIGH, Task.TAG_API, 'aisha', 'vaibhav', date(2026, 12, 10)),
            ('SF-306', 'Track & Sponsor Filter Cards', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_UIUX, 'ananya', 'rohan', date(2026, 12, 11)),
            ('SF-307', 'Submission Repo URL Validator', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_SECURITY, 'vaibhav', 'priya', date(2026, 12, 11)),
            ('SF-308', 'Automated Certificate Mailer', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_BACKEND, 'priya', 'aisha', date(2026, 12, 12)),
            ('SF-309', 'PostgreSQL Backup Snapshot Job', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_DATABASE, 'vaibhav', 'vaibhav', date(2026, 12, 13)),
            ('SF-310', 'Final Judging Export CSV', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_API, 'aisha', 'rohan', date(2026, 12, 14)),
        ]
        self._seed_simple_tasks(hackathon, hack_tasks_spec, users, now)

        # ------------------------------------------------------------------
        # 4. Banking API v2: 14 tasks (4 Shipped = 28%)
        # ------------------------------------------------------------------
        banking = projects['Banking API v2'][0]
        bank_tasks_spec = [
            ('SF-401', 'Implement Idempotency Key Middleware', Task.STATUS_BACKLOG, Task.PRIORITY_URGENT, Task.TAG_API, 'vaibhav', 'vaibhav', date(2026, 12, 22)),
            ('SF-402', 'Add Double-Entry Ledger Constraints', Task.STATUS_BACKLOG, Task.PRIORITY_HIGH, Task.TAG_DATABASE, 'priya', 'vaibhav', date(2026, 12, 23)),
            ('SF-403', 'Create Webhook Retry Worker', Task.STATUS_BACKLOG, Task.PRIORITY_NORMAL, Task.TAG_BACKEND, 'aisha', 'priya', date(2026, 12, 26)),
            ('SF-404', 'Design Developer API Key Console', Task.STATUS_BACKLOG, Task.PRIORITY_NORMAL, Task.TAG_FRONTEND, 'rohan', 'aisha', date(2026, 12, 27)),
            ('SF-405', 'Build Transfer Settlement Endpoint', Task.STATUS_IN_PROGRESS, Task.PRIORITY_URGENT, Task.TAG_BACKEND, 'vaibhav', 'vaibhav', date(2026, 12, 19)),
            ('SF-406', 'Enforce HMAC Signature Verification', Task.STATUS_IN_PROGRESS, Task.PRIORITY_HIGH, Task.TAG_SECURITY, 'priya', 'aisha', date(2026, 12, 20)),
            ('SF-407', 'Fix Decimal Rounding Edge Case', Task.STATUS_IN_PROGRESS, Task.PRIORITY_HIGH, Task.TAG_BUG, 'aisha', 'vaibhav', date(2026, 12, 18)),
            ('SF-408', 'Audit Trail Export Endpoint', Task.STATUS_IN_REVIEW, Task.PRIORITY_NORMAL, Task.TAG_API, 'priya', 'vaibhav', date(2026, 12, 21)),
            ('SF-409', 'Load Test Transaction Locking', Task.STATUS_IN_REVIEW, Task.PRIORITY_HIGH, Task.TAG_DATABASE, 'vaibhav', 'aisha', date(2026, 12, 20)),
            ('SF-410', 'Sandbox Key Rotation Flow', Task.STATUS_IN_REVIEW, Task.PRIORITY_NORMAL, Task.TAG_SECURITY, 'rohan', 'priya', date(2026, 12, 22)),
            ('SF-411', 'Bootstrap Ledger Accounts Table', Task.STATUS_SHIPPED, Task.PRIORITY_HIGH, Task.TAG_DATABASE, 'vaibhav', 'vaibhav', date(2026, 12, 12)),
            ('SF-412', 'Ship Healthcheck & Metrics Route', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_API, 'aisha', 'vaibhav', date(2026, 12, 13)),
            ('SF-413', 'Configure Structured JSON Logging', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_BACKEND, 'priya', 'vaibhav', date(2026, 12, 14)),
            ('SF-414', 'Add OpenAPI Schema Generator', Task.STATUS_SHIPPED, Task.PRIORITY_NORMAL, Task.TAG_API, 'rohan', 'aisha', date(2026, 12, 15)),
        ]
        self._seed_simple_tasks(banking, bank_tasks_spec, users, now)

        # Restore crisp dashboard relative timestamps on projects
        for project, offset in projects.values():
            Project.objects.filter(pk=project.pk).update(updated_at=now - offset)

        # ------------------------------------------------------------------
        # Seed Notifications (only if user has zero notifications so re-running is idempotent)
        # ------------------------------------------------------------------
        sf128 = Task.objects.get(ticket_key='SF-128')
        sf129 = Task.objects.get(ticket_key='SF-129')
        sf130 = Task.objects.get(ticket_key='SF-130')
        sf107 = Task.objects.get(ticket_key='SF-107')
        sf405 = Task.objects.get(ticket_key='SF-405')

        if Notification.objects.filter(recipient=users['aisha']).count() == 0:
            aisha_notifs = [
                (users['priya'], smart_iot, sf129, "Priya assigned you 'Fix Auth Token Refresh Issue'", False, timedelta(minutes=2)),
                (users['rohan'], smart_iot, sf130, "Rohan commented on 'Implement Real-time WebSocket Handlers'", False, timedelta(minutes=8)),
                (users['ananya'], smart_iot, sf107, "Ananya moved 'API Rate Limiter' to Shipped", False, timedelta(minutes=18)),
                (users['aarav'], smart_iot, sf128, "Aarav commented on 'Build WebSocket Notification Service'", True, timedelta(minutes=45)),
                (users['vaibhav'], banking, sf405, "Vaibhav invited you to 'Banking API v2'", True, timedelta(hours=2)),
            ]
            for actor, proj, tsk, msg, is_read, age in aisha_notifs:
                n = Notification.objects.create(
                    recipient=users['aisha'],
                    actor=actor,
                    project=proj,
                    task=tsk,
                    message=msg,
                    is_read=is_read,
                )
                Notification.objects.filter(pk=n.pk).update(created_at=now - age)

        if Notification.objects.filter(recipient=users['vaibhav']).count() == 0:
            vaibhav_notifs = [
                (users['priya'], smart_iot, sf129, "Priya assigned you 'Fix Auth Token Refresh Issue'", False, timedelta(minutes=2)),
                (users['rohan'], smart_iot, sf107, "Rohan commented on 'API Rate Limiter'", False, timedelta(minutes=5)),
                (users['ananya'], smart_iot, sf130, "Ananya moved 'Implement Real-time WebSocket Handlers' to In Review", False, timedelta(minutes=15)),
                (users['aisha'], study_buddy, None, "Aisha invited you to 'AI Study Buddy'", True, timedelta(hours=2)),
            ]
            for actor, proj, tsk, msg, is_read, age in vaibhav_notifs:
                n = Notification.objects.create(
                    recipient=users['vaibhav'],
                    actor=actor,
                    project=proj,
                    task=tsk,
                    message=msg,
                    is_read=is_read,
                )
                Notification.objects.filter(pk=n.pk).update(created_at=now - age)

        if Notification.objects.filter(recipient=users['priya']).count() == 0:
            priya_notifs = [
                (users['aisha'], smart_iot, sf128, "Aisha assigned you 'Build WebSocket Notification Service'", False, timedelta(hours=1)),
                (users['aarav'], smart_iot, sf128, "Aarav commented on 'Build WebSocket Notification Service'", False, timedelta(minutes=45)),
            ]
            for actor, proj, tsk, msg, is_read, age in priya_notifs:
                n = Notification.objects.create(
                    recipient=users['priya'],
                    actor=actor,
                    project=proj,
                    task=tsk,
                    message=msg,
                    is_read=is_read,
                )
                Notification.objects.filter(pk=n.pk).update(created_at=now - age)

        self.stdout.write(self.style.SUCCESS('SprintFlo database seeded successfully!'))
        self.stdout.write('')
        self.stdout.write('Demo accounts (shared password: Password@123):')
        for username, first_name, last_name, _, role, _ in users_spec:
            self.stdout.write(f'  - {username:<10} | {first_name} {last_name:<8} | {role}')

    def _seed_project_tasks(self, project, tasks_spec, users, now):
        column_positions = {}
        for item in tasks_spec:
            status = item['status']
            pos = column_positions.get(status, 0)
            column_positions[status] = pos + 1

            task, created = Task.objects.get_or_create(
                project=project,
                ticket_key=item['ticket_key'],
                defaults={
                    'title': item['title'],
                    'description': item['description'],
                    'status': status,
                    'priority': item['priority'],
                    'tag': item['tag'],
                    'assignee': users[item['assignee']],
                    'reporter': users[item['reporter']],
                    'position': pos,
                    'due_date': item.get('due_date'),
                },
            )
            if not created:
                continue

            if status == Task.STATUS_SHIPPED and item.get('completed_offset'):
                Task.objects.filter(pk=task.pk).update(completed_at=now - item['completed_offset'])

            for idx, (st_title, st_done) in enumerate(item.get('subtasks', [])):
                Subtask.objects.create(
                    task=task,
                    title=st_title,
                    is_completed=st_done,
                    position=idx,
                )

            for actor_key, action_text, age in item.get('activities', []):
                act = TaskActivity.objects.create(
                    task=task,
                    actor=users[actor_key],
                    action_text=action_text,
                )
                TaskActivity.objects.filter(pk=act.pk).update(created_at=now - age)

            for author_key, body, age in item.get('comments', []):
                cm = Comment.objects.create(
                    task=task,
                    author=users[author_key],
                    body=body,
                )
                Comment.objects.filter(pk=cm.pk).update(created_at=now - age)

    def _seed_simple_tasks(self, project, specs, users, now):
        column_positions = {}
        for idx, (key, title, status, priority, tag, assignee_key, reporter_key, due_dt) in enumerate(specs):
            pos = column_positions.get(status, 0)
            column_positions[status] = pos + 1

            task, created = Task.objects.get_or_create(
                project=project,
                ticket_key=key,
                defaults={
                    'title': title,
                    'description': f'{title} — deliverable for {project.name} ({project.sprint_label}).',
                    'status': status,
                    'priority': priority,
                    'tag': tag,
                    'assignee': users[assignee_key],
                    'reporter': users[reporter_key],
                    'position': pos,
                    'due_date': due_dt,
                },
            )
            if not created:
                continue

            if status == Task.STATUS_SHIPPED:
                Task.objects.filter(pk=task.pk).update(completed_at=now - timedelta(days=2 + (idx % 4)))

            # Add clean subtasks on select cards for realistic checklist badges
            if idx % 2 == 0:
                done_flag = status == Task.STATUS_SHIPPED
                Subtask.objects.create(task=task, title='Draft implementation spec', is_completed=True, position=0)
                Subtask.objects.create(task=task, title='Implement core functionality', is_completed=done_flag or status == Task.STATUS_IN_REVIEW, position=1)
                Subtask.objects.create(task=task, title='Verify edge cases & tests', is_completed=done_flag, position=2)

            act = TaskActivity.objects.create(
                task=task,
                actor=users[reporter_key],
                action_text=f'Created task in {task.get_status_display()}',
            )
            TaskActivity.objects.filter(pk=act.pk).update(created_at=now - timedelta(days=3))
