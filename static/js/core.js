(function () {
  'use strict';

  function getCsrfToken() {
    if (window.SPRINTFLO_CSRF) return window.SPRINTFLO_CSRF;
    const match = document.cookie.match(/csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  }

  function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  async function apiFetch(url, options = {}) {
    const opts = Object.assign({ headers: {} }, options);
    const method = (opts.method || 'GET').toUpperCase();
    if (['POST', 'PATCH', 'PUT', 'DELETE'].includes(method)) {
      opts.headers['X-CSRFToken'] = getCsrfToken();
      if (!opts.headers['Content-Type'] && !(opts.body instanceof FormData)) {
        opts.headers['Content-Type'] = 'application/json';
      }
    }
    const resp = await fetch(url, opts);
    let data = {};
    try {
      data = await resp.json();
    } catch (_) {
      data = {};
    }
    if (!resp.ok) {
      const err = new Error(data.error || `Request failed (${resp.status})`);
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function renderAvatar(user, sizeClass = '', extraInnerHtml = '') {
    if (!user) {
      return `<span class="avatar ${sizeClass}" style="background:#94A3B8" title="Unassigned">?</span>`;
    }
    const name = escapeHtml(user.full_name || user.username);
    const initials = escapeHtml(user.initials || 'SF');
    const color = escapeHtml(user.avatar_color || '#4F46E5');
    return `<span class="avatar ${sizeClass}" style="background:${color}" title="${name}">${initials}${extraInnerHtml}</span>`;
  }

  function showLiveToast(message, isError = false) {
    const container = document.getElementById('sf-toast-container');
    if (!container || !message) return;

    const toast = document.createElement('div');
    toast.className = 'live-toast';
    toast.innerHTML = `
      <span class="toast-signal-dot" style="${isError ? 'background:#EF4444;box-shadow:0 0 0 3px rgba(239,68,68,0.25);' : ''}"></span>
      <span>${escapeHtml(message)}</span>
      <button type="button" class="toast-close" aria-label="Dismiss">&times;</button>
    `;
    toast.querySelector('.toast-close').addEventListener('click', () => toast.remove());
    container.appendChild(toast);
    setTimeout(() => {
      if (toast.parentNode) toast.remove();
    }, 4500);
  }

  function updateNotificationBadges(count) {
    const val = Number(count) || 0;
    document.querySelectorAll('[data-notif-badge]').forEach((badge) => {
      badge.textContent = String(val);
      badge.classList.toggle('hidden', val <= 0);
    });
    document.querySelectorAll('[data-sidebar-notif-count]').forEach((pill) => {
      pill.textContent = String(val);
      pill.classList.toggle('hidden', val <= 0);
    });
  }

  function renderNotificationItem(item) {
    const unreadClass = item.is_read ? '' : 'is-unread';
    const dotClass = item.is_read ? 'is-read' : '';
    const subParts = [];
    if (item.project_name) subParts.push(escapeHtml(item.project_name));
    if (item.relative_time) subParts.push(escapeHtml(item.relative_time));
    return `
      <div class="notif-row ${unreadClass}" data-notif-id="${item.id}" data-target-url="${escapeHtml(item.target_url)}">
        <span class="notif-unread-dot ${dotClass}"></span>
        ${renderAvatar(item.actor, 'avatar-sm')}
        <div class="notif-body">
          <div class="notif-msg">${escapeHtml(item.message)}</div>
          <div class="notif-meta">${subParts.join(' &bull; ')}</div>
        </div>
      </div>
    `;
  }

  function initNotificationBell() {
    const bellBtn = document.getElementById('notif-bell-btn');
    const dropdown = document.getElementById('notif-dropdown');
    const listEl = document.getElementById('notif-dropdown-list');
    const markAllBtn = document.getElementById('notif-mark-all-btn');
    if (!bellBtn || !dropdown || !listEl) return;

    async function loadNotifications() {
      try {
        const data = await apiFetch('/api/notifications/');
        updateNotificationBadges(data.unread_count);
        if (!data.notifications.length) {
          listEl.innerHTML = '<div class="notif-empty">You are all caught up!</div>';
          return;
        }
        listEl.innerHTML = data.notifications.map(renderNotificationItem).join('');
      } catch (err) {
        console.error('Failed to load notifications', err);
      }
    }

    bellBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const opening = dropdown.classList.contains('hidden');
      dropdown.classList.toggle('hidden');
      if (opening) {
        loadNotifications();
      }
    });

    document.addEventListener('click', (e) => {
      if (!dropdown.classList.contains('hidden') && !dropdown.contains(e.target) && !bellBtn.contains(e.target)) {
        dropdown.classList.add('hidden');
      }
    });

    listEl.addEventListener('click', async (e) => {
      const row = e.target.closest('[data-notif-id]');
      if (!row) return;
      const notifId = row.dataset.notifId;
      const targetUrl = row.dataset.targetUrl || '/dashboard/';
      try {
        const res = await apiFetch(`/api/notifications/${notifId}/read/`, { method: 'POST' });
        updateNotificationBadges(res.unread_count);
      } catch (_) {}
      window.location.href = targetUrl;
    });

    if (markAllBtn) {
      markAllBtn.addEventListener('click', async (e) => {
        e.stopPropagation();
        try {
          await apiFetch('/api/notifications/mark-all-read/', { method: 'POST' });
          updateNotificationBadges(0);
          listEl.querySelectorAll('.notif-row').forEach((r) => r.classList.remove('is-unread'));
          listEl.querySelectorAll('.notif-unread-dot').forEach((d) => d.classList.add('is-read'));
        } catch (err) {
          showLiveToast(err.message, true);
        }
      });
    }
  }

  function initNotificationsWebSocket() {
    if (!window.SPRINTFLO_USER_ID) return;
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const url = `${proto}://${window.location.host}/ws/notifications/`;
    let socket = null;
    let attempt = 0;

    function connect() {
      socket = new WebSocket(url);
      socket.onopen = () => {
        attempt = 0;
      };
      socket.onmessage = (evt) => {
        let msg = {};
        try {
          msg = JSON.parse(evt.data);
        } catch (_) {
          return;
        }
        if (typeof msg.unread_count === 'number') {
          updateNotificationBadges(msg.unread_count);
        }
        if (msg.event === 'notification_created' && msg.notification) {
          // Prepend into open dropdown if present
          const listEl = document.getElementById('notif-dropdown-list');
          if (listEl) {
            const empty = listEl.querySelector('.notif-empty');
            if (empty) empty.remove();
            listEl.insertAdjacentHTML('afterbegin', renderNotificationItem(msg.notification));
          }
          if (msg.toast && !window.SPRINTFLO_BOARD_HANDLES_TOAST) {
            showLiveToast(msg.toast);
          }
        }
      };
      socket.onclose = () => {
        const delay = Math.min(10000, 1000 * Math.pow(1.5, attempt));
        attempt += 1;
        setTimeout(connect, delay);
      };
    }
    connect();
  }

  document.addEventListener('DOMContentLoaded', () => {
    initNotificationBell();
    initNotificationsWebSocket();
  });

  window.SprintFlo = {
    apiFetch,
    escapeHtml,
    renderAvatar,
    showLiveToast,
    updateNotificationBadges,
  };
})();
