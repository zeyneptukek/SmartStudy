/* Focus together: polls the session state every 2 seconds and counts down locally in between.
   The server is the source of truth, so everyone in a shared session sees the same timer. */
(function () {
  'use strict';
  const root = document.querySelector('[data-live]');
  if (!root) return;
  const L = root.dataset;
  const $ = (sel) => root.querySelector(sel);
  const arc = document.getElementById('ring-progress');
  const ring = document.getElementById('ring');
  const LENGTH = 2 * Math.PI * 52;
  arc.style.strokeDasharray = LENGTH;
  let data = null;
  let receivedAt = 0;
  let busy = false;

  const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
  const left = (t) => Math.max(0, t.running ? Math.ceil(t.remaining - (Date.now() - receivedAt) / 1000) : t.remaining);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };

  function describe(t) {
    if (!t) return '';
    const name = t.phase === 'work' ? L.lWork : L.lBreak;
    if (t.running) return `${name} — ${fmt(left(t))}`;
    if (t.phase === 'work' && t.remaining === t.total) return L.lWaiting;
    return `${name} — ${L.lPaused}`;
  }

  function paint() {
    if (!data) return;
    const t = data.timer;
    if (t) {
      const s = left(t);
      document.getElementById('clock').textContent = fmt(s);
      document.getElementById('phase').textContent = t.phase === 'work' ? L.lWork : L.lBreak;
      ring.classList.toggle('break', t.phase === 'break');
      arc.style.strokeDashoffset = LENGTH * (1 - s / t.total);
      document.title = t.running ? `${fmt(s)} · SmartStudy` : 'SmartStudy';
      if (t.running && s === 0) poll();
    }
    if (data.people && !data.synced) {
      root.querySelectorAll('[data-person-timer]').forEach((n, i) => {
        const p = data.people.filter((x) => x.timer)[i];
        if (p) n.textContent = p.active ? describe(p.timer) : L.lLeft;
      });
    }
  }

  function render() {
    if (data.ended) {
      $('[data-hint]').textContent = L.lEnded;
      root.querySelectorAll('[data-act]').forEach((b) => { b.hidden = true; });
      setTimeout(() => { window.location.href = L.back; }, 2500);
    }
    const t = data.timer;
    const show = (act, on) => { root.querySelector(`[data-act="${act}"]`).hidden = !on; };
    show('join', !data.ended && !data.joined);
    show('start', !data.ended && data.joined && t && !t.running);
    show('pause', !data.ended && data.joined && t && t.running);
    show('skip', !data.ended && data.joined && t && t.phase === 'break');
    show('leave', !data.ended && data.joined);
    show('end', !data.ended && data.can_end);
    $('[data-my-minutes]').textContent = `${data.my_minutes} ${L.lMin}`;
    const list = $('[data-people]');
    list.replaceChildren();
    data.people.forEach((p) => {
      const li = el('li');
      const av = el('span', 'avatar', p.name.slice(0, 1).toUpperCase());
      li.appendChild(av);
      const box = el('div', 'grow');
      box.appendChild(el('strong', '', p.me ? `${p.name} (${L.lYou})` : p.name));
      box.appendChild(el('br'));
      const sub = el('small', '', p.active ? (data.synced ? describe(data.timer) : '') : L.lLeft);
      if (!data.synced && p.timer) sub.setAttribute('data-person-timer', '');
      box.appendChild(sub);
      li.appendChild(box);
      li.appendChild(el('span', 'tag mint', `${p.minutes} ${L.lMin}`));
      list.appendChild(li);
    });
    paint();
  }

  async function poll() {
    if (busy) return;
    busy = true;
    try {
      const res = await fetch(L.state, { headers: { 'X-Requested-With': 'fetch' } });
      if (res.ok) { data = await res.json(); receivedAt = Date.now(); render(); }
    } catch (e) { /* offline: keep counting locally */ }
    busy = false;
  }

  root.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-act]');
    if (!b) return;
    if (b.dataset.act === 'end' && !confirm(L.lConfirmEnd)) return;
    const body = new FormData();
    body.set('action', b.dataset.act);
    b.disabled = true;
    const res = await fetch(L.action, { method: 'POST', body, headers: { 'X-CSRFToken': window.SmartStudy.csrf(), 'X-Requested-With': 'fetch' } });
    b.disabled = false;
    if (res.ok || res.status === 403) { data = await res.json(); receivedAt = Date.now(); render(); }
    if (b.dataset.act === 'leave') window.location.href = L.back;
  });

  const fm = document.getElementById('focus-mode');
  if (fm) fm.addEventListener('click', () => {
    const on = document.body.classList.toggle('focus-mode');
    fm.textContent = on ? fm.dataset.on : fm.dataset.off;
  });

  poll();
  setInterval(poll, 2000);
  setInterval(paint, 250);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
})();
