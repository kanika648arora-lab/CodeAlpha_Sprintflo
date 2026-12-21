(function () {
  'use strict';

  const { apiFetch, escapeHtml, renderAvatar, showLiveToast } = window.SprintFlo;

  document.addEventListener('DOMContentLoaded', () => {
    const searchInput = document.getElementById('project-search-input');
    const gridEl = document.getElementById('projects-grid');
    const newProjectBtn = document.getElementById('open-new-project-btn');
    const modal = document.getElementById('new-project-modal');
    const closeBtns = document.querySelectorAll('[data-close-new-project]');
    const form = document.getElementById('new-project-form');

    const memberSearchInput = document.getElementById('project-member-search');
    const memberResultsEl = document.getElementById('project-member-results');
    const selectedChipsEl = document.getElementById('selected-member-chips');
    const selectedMembers = new Map();

    // Live filter on dashboard project cards
    if (searchInput && gridEl) {
      searchInput.addEventListener('input', () => {
        const q = searchInput.value.trim().toLowerCase();
        const cards = gridEl.querySelectorAll('.project-card');
        let visibleCount = 0;
        cards.forEach((card) => {
          const text = (card.dataset.searchText || '').toLowerCase();
          const show = !q || text.includes(q);
          card.classList.toggle('hidden', !show);
          if (show) visibleCount += 1;
        });
        const emptyEl = document.getElementById('projects-empty-state');
        if (emptyEl) {
          emptyEl.classList.toggle('hidden', visibleCount > 0);
        }
      });
    }

    function renderSelectedChips() {
      if (!selectedChipsEl) return;
      if (selectedMembers.size === 0) {
        selectedChipsEl.innerHTML = '';
        selectedChipsEl.classList.add('hidden');
        return;
      }
      selectedChipsEl.classList.remove('hidden');
      selectedChipsEl.innerHTML = Array.from(selectedMembers.values())
        .map((u) => `
          <span class="member-chip">
            ${renderAvatar(u, 'avatar-sm')}
            <span>${escapeHtml(u.full_name)}</span>
            <span class="member-chip-handle">@${escapeHtml(u.username)}</span>
            <button type="button" class="member-chip-remove" data-remove-user="${u.id}" aria-label="Remove">&times;</button>
          </span>
        `)
        .join('');
    }

    if (selectedChipsEl) {
      selectedChipsEl.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-remove-user]');
        if (!btn) return;
        selectedMembers.delete(Number(btn.dataset.removeUser));
        renderSelectedChips();
      });
    }

    let searchTimer = null;
    async function runUserSearch(query) {
      if (!memberResultsEl) return;
      try {
        const data = await apiFetch(`/api/users/search/?q=${encodeURIComponent(query)}`);
        const filtered = data.users.filter(
          (u) => u.id !== window.SPRINTFLO_USER_ID && !selectedMembers.has(u.id)
        );
        if (!filtered.length) {
          memberResultsEl.innerHTML = '<div class="member-search-item" style="color:var(--text-muted);cursor:default;">No matching teammates found</div>';
          memberResultsEl.classList.remove('hidden');
          return;
        }
        memberResultsEl.innerHTML = filtered
          .map((u) => `
            <div class="member-search-item" data-pick-user='${escapeHtml(JSON.stringify(u))}'>
              <span style="display:inline-flex;align-items:center;gap:8px;">
                ${renderAvatar(u, 'avatar-sm')}
                <strong>${escapeHtml(u.full_name)}</strong>
                <span style="color:var(--text-muted);">@${escapeHtml(u.username)}</span>
              </span>
              <span style="font-size:11.5px;color:var(--text-secondary);">${escapeHtml(u.role)}</span>
            </div>
          `)
          .join('');
        memberResultsEl.classList.remove('hidden');
      } catch (err) {
        console.error(err);
      }
    }

    if (memberSearchInput && memberResultsEl) {
      memberSearchInput.addEventListener('focus', () => {
        runUserSearch(memberSearchInput.value.trim());
      });
      memberSearchInput.addEventListener('input', () => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => {
          runUserSearch(memberSearchInput.value.trim());
        }, 150);
      });
      memberResultsEl.addEventListener('click', (e) => {
        const row = e.target.closest('[data-pick-user]');
        if (!row) return;
        const user = JSON.parse(row.dataset.pickUser);
        selectedMembers.set(user.id, user);
        renderSelectedChips();
        memberSearchInput.value = '';
        memberResultsEl.classList.add('hidden');
      });
      document.addEventListener('click', (e) => {
        if (!e.target.closest('.member-picker-box')) {
          memberResultsEl.classList.add('hidden');
        }
      });
    }

    function openModal() {
      if (!modal) return;
      modal.classList.remove('hidden');
      const nameInput = document.getElementById('new-project-name');
      if (nameInput) nameInput.focus();
    }

    function closeModal() {
      if (!modal) return;
      modal.classList.add('hidden');
    }

    if (newProjectBtn) newProjectBtn.addEventListener('click', openModal);
    closeBtns.forEach((btn) => btn.addEventListener('click', closeModal));
    if (modal) {
      modal.addEventListener('click', (e) => {
        if (e.target === modal) closeModal();
      });
    }

    if (form) {
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const name = document.getElementById('new-project-name').value.trim();
        const description = document.getElementById('new-project-desc').value.trim();
        const duration = document.getElementById('new-project-duration').value;
        const visibility = document.getElementById('new-project-visibility').value;
        const submitBtn = document.getElementById('create-project-submit');

        if (!name) {
          showLiveToast('Please enter a project name.', true);
          return;
        }
        submitBtn.disabled = true;
        submitBtn.textContent = 'Creating...';
        try {
          const res = await apiFetch('/api/projects/', {
            method: 'POST',
            body: JSON.stringify({
              name,
              description,
              sprint_duration: duration,
              visibility,
              member_ids: Array.from(selectedMembers.keys()),
            }),
          });
          window.location.href = res.redirect_url;
        } catch (err) {
          showLiveToast(err.message, true);
          submitBtn.disabled = false;
          submitBtn.textContent = 'Create Project';
        }
      });
    }
  });
})();
