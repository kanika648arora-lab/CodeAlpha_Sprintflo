(function () {
  'use strict';

  const { apiFetch, escapeHtml, renderAvatar, showLiveToast } = window.SprintFlo;
  window.SPRINTFLO_BOARD_HANDLES_TOAST = true;

  const projectDataEl = document.getElementById('board-project-data');
  const tasksDataEl = document.getElementById('board-tasks-data');
  if (!projectDataEl || !tasksDataEl) return;

  let project = JSON.parse(projectDataEl.textContent);
  let tasks = JSON.parse(tasksDataEl.textContent);

  const STATUS_COLUMNS = [
    { key: 'backlog', label: 'Backlog' },
    { key: 'in_progress', label: 'In Progress' },
    { key: 'in_review', label: 'In Review' },
    { key: 'shipped', label: 'Shipped' },
  ];

  const PRIORITY_OPTIONS = [
    { key: 'urgent', label: 'P0 Urgent' },
    { key: 'high', label: 'High' },
    { key: 'normal', label: 'Normal' },
  ];

  const TAG_OPTIONS = ['Frontend', 'Backend', 'API', 'Database', 'Hardware', 'Security', 'UI/UX', 'Bug'];

  let state = {
    view: 'board', // board | list | analytics | settings
    search: '',
    memberFilterId: null,
    priorityFilter: 'all',
    tagFilter: 'all',
    groupBy: 'status', // status | priority | assignee
    sortBy: 'position', // position | priority | due_date
    activeTaskId: null,
    activeTaskDetails: null,
    editingDescription: false,
    quickAddStatus: null,
  };

  function tagCssClass(tag) {
    return 'tag-' + String(tag || 'Backend').replace(/[^A-Za-z0-9]/g, '');
  }

  function priorityBadgeHtml(task, showShippedPill = true) {
    if (showShippedPill && task.status === 'shipped') {
      return '<span class="pill pill-shipped">Shipped</span>';
    }
    const cls = task.priority === 'urgent' ? 'pill-urgent' : task.priority === 'high' ? 'pill-high' : 'pill-normal';
    return `<span class="pill ${cls}">${escapeHtml(task.priority_label)}</span>`;
  }

  function formatCommentBody(raw) {
    let safe = escapeHtml(raw);
    safe = safe.replace(/`([^`]+)`/g, '<code>$1</code>');
    safe = safe.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    safe = safe.replace(/\*([^*]+)\*/g, '<em>$1</em>');
    return safe.replace(/\n/g, '<br>');
  }

  function getFilteredTasks() {
    const q = state.search.trim().toLowerCase();
    const list = tasks.filter((t) => {
      if (state.memberFilterId && t.assignee_id !== state.memberFilterId) return false;
      if (state.priorityFilter !== 'all' && t.priority !== state.priorityFilter) return false;
      if (state.tagFilter !== 'all' && t.tag !== state.tagFilter) return false;
      if (q) {
        const hay = [
          t.ticket_key,
          t.title,
          t.description,
          t.tag,
          t.assignee ? t.assignee.full_name : '',
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      if (state.sortBy === 'priority') {
        if (a.priority_weight !== b.priority_weight) return a.priority_weight - b.priority_weight;
        return a.position - b.position;
      }
      if (state.sortBy === 'due_date') {
        const ad = a.due_date || '9999-12-31';
        const bd = b.due_date || '9999-12-31';
        if (ad !== bd) return ad.localeCompare(bd);
        return a.position - b.position;
      }
      return (a.position - b.position) || (a.id - b.id);
    });

    return list;
  }

  function updateSprintHeaderStats(stats) {
    if (stats) {
      project.total_tasks = stats.total_tasks;
      project.shipped_tasks = stats.shipped_tasks;
      project.completion_percent = stats.completion_percent;
    } else {
      project.total_tasks = tasks.length;
      project.shipped_tasks = tasks.filter((t) => t.status === 'shipped').length;
      project.completion_percent = project.total_tasks
        ? Math.floor((project.shipped_tasks * 100) / project.total_tasks)
        : 0;
    }
    const subEl = document.getElementById('sprint-progress-subtitle');
    if (subEl) {
      const endPart = project.sprint_end_display ? `Ends ${project.sprint_end_display} &bull; ` : '';
      subEl.innerHTML = `${endPart}Progress ${project.completion_percent}% (${project.shipped_tasks}/${project.total_tasks} tasks)`;
    }
    const pillEl = document.getElementById('sprint-active-pill');
    if (pillEl) {
      pillEl.textContent = project.completion_percent === 100 && project.total_tasks > 0 ? 'Completed' : 'Active';
    }
  }

  function renderMemberStrip() {
    const strip = document.getElementById('board-member-strip');
    if (!strip) return;
    strip.innerHTML = project.members
      .map((m) => {
        const active = state.memberFilterId === m.id ? 'is-active' : '';
        return `
          <button type="button" class="member-filter-btn ${active}" data-filter-member="${m.id}" title="Filter by ${escapeHtml(m.full_name)}">
            ${renderAvatar(m)}
          </button>
        `;
      })
      .join('');
  }

  function renderCardHtml(task) {
    const isShipped = task.status === 'shipped';
    const subtaskHtml =
      task.subtasks_total > 0
        ? `<span class="meta-chip" title="Subtasks">
             <svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2" y="2" width="12" height="12" rx="3"/><path d="M5 8.2l2 2 4-4"/></svg>
             ${task.subtasks_done}/${task.subtasks_total}
           </span>`
        : '';

    let dueHtml = '';
    if (isShipped) {
      const dtLabel = task.completed_at_display || task.due_date_display || 'Done';
      dueHtml = `<span class="meta-chip is-completed-date">&#10003; Completed ${escapeHtml(dtLabel)}</span>`;
    } else if (task.due_date_display) {
      if (task.is_overdue) {
        dueHtml = `<span class="meta-chip is-overdue">Overdue &bull; ${escapeHtml(task.due_date_display)}</span>`;
      } else {
        dueHtml = `<span class="meta-chip">
          <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2" y="3" width="12" height="11" rx="2"/><path d="M5 1.5v3M11 1.5v3M2 6.5h12"/></svg>
          ${escapeHtml(task.due_date_display)}
        </span>`;
      }
    }

    const commentHtml =
      task.comments_count > 0
        ? `<span class="meta-chip" title="Comments">
             <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M2.5 3.5h11v8H6l-3.5 2.5v-10.5z"/></svg>
             ${task.comments_count}
           </span>`
        : '';

    const checkOverlay = isShipped
      ? `<span class="avatar-shipped-check"><svg width="8" height="8" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="2"><path d="M2.5 6.5l2.5 2.5 4.5-5"/></svg></span>`
      : '';

    return `
      <div class="task-card" draggable="${state.groupBy === 'status' ? 'true' : 'false'}" data-task-id="${task.id}" data-status="${task.status}">
        <div class="task-card-top">
          <span class="pill ${tagCssClass(task.tag)}">${escapeHtml(task.tag)}</span>
          ${priorityBadgeHtml(task, true)}
        </div>
        <h4 class="task-card-title">${escapeHtml(task.title)}</h4>
        <div class="task-card-footer">
          <div class="task-meta-chips">
            ${subtaskHtml}
            ${dueHtml}
            ${commentHtml}
          </div>
          ${renderAvatar(task.assignee, 'avatar-sm', checkOverlay)}
        </div>
      </div>
    `;
  }

  function renderBoardView() {
    const container = document.getElementById('board-view');
    if (!container) return;
    const filtered = getFilteredTasks();

    let columns = [];
    if (state.groupBy === 'status') {
      columns = STATUS_COLUMNS.map((col) => ({
        key: col.key,
        label: col.label,
        items: filtered.filter((t) => t.status === col.key),
        allowAdd: true,
      }));
    } else if (state.groupBy === 'priority') {
      columns = PRIORITY_OPTIONS.map((p) => ({
        key: p.key,
        label: p.label,
        items: filtered.filter((t) => t.priority === p.key),
        allowAdd: false,
      }));
    } else {
      columns = project.members.map((m) => ({
        key: String(m.id),
        label: m.full_name,
        items: filtered.filter((t) => t.assignee_id === m.id),
        allowAdd: false,
      }));
      const unassigned = filtered.filter((t) => !t.assignee_id);
      if (unassigned.length) {
        columns.push({ key: 'unassigned', label: 'Unassigned', items: unassigned, allowAdd: false });
      }
    }

    const colStyle =
      columns.length === 3
        ? 'grid-template-columns: repeat(3, minmax(270px, 1fr));'
        : columns.length > 4
          ? `grid-template-columns: repeat(${columns.length}, minmax(270px, 1fr));`
          : '';

    container.innerHTML = `
      <div class="kanban-grid" style="${colStyle}">
        ${columns
          .map((col) => {
            const quickAddHtml =
              col.allowAdd && state.quickAddStatus === col.key
                ? `<form class="quick-add-box" data-quick-add-form="${col.key}">
                     <input type="text" class="form-input" placeholder="Enter task title..." required autofocus>
                     <div style="display:flex;gap:6px;justify-content:flex-end;">
                       <button type="button" class="btn btn-sm btn-ghost" data-cancel-quick-add>Cancel</button>
                       <button type="submit" class="btn btn-sm btn-primary">Add</button>
                     </div>
                   </form>`
                : col.allowAdd
                  ? `<button type="button" class="add-card-dashed" data-open-quick-add="${col.key}">+ Add card</button>`
                  : '';

            return `
              <div class="kanban-column" data-column-status="${escapeHtml(col.key)}">
                <div class="column-header">
                  <div class="column-title-wrap">
                    <h3 class="column-title">${escapeHtml(col.label)}</h3>
                    <span class="column-count">${col.items.length}</span>
                  </div>
                </div>
                <div class="column-cards" data-column-dropzone="${escapeHtml(col.key)}">
                  ${col.items.map(renderCardHtml).join('')}
                </div>
                ${quickAddHtml}
              </div>
            `;
          })
          .join('')}
      </div>
    `;

    attachBoardInteractions();
  }

  function renderListView() {
    const container = document.getElementById('list-view');
    if (!container) return;
    const filtered = getFilteredTasks();
    if (!filtered.length) {
      container.innerHTML = '<div class="panel-card" style="padding:36px;text-align:center;color:var(--text-secondary);">No tasks match the current filters.</div>';
      return;
    }

    container.innerHTML = `
      <div class="panel-card">
        <table class="task-table">
          <thead>
            <tr>
              <th>Key</th>
              <th>Title</th>
              <th>Status</th>
              <th>Priority</th>
              <th>Tag</th>
              <th>Assignee</th>
              <th>Due Date</th>
              <th>Progress</th>
            </tr>
          </thead>
          <tbody>
            ${filtered
              .map(
                (t) => `
                <tr data-list-task-id="${t.id}">
                  <td><span class="ticket-mono">${escapeHtml(t.ticket_key)}</span></td>
                  <td style="font-weight:600;">${escapeHtml(t.title)}</td>
                  <td><span class="pill ${t.status === 'shipped' ? 'pill-shipped' : 'pill-normal'}">${escapeHtml(t.status_label)}</span></td>
                  <td>${priorityBadgeHtml(t, false)}</td>
                  <td><span class="pill ${tagCssClass(t.tag)}">${escapeHtml(t.tag)}</span></td>
                  <td>
                    <span style="display:inline-flex;align-items:center;gap:7px;">
                      ${renderAvatar(t.assignee, 'avatar-sm')}
                      <span>${escapeHtml(t.assignee ? t.assignee.full_name : 'Unassigned')}</span>
                    </span>
                  </td>
                  <td>${t.is_overdue ? `<span class="pill pill-overdue">Overdue &bull; ${escapeHtml(t.due_date_display)}</span>` : escapeHtml(t.due_date_display || '—')}</td>
                  <td>${t.subtasks_total ? `${t.subtasks_done}/${t.subtasks_total}` : '—'}</td>
                </tr>
              `
              )
              .join('')}
          </tbody>
        </table>
      </div>
    `;

    container.querySelectorAll('[data-list-task-id]').forEach((row) => {
      row.addEventListener('click', () => openTaskDrawer(Number(row.dataset.listTaskId)));
    });
  }

  function renderAnalyticsView() {
    const container = document.getElementById('analytics-view');
    if (!container) return;
    const total = tasks.length || 1;

    const statusRows = STATUS_COLUMNS.map((c) => {
      const count = tasks.filter((t) => t.status === c.key).length;
      const pct = Math.round((count * 100) / total);
      const barColor = c.key === 'shipped' ? 'var(--emerald-dot)' : 'var(--indigo)';
      return `
        <div class="bar-row">
          <div class="bar-row-label"><span>${escapeHtml(c.label)}</span><span>${count} (${pct}%)</span></div>
          <div class="progress-track"><div class="progress-fill" style="width:${pct}%;background:${barColor};"></div></div>
        </div>
      `;
    }).join('');

    const memberRows = project.members
      .map((m) => {
        const count = tasks.filter((t) => t.assignee_id === m.id).length;
        const pct = Math.round((count * 100) / total);
        return `
          <div class="bar-row">
            <div class="bar-row-label">
              <span style="display:inline-flex;align-items:center;gap:7px;">${renderAvatar(m, 'avatar-sm')} ${escapeHtml(m.full_name)}</span>
              <span>${count} ${count === 1 ? 'task' : 'tasks'}</span>
            </div>
            <div class="progress-track"><div class="progress-fill" style="width:${pct}%;background:${escapeHtml(m.avatar_color)};"></div></div>
          </div>
        `;
      })
      .join('');

    const priorityRows = PRIORITY_OPTIONS.map((p) => {
      const count = tasks.filter((t) => t.priority === p.key).length;
      const pct = Math.round((count * 100) / total);
      const color = p.key === 'urgent' ? '#E11D48' : p.key === 'high' ? '#D97706' : '#0284C7';
      return `
        <div class="bar-row">
          <div class="bar-row-label"><span>${escapeHtml(p.label)}</span><span>${count}</span></div>
          <div class="progress-track"><div class="progress-fill" style="width:${pct}%;background:${color};"></div></div>
        </div>
      `;
    }).join('');

    const overdueCount = tasks.filter((t) => t.is_overdue).length;
    container.innerHTML = `
      <div class="analytics-grid">
        <div class="analytics-card">
          <h3>Status Distribution (${tasks.length} Total Tasks)</h3>
          ${statusRows}
        </div>
        <div class="analytics-card">
          <h3>Assignee Workload</h3>
          ${memberRows}
        </div>
        <div class="analytics-card">
          <h3>Priority Breakdown</h3>
          ${priorityRows}
        </div>
        <div class="analytics-card">
          <h3>Sprint Health</h3>
          <p style="color:var(--text-secondary);margin:0 0 12px;">
            <strong>${project.shipped_tasks}</strong> of <strong>${project.total_tasks}</strong> tasks shipped
            (<strong>${project.completion_percent}%</strong>).
          </p>
          <p style="color:${overdueCount ? 'var(--rose-text)' : 'var(--emerald-text)'};font-weight:600;margin:0;">
            ${overdueCount ? `${overdueCount} overdue task(s) need attention` : 'Zero overdue tasks — sprint on track!'}
          </p>
        </div>
      </div>
    `;
  }

  function renderActiveView() {
    const views = {
      board: document.getElementById('board-view'),
      list: document.getElementById('list-view'),
      analytics: document.getElementById('analytics-view'),
      settings: document.getElementById('settings-view'),
    };
    Object.entries(views).forEach(([k, el]) => {
      if (el) el.classList.toggle('hidden', state.view !== k);
    });

    document.querySelectorAll('[data-view-tab]').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.viewTab === state.view);
    });

    const toolbarControls = document.getElementById('board-toolbar-controls');
    if (toolbarControls) {
      toolbarControls.classList.toggle('hidden', state.view === 'analytics' || state.view === 'settings');
    }

    if (state.view === 'board') renderBoardView();
    if (state.view === 'list') renderListView();
    if (state.view === 'analytics') renderAnalyticsView();
  }

  // ------------------------------------------------------------------
  // Drag & Drop + Card Clicks + Quick Add
  // ------------------------------------------------------------------
  let draggedTaskId = null;

  function attachBoardInteractions() {
    const container = document.getElementById('board-view');
    if (!container) return;

    container.querySelectorAll('.task-card').forEach((card) => {
      card.addEventListener('click', () => {
        openTaskDrawer(Number(card.dataset.taskId));
      });

      card.addEventListener('dragstart', (e) => {
        if (state.groupBy !== 'status') return;
        draggedTaskId = Number(card.dataset.taskId);
        card.classList.add('is-dragging');
        e.dataTransfer.effectAllowed = 'move';
        e.dataTransfer.setData('text/plain', String(draggedTaskId));
      });

      card.addEventListener('dragend', () => {
        card.classList.remove('is-dragging');
        container.querySelectorAll('.kanban-column').forEach((c) => c.classList.remove('is-drag-over'));
        draggedTaskId = null;
      });
    });

    container.querySelectorAll('.kanban-column').forEach((colEl) => {
      colEl.addEventListener('dragover', (e) => {
        if (state.groupBy !== 'status') return;
        e.preventDefault();
        colEl.classList.add('is-drag-over');
      });

      colEl.addEventListener('dragleave', (e) => {
        if (!colEl.contains(e.relatedTarget)) {
          colEl.classList.remove('is-drag-over');
        }
      });

      colEl.addEventListener('drop', async (e) => {
        if (state.groupBy !== 'status') return;
        e.preventDefault();
        colEl.classList.remove('is-drag-over');
        const id = draggedTaskId || Number(e.dataTransfer.getData('text/plain'));
        const targetStatus = colEl.dataset.columnStatus;
        if (!id || !targetStatus) return;

        const task = tasks.find((t) => t.id === id);
        if (!task) return;

        const dropzone = colEl.querySelector('.column-cards');
        const cardEls = Array.from(dropzone.querySelectorAll('.task-card')).filter(
          (el) => Number(el.dataset.taskId) !== id
        );
        let targetPos = cardEls.length;
        for (let i = 0; i < cardEls.length; i += 1) {
          const rect = cardEls[i].getBoundingClientRect();
          if (e.clientY < rect.top + rect.height / 2) {
            targetPos = i;
            break;
          }
        }

        // Optimistic update
        const oldStatus = task.status;
        task.status = targetStatus;
        task.position = targetPos;
        updateSprintHeaderStats();
        renderActiveView();

        try {
          const res = await apiFetch(`/api/tasks/${id}/`, {
            method: 'PATCH',
            body: JSON.stringify({ status: targetStatus, position: targetPos }),
          });
          mergeTaskInState(res.task);
          updateSprintHeaderStats(res.project_stats);
          renderActiveView();
          if (state.activeTaskId === id) {
            state.activeTaskDetails = res.task;
            renderDrawerContent();
          }
        } catch (err) {
          task.status = oldStatus;
          renderActiveView();
          showLiveToast(err.message, true);
        }
      });
    });

    container.querySelectorAll('[data-open-quick-add]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.quickAddStatus = btn.dataset.openQuickAdd;
        renderBoardView();
        const input = container.querySelector('[data-quick-add-form] input');
        if (input) input.focus();
      });
    });

    container.querySelectorAll('[data-cancel-quick-add]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.quickAddStatus = null;
        renderBoardView();
      });
    });

    container.querySelectorAll('[data-quick-add-form]').forEach((form) => {
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const status = form.dataset.quickAddForm;
        const input = form.querySelector('input');
        const title = input.value.trim();
        if (!title) return;
        input.disabled = true;
        try {
          const res = await apiFetch(`/api/projects/${project.id}/tasks/`, {
            method: 'POST',
            body: JSON.stringify({ title, status }),
          });
          mergeTaskInState(res.task);
          updateSprintHeaderStats(res.project_stats);
          state.quickAddStatus = null;
          renderActiveView();
        } catch (err) {
          showLiveToast(err.message, true);
          input.disabled = false;
        }
      });
    });
  }

  function mergeTaskInState(updatedTask) {
    const idx = tasks.findIndex((t) => t.id === updatedTask.id);
    if (idx >= 0) {
      tasks[idx] = updatedTask;
    } else {
      tasks.push(updatedTask);
    }
  }

  // ------------------------------------------------------------------
  // Slide-Over Task Detail & Comment Drawer
  // ------------------------------------------------------------------
  const drawerBackdrop = document.getElementById('task-drawer-backdrop');
  const drawerBodyEl = document.getElementById('task-drawer-body');
  const drawerHeaderPillsEl = document.getElementById('drawer-header-pills');
  const drawerMoreMenu = document.getElementById('drawer-more-menu');

  async function openTaskDrawer(taskId) {
    state.activeTaskId = taskId;
    state.editingDescription = false;
    if (drawerBackdrop) drawerBackdrop.classList.remove('hidden');
    if (drawerBodyEl) {
      drawerBodyEl.innerHTML = '<div style="padding:28px;color:var(--text-secondary);">Loading task details...</div>';
    }
    try {
      const res = await apiFetch(`/api/tasks/${taskId}/`);
      state.activeTaskDetails = res.task;
      mergeTaskInState(res.task);
      renderDrawerContent();
    } catch (err) {
      showLiveToast(err.message, true);
      closeTaskDrawer();
    }
  }

  function closeTaskDrawer() {
    state.activeTaskId = null;
    state.activeTaskDetails = null;
    state.editingDescription = false;
    if (drawerBackdrop) drawerBackdrop.classList.add('hidden');
    if (drawerMoreMenu) drawerMoreMenu.classList.add('hidden');
  }

  function renderDrawerContent() {
    const task = state.activeTaskDetails;
    if (!task || !drawerBodyEl || !drawerHeaderPillsEl) return;

    drawerHeaderPillsEl.innerHTML = `
      <span class="pill ${tagCssClass(task.tag)}">${escapeHtml(task.tag)}</span>
      ${priorityBadgeHtml(task, false)}
    `;

    const memberOptions = [
      '<option value="">Unassigned</option>',
      ...project.members.map(
        (m) =>
          `<option value="${m.id}" ${task.assignee_id === m.id ? 'selected' : ''}>${escapeHtml(m.full_name)}</option>`
      ),
    ].join('');

    const statusOptions = STATUS_COLUMNS.map(
      (s) => `<option value="${s.key}" ${task.status === s.key ? 'selected' : ''}>${escapeHtml(s.label)}</option>`
    ).join('');

    const priorityOptions = PRIORITY_OPTIONS.map(
      (p) => `<option value="${p.key}" ${task.priority === p.key ? 'selected' : ''}>${escapeHtml(p.label)}</option>`
    ).join('');

    const tagOptions = TAG_OPTIONS.map(
      (tg) => `<option value="${tg}" ${task.tag === tg ? 'selected' : ''}>${escapeHtml(tg)}</option>`
    ).join('');

    const descriptionSection = state.editingDescription
      ? `<form id="drawer-desc-form">
           <textarea id="drawer-desc-textarea" class="form-textarea" rows="3" placeholder="Add task description...">${escapeHtml(task.description)}</textarea>
           <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:8px;">
             <button type="button" class="btn btn-sm btn-ghost" id="drawer-desc-cancel">Cancel</button>
             <button type="submit" class="btn btn-sm btn-primary">Save</button>
           </div>
         </form>`
      : `<p class="description-text">${task.description ? escapeHtml(task.description) : '<span style="color:var(--text-muted);">No description provided yet. Click edit to add context.</span>'}</p>`;

    const subtasksHtml = (task.subtasks || [])
      .map(
        (st) => `
        <div class="subtask-row">
          <label class="subtask-left ${st.is_completed ? 'is-done' : ''}">
            <input type="checkbox" data-toggle-subtask="${st.id}" ${st.is_completed ? 'checked' : ''}>
            <span>${escapeHtml(st.title)}</span>
          </label>
          <button type="button" class="icon-btn icon-btn-plain" style="width:26px;height:26px;" data-delete-subtask="${st.id}" title="Remove item">&times;</button>
        </div>
      `
      )
      .join('');

    // Build unified chronological timeline
    const timelineItems = [
      ...(task.activities || []).map((a) => ({ kind: 'activity', created_at: a.created_at, data: a })),
      ...(task.comments || []).map((c) => ({ kind: 'comment', created_at: c.created_at, data: c })),
    ].sort((a, b) => a.created_at.localeCompare(b.created_at));

    const timelineHtml = timelineItems.length
      ? timelineItems
          .map((item) => {
            if (item.kind === 'activity') {
              const a = item.data;
              return `
                <div class="activity-item">
                  <span class="activity-dot"></span>
                  <span>${escapeHtml(a.action_text)} &bull; <span style="color:var(--text-muted);">${escapeHtml(a.relative_time)}</span></span>
                </div>
              `;
            }
            const c = item.data;
            return `
              <div class="comment-item">
                ${renderAvatar(c.author, 'avatar-sm')}
                <div class="comment-bubble-wrap">
                  <div class="comment-author-row">
                    <span class="comment-author-name">${escapeHtml(c.author ? c.author.full_name : 'Member')}</span>
                    <span class="comment-time">${escapeHtml(c.relative_time)}</span>
                  </div>
                  <div class="comment-bubble">${formatCommentBody(c.body)}</div>
                </div>
              </div>
            `;
          })
          .join('')
      : '<div style="font-size:12.5px;color:var(--text-muted);">No activity or comments yet.</div>';

    const statusDotColor =
      task.status === 'shipped'
        ? '#10B981'
        : task.status === 'in_review'
          ? '#F59E0B'
          : task.status === 'in_progress'
            ? '#4F46E5'
            : '#94A3B8';

    drawerBodyEl.innerHTML = `
      <div class="drawer-breadcrumb">${escapeHtml(task.ticket_key)} &bull; Tasks / ${escapeHtml(task.tag)}</div>
      <input type="text" id="drawer-title-input" class="drawer-title-input" value="${escapeHtml(task.title)}">

      <div class="description-box">
        <div class="description-box-head">
          <span>Description</span>
          ${state.editingDescription ? '' : '<button type="button" class="mark-read-link" id="drawer-desc-edit-btn">Edit</button>'}
        </div>
        ${descriptionSection}
      </div>

      <div class="meta-grid-2">
        <div>
          <div class="meta-field-label">Assignee</div>
          <div class="meta-select-wrap">
            ${renderAvatar(task.assignee, 'avatar-sm')}
            <select id="drawer-assignee-select">${memberOptions}</select>
          </div>
        </div>
        <div>
          <div class="meta-field-label">Status</div>
          <div class="meta-select-wrap">
            <span style="width:8px;height:8px;border-radius:9999px;background:${statusDotColor};flex-shrink:0;"></span>
            <select id="drawer-status-select">${statusOptions}</select>
          </div>
        </div>
        <div>
          <div class="meta-field-label">Priority</div>
          <div class="meta-select-wrap">
            <select id="drawer-priority-select">${priorityOptions}</select>
          </div>
        </div>
        <div>
          <div class="meta-field-label">Tag</div>
          <div class="meta-select-wrap">
            <select id="drawer-tag-select">${tagOptions}</select>
          </div>
        </div>
        <div>
          <div class="meta-field-label">Due Date</div>
          <div class="meta-select-wrap">
            <input type="date" id="drawer-duedate-input" value="${escapeHtml(task.due_date || '')}">
          </div>
        </div>
      </div>

      <div class="subtasks-box">
        <div class="section-head-row">
          <span class="section-head-title">
            Subtasks
            <span class="column-count">${task.subtasks_done}/${task.subtasks_total}</span>
          </span>
        </div>
        <div id="drawer-subtasks-list">${subtasksHtml}</div>
        <form id="drawer-add-subtask-form" style="display:flex;gap:8px;margin-top:8px;">
          <input type="text" id="drawer-new-subtask-input" class="form-input" style="height:32px;padding:4px 10px;font-size:12.5px;" placeholder="+ Add checklist item...">
          <button type="submit" class="btn btn-sm btn-outline">Add</button>
        </form>
      </div>

      <div class="timeline-section">
        <div class="section-head-row">
          <span class="section-head-title">
            Activity &amp; Comments
            <span class="column-count" id="drawer-comments-count">${(task.comments || []).length}</span>
          </span>
        </div>
        <div class="timeline-list" id="drawer-timeline-list">${timelineHtml}</div>
      </div>
    `;

    wireDrawerControls();
  }

  async function patchActiveTask(fields) {
    if (!state.activeTaskId) return;
    try {
      const res = await apiFetch(`/api/tasks/${state.activeTaskId}/`, {
        method: 'PATCH',
        body: JSON.stringify(fields),
      });
      state.activeTaskDetails = res.task;
      mergeTaskInState(res.task);
      updateSprintHeaderStats(res.project_stats);
      renderActiveView();
      renderDrawerContent();
    } catch (err) {
      showLiveToast(err.message, true);
    }
  }

  function wireDrawerControls() {
    const task = state.activeTaskDetails;
    if (!task) return;

    const titleInput = document.getElementById('drawer-title-input');
    if (titleInput) {
      titleInput.addEventListener('blur', () => {
        const val = titleInput.value.trim();
        if (val && val !== task.title) {
          patchActiveTask({ title: val });
        } else if (!val) {
          titleInput.value = task.title;
        }
      });
      titleInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          titleInput.blur();
        }
      });
    }

    const editBtn = document.getElementById('drawer-desc-edit-btn');
    if (editBtn) {
      editBtn.addEventListener('click', () => {
        state.editingDescription = true;
        renderDrawerContent();
        const ta = document.getElementById('drawer-desc-textarea');
        if (ta) ta.focus();
      });
    }

    const cancelDescBtn = document.getElementById('drawer-desc-cancel');
    if (cancelDescBtn) {
      cancelDescBtn.addEventListener('click', () => {
        state.editingDescription = false;
        renderDrawerContent();
      });
    }

    const descForm = document.getElementById('drawer-desc-form');
    if (descForm) {
      descForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const val = document.getElementById('drawer-desc-textarea').value.trim();
        state.editingDescription = false;
        await patchActiveTask({ description: val });
      });
    }

    const assigneeSelect = document.getElementById('drawer-assignee-select');
    if (assigneeSelect) {
      assigneeSelect.addEventListener('change', () => {
        patchActiveTask({ assignee_id: assigneeSelect.value ? Number(assigneeSelect.value) : null });
      });
    }

    const statusSelect = document.getElementById('drawer-status-select');
    if (statusSelect) {
      statusSelect.addEventListener('change', () => {
        patchActiveTask({ status: statusSelect.value });
      });
    }

    const prioritySelect = document.getElementById('drawer-priority-select');
    if (prioritySelect) {
      prioritySelect.addEventListener('change', () => {
        patchActiveTask({ priority: prioritySelect.value });
      });
    }

    const tagSelect = document.getElementById('drawer-tag-select');
    if (tagSelect) {
      tagSelect.addEventListener('change', () => {
        patchActiveTask({ tag: tagSelect.value });
      });
    }

    const dueInput = document.getElementById('drawer-duedate-input');
    if (dueInput) {
      dueInput.addEventListener('change', () => {
        patchActiveTask({ due_date: dueInput.value });
      });
    }

    // Subtask toggles
    drawerBodyEl.querySelectorAll('[data-toggle-subtask]').forEach((cb) => {
      cb.addEventListener('change', async () => {
        const subId = Number(cb.dataset.toggleSubtask);
        try {
          const res = await apiFetch(`/api/subtasks/${subId}/`, {
            method: 'PATCH',
            body: JSON.stringify({ is_completed: cb.checked }),
          });
          state.activeTaskDetails = res.task;
          mergeTaskInState(res.task);
          renderActiveView();
          renderDrawerContent();
        } catch (err) {
          showLiveToast(err.message, true);
        }
      });
    });

    drawerBodyEl.querySelectorAll('[data-delete-subtask]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const subId = Number(btn.dataset.deleteSubtask);
        try {
          const res = await apiFetch(`/api/subtasks/${subId}/`, { method: 'DELETE' });
          state.activeTaskDetails = res.task;
          mergeTaskInState(res.task);
          renderActiveView();
          renderDrawerContent();
        } catch (err) {
          showLiveToast(err.message, true);
        }
      });
    });

    const addSubForm = document.getElementById('drawer-add-subtask-form');
    if (addSubForm) {
      addSubForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const input = document.getElementById('drawer-new-subtask-input');
        const title = input.value.trim();
        if (!title) return;
        input.disabled = true;
        try {
          const res = await apiFetch(`/api/tasks/${task.id}/subtasks/`, {
            method: 'POST',
            body: JSON.stringify({ title }),
          });
          state.activeTaskDetails = res.task;
          mergeTaskInState(res.task);
          renderActiveView();
          renderDrawerContent();
        } catch (err) {
          showLiveToast(err.message, true);
          input.disabled = false;
        }
      });
    }
  }

  // Drawer global actions (Close, Delete, Overflow, Comment Composer)
  document.getElementById('drawer-close-btn')?.addEventListener('click', closeTaskDrawer);
  if (drawerBackdrop) {
    drawerBackdrop.addEventListener('click', (e) => {
      if (e.target === drawerBackdrop) closeTaskDrawer();
    });
  }

  document.getElementById('drawer-delete-btn')?.addEventListener('click', async () => {
    if (!state.activeTaskId) return;
    if (!window.confirm('Delete this task permanently?')) return;
    const id = state.activeTaskId;
    try {
      const res = await apiFetch(`/api/tasks/${id}/`, { method: 'DELETE' });
      tasks = tasks.filter((t) => t.id !== id);
      closeTaskDrawer();
      updateSprintHeaderStats(res.project_stats);
      renderActiveView();
    } catch (err) {
      showLiveToast(err.message, true);
    }
  });

  document.getElementById('drawer-more-btn')?.addEventListener('click', (e) => {
    e.stopPropagation();
    drawerMoreMenu?.classList.toggle('hidden');
  });

  document.getElementById('drawer-copy-key-btn')?.addEventListener('click', () => {
    if (state.activeTaskDetails && navigator.clipboard) {
      navigator.clipboard.writeText(state.activeTaskDetails.ticket_key);
      showLiveToast(`Copied ${state.activeTaskDetails.ticket_key}`);
    }
    drawerMoreMenu?.classList.add('hidden');
  });

  document.getElementById('drawer-ship-now-btn')?.addEventListener('click', async () => {
    drawerMoreMenu?.classList.add('hidden');
    await patchActiveTask({ status: 'shipped' });
  });

  const commentForm = document.getElementById('drawer-comment-form');
  const commentTextarea = document.getElementById('drawer-comment-input');
  document.querySelectorAll('[data-fmt-wrap]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (!commentTextarea) return;
      const wrap = btn.dataset.fmtWrap;
      const start = commentTextarea.selectionStart;
      const end = commentTextarea.selectionEnd;
      const sel = commentTextarea.value.slice(start, end) || 'text';
      const replaced = `${wrap}${sel}${wrap}`;
      commentTextarea.setRangeText(replaced, start, end, 'select');
      commentTextarea.focus();
    });
  });

  if (commentForm && commentTextarea) {
    commentTextarea.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        commentForm.requestSubmit();
      }
    });

    commentForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!state.activeTaskId) return;
      const body = commentTextarea.value.trim();
      if (!body) return;
      const sendBtn = document.getElementById('drawer-comment-send');
      sendBtn.disabled = true;
      try {
        const res = await apiFetch(`/api/tasks/${state.activeTaskId}/comments/`, {
          method: 'POST',
          body: JSON.stringify({ body }),
        });
        commentTextarea.value = '';
        state.activeTaskDetails = res.task;
        mergeTaskInState(res.task);
        renderActiveView();
        renderDrawerContent();
        const scrollBox = document.querySelector('.drawer-scroll');
        if (scrollBox) scrollBox.scrollTop = scrollBox.scrollHeight;
      } catch (err) {
        showLiveToast(err.message, true);
      } finally {
        sendBtn.disabled = false;
      }
    });
  }

  // ------------------------------------------------------------------
  // Top Bar Controls, View Tabs, Filter Popover, New Task & Invite Modals
  // ------------------------------------------------------------------
  document.getElementById('board-member-strip')?.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-filter-member]');
    if (!btn) return;
    const id = Number(btn.dataset.filterMember);
    state.memberFilterId = state.memberFilterId === id ? null : id;
    renderMemberStrip();
    renderActiveView();
  });

  document.getElementById('board-search-input')?.addEventListener('input', (e) => {
    state.search = e.target.value;
    renderActiveView();
  });

  document.querySelectorAll('[data-view-tab]').forEach((tab) => {
    tab.addEventListener('click', () => {
      state.view = tab.dataset.viewTab;
      renderActiveView();
    });
  });

  document.getElementById('group-by-select')?.addEventListener('change', (e) => {
    state.groupBy = e.target.value;
    renderActiveView();
  });

  document.getElementById('sort-by-select')?.addEventListener('change', (e) => {
    state.sortBy = e.target.value;
    renderActiveView();
  });

  const filterBtn = document.getElementById('filter-popover-btn');
  const filterPopover = document.getElementById('filter-popover');
  if (filterBtn && filterPopover) {
    filterBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      filterPopover.classList.toggle('hidden');
    });
    document.addEventListener('click', (e) => {
      if (!filterPopover.contains(e.target) && !filterBtn.contains(e.target)) {
        filterPopover.classList.add('hidden');
      }
    });
    document.getElementById('filter-priority-select')?.addEventListener('change', (e) => {
      state.priorityFilter = e.target.value;
      renderActiveView();
    });
    document.getElementById('filter-tag-select')?.addEventListener('change', (e) => {
      state.tagFilter = e.target.value;
      renderActiveView();
    });
    document.getElementById('filter-clear-btn')?.addEventListener('click', () => {
      state.priorityFilter = 'all';
      state.tagFilter = 'all';
      state.memberFilterId = null;
      document.getElementById('filter-priority-select').value = 'all';
      document.getElementById('filter-tag-select').value = 'all';
      renderMemberStrip();
      renderActiveView();
      filterPopover.classList.add('hidden');
    });
  }

  // New Task Modal
  const newTaskModal = document.getElementById('new-task-modal');
  function populateNewTaskAssignees() {
    const sel = document.getElementById('new-task-assignee');
    if (!sel) return;
    sel.innerHTML =
      '<option value="">Unassigned</option>' +
      project.members.map((m) => `<option value="${m.id}">${escapeHtml(m.full_name)}</option>`).join('');
  }

  document.getElementById('open-new-task-btn')?.addEventListener('click', () => {
    populateNewTaskAssignees();
    newTaskModal?.classList.remove('hidden');
    document.getElementById('new-task-title')?.focus();
  });
  document.querySelectorAll('[data-close-new-task]').forEach((btn) => {
    btn.addEventListener('click', () => newTaskModal?.classList.add('hidden'));
  });
  newTaskModal?.addEventListener('click', (e) => {
    if (e.target === newTaskModal) newTaskModal.classList.add('hidden');
  });

  document.getElementById('new-task-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const title = document.getElementById('new-task-title').value.trim();
    if (!title) return;
    const submitBtn = document.getElementById('new-task-submit');
    submitBtn.disabled = true;
    try {
      const payload = {
        title,
        description: document.getElementById('new-task-desc').value.trim(),
        status: document.getElementById('new-task-status').value,
        priority: document.getElementById('new-task-priority').value,
        tag: document.getElementById('new-task-tag').value,
        assignee_id: document.getElementById('new-task-assignee').value || null,
        due_date: document.getElementById('new-task-due').value || null,
      };
      const res = await apiFetch(`/api/projects/${project.id}/tasks/`, {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      mergeTaskInState(res.task);
      updateSprintHeaderStats(res.project_stats);
      e.target.reset();
      newTaskModal?.classList.add('hidden');
      renderActiveView();
    } catch (err) {
      showLiveToast(err.message, true);
    } finally {
      submitBtn.disabled = false;
    }
  });

  // Invite Member Modal
  const inviteModal = document.getElementById('invite-member-modal');
  const inviteSearchInput = document.getElementById('invite-user-search');
  const inviteResultsEl = document.getElementById('invite-user-results');

  async function loadInviteCandidates(q = '') {
    if (!inviteResultsEl) return;
    try {
      const data = await apiFetch(`/api/users/search/?project_id=${project.id}&q=${encodeURIComponent(q)}`);
      if (!data.users.length) {
        inviteResultsEl.innerHTML = '<div style="padding:14px;text-align:center;color:var(--text-muted);font-size:13px;">No more registered users available to invite.</div>';
        return;
      }
      inviteResultsEl.innerHTML = data.users
        .map(
          (u) => `
          <div class="member-search-item" style="border-bottom:1px solid var(--border-hairline);">
            <span style="display:inline-flex;align-items:center;gap:9px;">
              ${renderAvatar(u, 'avatar-sm')}
              <span>
                <strong>${escapeHtml(u.full_name)}</strong>
                <span style="color:var(--text-muted);font-size:12px;">@${escapeHtml(u.username)} &bull; ${escapeHtml(u.role)}</span>
              </span>
            </span>
            <button type="button" class="btn btn-sm btn-primary" data-invite-uid="${u.id}">Invite</button>
          </div>
        `
        )
        .join('');
    } catch (err) {
      showLiveToast(err.message, true);
    }
  }

  document.getElementById('open-invite-modal-btn')?.addEventListener('click', () => {
    inviteModal?.classList.remove('hidden');
    loadInviteCandidates('');
    inviteSearchInput?.focus();
  });
  document.querySelectorAll('[data-close-invite-modal]').forEach((btn) => {
    btn.addEventListener('click', () => inviteModal?.classList.add('hidden'));
  });
  inviteModal?.addEventListener('click', (e) => {
    if (e.target === inviteModal) inviteModal.classList.add('hidden');
  });

  let inviteTimer = null;
  inviteSearchInput?.addEventListener('input', () => {
    clearTimeout(inviteTimer);
    inviteTimer = setTimeout(() => loadInviteCandidates(inviteSearchInput.value.trim()), 150);
  });

  inviteResultsEl?.addEventListener('click', async (e) => {
    const btn = e.target.closest('[data-invite-uid]');
    if (!btn) return;
    const uid = Number(btn.dataset.inviteUid);
    btn.disabled = true;
    btn.textContent = 'Adding...';
    try {
      const res = await apiFetch(`/api/projects/${project.id}/members/`, {
        method: 'POST',
        body: JSON.stringify({ user_id: uid }),
      });
      project.members = res.members;
      renderMemberStrip();
      loadInviteCandidates(inviteSearchInput?.value.trim() || '');
      showLiveToast('Teammate invited to board!');
    } catch (err) {
      showLiveToast(err.message, true);
      btn.disabled = false;
      btn.textContent = 'Invite';
    }
  });

  // Settings Tab Form (owner)
  document.getElementById('project-settings-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch(`/api/projects/${project.id}/`, {
        method: 'PATCH',
        body: JSON.stringify({
          name: document.getElementById('settings-project-name').value.trim(),
          category_label: document.getElementById('settings-project-category').value.trim(),
          sprint_label: document.getElementById('settings-sprint-label').value.trim(),
          description: document.getElementById('settings-project-desc').value.trim(),
          sprint_duration: document.getElementById('settings-sprint-duration').value,
          visibility: document.getElementById('settings-visibility').value,
        }),
      });
      project = res.project;
      document.getElementById('breadcrumb-project-name').textContent = project.name;
      document.getElementById('sprint-title-heading').textContent = project.sprint_label;
      showLiveToast('Project settings saved.');
    } catch (err) {
      showLiveToast(err.message, true);
    }
  });

  document.getElementById('delete-project-btn')?.addEventListener('click', async () => {
    if (!window.confirm(`Delete "${project.name}" and all its tasks permanently?`)) return;
    try {
      const res = await apiFetch(`/api/projects/${project.id}/`, { method: 'DELETE' });
      window.location.href = res.redirect_url;
    } catch (err) {
      showLiveToast(err.message, true);
    }
  });

  // ------------------------------------------------------------------
  // Real-Time Board WebSocket (/ws/board/<project_id>/)
  // ------------------------------------------------------------------
  function initBoardWebSocket() {
    const pill = document.getElementById('ws-status-pill');
    const pillText = document.getElementById('ws-status-text');
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const url = `${proto}://${window.location.host}/ws/board/${project.id}/`;
    let attempt = 0;

    function setWsConnected(connected) {
      if (!pill || !pillText) return;
      pill.classList.toggle('is-disconnected', !connected);
      pillText.textContent = connected ? 'Connected (WebSockets)' : 'Reconnecting...';
    }

    function connect() {
      const ws = new WebSocket(url);
      ws.onopen = () => {
        attempt = 0;
        setWsConnected(true);
      };

      ws.onmessage = (evt) => {
        let msg = {};
        try {
          msg = JSON.parse(evt.data);
        } catch (_) {
          return;
        }
        const ev = msg.event;
        const p = msg.payload || {};
        const isRemote = msg.actor_id && msg.actor_id !== window.SPRINTFLO_USER_ID;

        if (ev === 'task_created' && p.task) {
          mergeTaskInState(p.task);
          updateSprintHeaderStats(p.project_stats);
          renderActiveView();
        } else if ((ev === 'task_moved' || ev === 'task_updated') && p.task) {
          mergeTaskInState(p.task);
          updateSprintHeaderStats(p.project_stats);
          renderActiveView();
          if (state.activeTaskId === p.task.id) {
            state.activeTaskDetails = p.task;
            renderDrawerContent();
          }
        } else if (ev === 'task_deleted' && p.task_id) {
          tasks = tasks.filter((t) => t.id !== p.task_id);
          if (state.activeTaskId === p.task_id) closeTaskDrawer();
          updateSprintHeaderStats(p.project_stats);
          renderActiveView();
        } else if (ev === 'subtask_toggled' && p.task) {
          mergeTaskInState(p.task);
          renderActiveView();
          if (state.activeTaskId === p.task.id) {
            state.activeTaskDetails = p.task;
            renderDrawerContent();
          }
        } else if (ev === 'comment_added' && p.task_id) {
          const t = tasks.find((item) => item.id === p.task_id);
          if (t) t.comments_count = p.comments_count;
          renderActiveView();
          if (state.activeTaskId === p.task_id && state.activeTaskDetails && p.comment) {
            const existing = state.activeTaskDetails.comments || [];
            if (!existing.some((c) => c.id === p.comment.id)) {
              existing.push(p.comment);
              state.activeTaskDetails.comments = existing;
              renderDrawerContent();
            }
          }
        } else if (ev === 'member_added' && p.members) {
          project.members = p.members;
          renderMemberStrip();
          if (state.activeTaskId && state.activeTaskDetails) {
            renderDrawerContent();
          }
        }

        if (isRemote && msg.toast) {
          showLiveToast(msg.toast);
        }
      };

      ws.onclose = () => {
        setWsConnected(false);
        const delay = Math.min(10000, 1000 * Math.pow(1.5, attempt));
        attempt += 1;
        setTimeout(connect, delay);
      };
    }

    connect();
  }

  // Boot
  renderMemberStrip();
  updateSprintHeaderStats();
  renderActiveView();
  initBoardWebSocket();

  const initialTaskId = document.body.dataset.initialTaskId;
  if (initialTaskId) {
    openTaskDrawer(Number(initialTaskId));
  }
})();
