/* SmartStudy shared behaviour: theme, mobile menu, tabs, confirmations, live notifications. */
(function () {
  'use strict';
  const doc = document.documentElement;
  const csrf = () => (document.querySelector('meta[name="csrf-token"]') || {}).content || '';
  window.SmartStudy = { csrf };

  /* ---------- light / dark theme ---------- */
  function paintThemeButtons() {
    const dark = doc.dataset.theme === 'dark';
    document.querySelectorAll('[data-theme-toggle]').forEach((b) => {
      b.setAttribute('aria-pressed', String(dark));
      const svg = b.querySelector('svg');
      if (svg) svg.innerHTML = dark
        ? '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'
        : '<path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/>';
    });
  }
  document.querySelectorAll('[data-theme-toggle]').forEach((b) => b.addEventListener('click', () => {
    doc.dataset.theme = doc.dataset.theme === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem('ss-theme', doc.dataset.theme); } catch (e) { /* storage unavailable */ }
    paintThemeButtons();
  }));
  paintThemeButtons();

  /* ---------- mobile menu ---------- */
  const toggle = document.querySelector('[data-nav-toggle]');
  if (toggle) {
    toggle.addEventListener('click', () => document.body.classList.toggle('nav-open'));
    document.addEventListener('click', (e) => {
      if (document.body.classList.contains('nav-open') && !e.target.closest('.sidebar') && !e.target.closest('[data-nav-toggle]')) {
        document.body.classList.remove('nav-open');
      }
    });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') document.body.classList.remove('nav-open'); });
  }

  /* ---------- "are you sure?" for delete buttons ---------- */
  document.addEventListener('submit', (e) => {
    const btn = e.submitter;
    const message = (btn && btn.dataset.confirm) || e.target.dataset.confirm;
    if (message && !window.confirm(message)) e.preventDefault();
  });

  /* ---------- tabs (study room) ---------- */
  const tabList = document.querySelector('[data-tabs]');
  if (tabList) {
    const links = [...tabList.querySelectorAll('a[href^="#"]')];
    const panels = [...document.querySelectorAll('[data-tab-panel]')];
    const show = (id, focus) => {
      if (!panels.some((p) => p.id === id)) id = panels[0].id;
      panels.forEach((p) => { p.hidden = p.id !== id; });
      links.forEach((a) => a.setAttribute('aria-selected', String(a.hash === '#' + id)));
      document.dispatchEvent(new CustomEvent('tab:shown', { detail: id }));
      if (focus) tabList.querySelector(`a[href="#${id}"]`).focus();
    };
    links.forEach((a) => a.addEventListener('click', (e) => {
      e.preventDefault();
      history.replaceState(null, '', a.hash);
      show(a.hash.slice(1));
    }));
    show(location.hash.slice(1));
    window.addEventListener('hashchange', () => show(location.hash.slice(1)));
  }

  /* ---------- live notifications ---------- */
  const toasts = document.querySelector('[data-toasts]');
  const badges = document.querySelectorAll('[data-unread]');
  let last = null;
  function setUnread(n) {
    badges.forEach((b) => { b.textContent = n; b.hidden = !n; });
    document.title = document.title.replace(/^\(\d+\) /, '') ;
    if (n) document.title = `(${n}) ${document.title}`;
  }
  function toast(item) {
    const box = document.createElement('div');
    box.className = 'toast';
    const text = document.createElement('div');
    text.className = 'grow';
    text.textContent = item.message;
    box.appendChild(text);
    if (item.link) {
      const a = document.createElement('a');
      a.href = item.link;
      a.textContent = toasts.dataset.openLabel || 'Open';
      box.appendChild(a);
    }
    toasts.appendChild(box);
    setTimeout(() => box.remove(), 7000);
  }
  // Asks the server every 3 s (and whenever the window comes back into view) for new notifications.
  // An answer that arrives after a newer one is ignored, so the count never jumps back.
  let asked = 0, shown = 0;
  const onNotificationPage = !!document.querySelector('[data-notification-list]');
  function markRead(id) {
    const body = new FormData();
    body.set('action', 'read'); body.set('id', id);
    fetch(toasts.dataset.notifications || '/notifications/', { method: 'POST', body, headers: { 'X-CSRFToken': csrf(), 'X-Requested-With': 'fetch' } });
  }
  async function poll() {
    if (!toasts || document.hidden) return;
    const number = ++asked;
    try {
      const url = last === null ? toasts.dataset.feed : `${toasts.dataset.feed}?after=${last}`;
      const res = await fetch(url, { headers: { 'X-Requested-With': 'fetch' }, cache: 'no-store' });
      if (!res.ok || number < shown) return;
      shown = number;
      const data = await res.json();
      if (last !== null && data.items.length) {
        if (onNotificationPage && !document.querySelector('input:focus, textarea:focus')) { window.location.reload(); return; }
        // A message for the chat that is already open on this screen needs no pop-up: mark it read.
        const here = (item) => item.link && new URL(item.link, location.href).pathname === location.pathname
          && document.querySelector('[data-chat]') && !document.querySelector('[data-chat]').closest('[hidden]');
        data.items.slice().reverse().forEach((item) => {
          if (here(item)) markRead(item.id); else toast(item);
        });
        if (data.items.some(here)) data.unread -= data.items.filter(here).length;
      }
      last = data.last;
      setUnread(data.unread);
    } catch (e) { /* offline: try again next time */ }
  }
  if (toasts && badges.length) {
    poll();
    setInterval(poll, 3000);
    document.addEventListener('visibilitychange', poll);
    window.addEventListener('focus', poll);
  }

  /* notification page: mark read / delete without reloading */
  document.querySelectorAll('[data-notification-form]').forEach((form) => form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const body = new FormData(form);
    if (e.submitter && e.submitter.name) body.set(e.submitter.name, e.submitter.value);
    /* Note: form.action would return the <input name="action">, not the URL, so read the attribute. */
    const url = form.getAttribute('action') || window.location.pathname;
    const res = await fetch(url, { method: 'POST', body, headers: { 'X-CSRFToken': csrf(), 'X-Requested-With': 'fetch' } });
    if (!res.ok) { window.location.reload(); return; }
    const data = await res.json();
    setUnread(data.unread);
    const action = body.get('action');
    if (action === 'read_all') document.querySelectorAll('[data-notification].unread').forEach((li) => li.classList.remove('unread'));
    const li = form.closest('[data-notification]');
    if (li && action === 'delete') li.remove();
    if (li && action === 'read') { li.classList.remove('unread'); form.querySelector('[value="read"]')?.remove(); }
  }));
})();
