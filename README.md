# SprintFlo

**SprintFlo** is a real-time collaborative project management web application—a Trello and Linear inspired Kanban workspace built for engineering and hackathon teams. Teammates can organize shared sprints, drag cards across workflow stages, collaborate through threaded comments and checklists, and watch board updates and notifications sync live over WebSockets without refreshing the page.

Built as **Task 3** of a full-stack web development internship, SprintFlo pairs a crisp minimalist SaaS interface with asynchronous ASGI WebSocket broadcasting via **Django Channels** and **Daphne**.

![Python](https://img.shields.io/badge/Python-Backend-3776AB?style=flat-square&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-Framework-092E20?style=flat-square&logo=django&logoColor=white)
![Channels](https://img.shields.io/badge/Django_Channels-WebSockets-4F46E5?style=flat-square)
![Daphne](https://img.shields.io/badge/Daphne-ASGI_Server-10B981?style=flat-square)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=flat-square&logo=sqlite&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-ES6%2B-F7DF1E?style=flat-square&logo=javascript&logoColor=black)

---

## Overview

During hackathons and tight development sprints, tracking task ownership, review bottlenecks, and status changes can quickly scatter across chats. SprintFlo brings the workflow into one live workspace:

* **Shared Group Workspaces:** Teams manage multiple projects with sprint goals, member avatar stacks, completion progress bars, and live teammate invites.
* **Live Kanban Execution:** Dragging a task card across `Backlog`, `In Progress`, `In Review`, and `Shipped` persists immediately to SQLite and broadcasts over WebSockets to every connected member on that board.
* **Actionable Alerts:** Assigning tasks, posting comments, moving cards, or adding project members pushes instant bell notifications and dark toast banners directly to affected users.

---

## Key Features

### Authentication & Role-Tagged Accounts (`/login/`, `/register/`)
* **Specialty Role Selector:** Users register with an engineering or design specialty (`Frontend`, `Backend`, `AI/ML`, `UI/UX`, or `Full-Stack`) displayed on profile cards and collaborator lists.
* **Validation & Demo Onboarding:** Clean validation errors and quick demo account details for fast local evaluation.

### Group Projects Hub (`/dashboard/`)
* **2x2 Responsive Project Grid:** Cards show category eyebrows (`HARDWARE • IOT`, `AI • WEB APP`, etc.), sprint goal summaries, overlapping teammate avatar stacks, completion progress bars (emerald when complete/high, indigo when active, plus `Completed` badge at 100%), and last-updated timestamps.
* **Live Search & Sidebar Quick-Jump:** Filter projects dynamically and jump straight to any workspace from the left sidebar (`My Projects`, `Assigned to Me`, `Notifications`, `YOUR PROJECTS`).
* **`+ New Project` Modal:** Create a project with sprint duration (`1 Week`, `2 Weeks (Sprint 1)`, `4 Weeks`), visibility (`Private (Team only)` or `Workspace`), and live user search to add teammates with instant invite notifications.

### Interactive Kanban Board (`/project/<id>/board/`)
* **Four-Column Drag-and-Drop Workflow:** Move cards smoothly between `Backlog`, `In Progress`, `In Review`, and `Shipped` using the native HTML5 Drag-and-Drop API with column drop-zone highlights, live card counters, and inline `+ Add card` inputs.
* **Multi-View Toolbar:** Switch between **`Board`** (Kanban), **`List`** (sortable compact table), **`Analytics`** (CSS distribution summary by status and assignee), and **`Settings`** (owner edit/delete controls).
* **Live Filtering & Controls:** Filter cards by clicking any teammate avatar in the top strip, search the board live, or filter/sort by priority, tag, and assignee.
* **Connection Status Indicator:** Pulsing emerald `Live Sync Active` / `Connected (WebSockets)` pill that switches to `Reconnecting...` if the socket drops and reconnects automatically.

### Slide-Over Task Detail & Comment Drawer
* **Inline Editing:** Edit the task title, description, assignee, status (moves the card live on the board behind the drawer), priority (`P0 Urgent`, `High`, `Normal`), domain tag (`Frontend`, `Backend`, `API`, `Database`, `Hardware`, `Security`, `UI/UX`, `Bug`), and due date.
* **Subtasks / Checklist:** Add and toggle checklist items while updating the `X/Y` counter directly on the Kanban card.
* **Activity Timeline & Threaded Comments:** Chronological view combining muted system activity entries (e.g., *"Moved from Backlog to In Progress"*) with teammate comment bubbles and quick markdown snippet helpers (`B`, `I`, `</>`).

### Real-Time Notifications & Secondary Views
* **Floating Notification Dropdown:** Anchored under the bell icon on authenticated pages with unread badge count, `Mark all read`, unread tinting, and deep-links straight to `/project/<id>/board/?task=<task_id>` (auto-opening the referenced task drawer).
* **Live Update Toasts:** Slide-in dark charcoal notifications in the bottom-right corner whenever a teammate creates, moves, edits, or comments on a task remotely.
* **Dedicated Pages:** **`/assigned-to-me/`** (cross-project task list for the signed-in user) and **`/notifications/`** (full history with `All` / `Unread` tabs).

---

## WebSocket Routes (`boards/routing.py` & `boards/consumers.py`)

| Endpoint | Channel Group | Purpose |
| :--- | :--- | :--- |
| `ws/board/<int:project_id>/` | `board_<project_id>` | Authenticated per-project room (verifies membership). Broadcasts `task_created`, `task_moved`, `task_updated`, `task_deleted`, `subtask_toggled`, `comment_added`, `activity_logged`, and `member_added`. |
| `ws/notifications/` | `user_<user_id>` | Authenticated per-user stream. Pushes live notification items, unread badge updates, and toast metadata when teammates assign, comment, move cards, or invite the user. |

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python, Django, Django Admin, Django built-in Authentication |
| **Real-Time / ASGI** | Django Channels, Daphne, `InMemoryChannelLayer` (local dev) |
| **Database** | SQLite (with Django ORM relational modeling) |
| **Frontend** | Semantic HTML5, Custom CSS3 (Flexbox & CSS Grid), Vanilla JavaScript (ES6+, Fetch API, HTML5 Drag-and-Drop, WebSocket client) |
| **Typography** | Google Fonts — `Inter` |

---

## Visual Design System

Built around a crisp Linear / Trello minimalist aesthetic:

| Role | Color |
| :--- | :--- |
| **Workspace Canvas** | `#F8FAFC` (Cool Light Slate) |
| **Cards, Sidebars, Modals & Drawers** | `#FFFFFF` (Pure White) |
| **Hairline Borders** | `#E2E8F0` |
| **Primary / Secondary Text** | `#0F172A` (Deep Slate) / `#64748B` (Muted Slate) |
| **Primary Brand & Actions** | `#4F46E5` (Electric Indigo, hover `#4338CA`, tint `#EEF2FF`) |
| **`P0 Urgent` / Overdue Pill** | `#FFE4E6` fill / `#BE123C` text (Soft Rose) |
| **`High` Priority Pill** | `#FEF3C7` fill / `#B45309` text (Warm Amber) |
| **`Normal` Priority Pill** | `#E0F2FE` fill / `#0369A1` text (Sky Blue) |
| **`Shipped` / `Active` / `Live Sync`** | `#DCFCE7` fill / `#15803D` text (Soft Emerald), pulsing `#10B981` dot |
| **Unread Notification Badge** | `#EF4444` (Red); unread row tint `#F5F7FF` |
| **Live Update Toast** | `#1E293B` (Dark Charcoal) with white text |

---

## Database Schema (`boards/models.py`)

| Model | Key Fields & Relations |
| :--- | :--- |
| **`UserProfile`** | `OneToOneField(User)`, `role` (`Frontend`, `Backend`, `AI/ML`, `UI/UX`, `Full-Stack`), `avatar_color`, `avatar` (optional `ImageField`) |
| **`Project`** | `name`, `category_label`, `description`, `sprint_label`, `sprint_duration`, `visibility`, `accent_color`, `owner`, `members` (M2M), `created_at`, `updated_at` |
| **`Task`** | `project`, `ticket_key` (e.g., `SF-128`), `title`, `description`, `status` (`backlog`, `in_progress`, `in_review`, `shipped`), `priority`, `tag`, `assignee`, `reporter`, `position`, `due_date`, `completed_at`, `created_at`, `updated_at` |
| **`Subtask`** | `task`, `title`, `is_completed`, `position` |
| **`TaskActivity`** | `task`, `actor`, `action_text`, `created_at` |
| **`Comment`** | `task`, `author`, `body`, `created_at` |
| **`Notification`** | `recipient`, `actor`, `project`, `task`, `message`, `is_read`, `created_at` |

---

## Key Routes

| Route | Description |
| :--- | :--- |
| `/` | Redirects authenticated users to `/dashboard/` |
| `/login/` & `/register/` | Sign-in and account creation with specialty role pills |
| `/dashboard/` | Group Projects Hub with progress cards, search, and `+ New Project` modal |
| `/project/<id>/board/` | Real-time Kanban board (`?task=<id>` opens drawer directly), List, Analytics, and Settings tabs |
| `/assigned-to-me/` | Cross-project view of tasks assigned to the logged-in user |
| `/notifications/` | Full notification history with `All` and `Unread` filters |
| `/admin/` | Django Admin configured for all workspace models |

---

## Project Structure

```text
sprintflo/
├── sprintflo/           # Django project config (settings.py, asgi.py, urls.py)
├── boards/              # Core app: models, views, consumers, routing, admin
│   ├── management/
│   │   └── commands/
│   │       └── seed_sprintflo.py
│   ├── static/          # Custom CSS design system & vanilla JS (DnD + WebSockets)
│   ├── templates/       # base, auth, dashboard, board, drawer, assigned, notifications
│   ├── admin.py
│   ├── consumers.py
│   ├── models.py
│   ├── routing.py
│   ├── urls.py
│   └── views.py
├── media/               # Optional user avatars
├── manage.py
└── README.md
```

---

## Getting Started

### Prerequisites
* Python 3.10+
* `pip`

### Local Setup

1. **Navigate to the project folder and create a virtual environment:**

   *Windows (PowerShell):*
   ```powershell
   cd sprintflo
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

   *macOS / Linux:*
   ```bash
   cd sprintflo
   python3 -m venv venv
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install django channels daphne
   ```

3. **Run database migrations:**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

4. **Seed the demo workspace (idempotent — safe to re-run):**
   ```bash
   python manage.py seed_sprintflo
   ```

5. **Start the ASGI development server:**
   ```bash
   python manage.py runserver
   ```
   > `'daphne'` is placed before `'django.contrib.staticfiles'` in `INSTALLED_APPS`, so `runserver` serves both HTTP pages and WebSocket connections without needing a separate server or Redis broker locally.

6. Open `http://127.0.0.1:8000/` in your browser.

### Testing Real-Time WebSocket Sync
1. Log in as **`aisha`** (`Password@123`) in a regular browser window and open **Smart Campus IoT**.
2. Log in as **`priya`** (`Password@123`) in an incognito window and open the same board.
3. Drag a card across columns, toggle a subtask, change an assignee, or post a comment in one window—the other window updates live, pops a bottom-right dark toast banner, and increments the red notification badge without refreshing.

---

## Seeded Demo Workspace

### Demo Accounts
All seeded users share the password **`Password@123`**:

| Username | Full Name | Specialty Role |
| :--- | :--- | :--- |
| `aisha` | Aisha Sharma | Full-Stack |
| `vaibhav` | Vaibhav S. | Backend |
| `priya` | Priya Sharma | Backend |
| `rohan` | Rohan Verma | Frontend |
| `ananya` | Ananya Nair | UI/UX |
| `aarav` | Aarav Mehta | AI/ML |

### Seeded Projects

| Project | Category | Description | Progress |
| :--- | :--- | :--- | :--- |
| **Smart Campus IoT** | `HARDWARE • IOT` | ESP32 sensor mesh and cloud dashboard | 12 / 16 tasks shipped (active sprint with subtasks, overdue item & comments) |
| **AI Study Buddy** | `AI • WEB APP` | Flashcard generator and syllabus web app | 6 / 12 tasks shipped |
| **Hackathon Portal** | `FULL-STACK • EVENT` | Team registration and judging portal | 10 / 10 tasks shipped (`Completed`) |
| **Banking API v2** | `BACKEND • FINTECH` | REST endpoints and transaction ledger | 4 / 14 tasks shipped |

---

## Security & Access Control

* **Authenticated Routes & Sockets:** All dashboard, board, task, comment, and notification views use `@login_required`, and WebSocket consumers verify authentication before joining groups.
* **Membership Enforcement:** Board views, JSON API endpoints, and `ws/board/<project_id>/` validate that the requesting user is a member of the target project (returning `403` or closing unauthorized sockets on private projects).
* **CSRF & XSS Hygiene:** Django CSRF tokens are attached to state-changing `fetch` requests (`POST`, `PATCH`, `DELETE`), and user-generated content is escaped before dynamic DOM insertion on live WebSocket updates.

### Production Scaling Note
For local development, SprintFlo uses `channels.layers.InMemoryChannelLayer` so no external broker is required. For multi-worker production deployments, configure **`channels-redis`** with a Redis instance in `settings.py` so WebSocket broadcasts propagate cleanly across processes.

---

## Author

**Kanika Arora**  
GitHub: [github.com/kanika648arora-lab](https://github.com/kanika648arora-lab)

---

## License

This project is released for educational and portfolio demonstration purposes. Add a `LICENSE` file (such as MIT) if you plan to distribute it publicly.
