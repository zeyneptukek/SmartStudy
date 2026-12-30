/* Chat for group rooms and partner spaces.
   - Loads the last 100 messages as JSON every 2 seconds while the browser tab is open, also when another
     tab of the room is shown; new messages from others then mark the "Chat" tab with a dot.
   - Every request gets a number; an answer that arrives after a newer one is ignored, so a slow,
     older answer can never hide a message that was just sent.
   - A sent message appears at once (greyed out) and is replaced by the saved one; if saving fails,
     the text goes back into the box with an error, it is never silently lost.
   Text is inserted with textContent, so messages can never inject HTML. */
(function () {
  'use strict';
  document.querySelectorAll('[data-chat]').forEach((box) => {
    const log = box.querySelector('[data-chat-log]');
    const form = box.querySelector('[data-chat-form]');
    const input = form.querySelector('textarea');
    const L = box.dataset;
    const panel = box.closest('[data-tab-panel]');
    const tabLink = panel ? document.querySelector(`[data-tabs] a[href="#${panel.id}"]`) : null;
    const headers = () => ({ 'X-CSRFToken': window.SmartStudy.csrf(), 'X-Requested-With': 'fetch' });
    let signature = '';
    let lastId = null;        // newest message id shown
    let asked = 0;            // number of the latest request sent
    let shown = 0;            // number of the request whose answer is on screen
    let pending = [];         // messages being sent right now
    let current = [];         // messages last received from the server
    let timer = null;

    const el = (tag, cls, text) => {
      const n = document.createElement(tag);
      if (cls) n.className = cls;
      if (text !== undefined) n.textContent = text;
      return n;
    };
    const chatVisible = () => !box.closest('[hidden]');

    function bubble(m) {
      const wrap = el('div', 'msg' + (m.mine ? ' mine' : '') + (m.pending ? ' sending' : ''));
      const meta = el('div', 'meta');
      if (!m.mine) meta.appendChild(el('strong', '', m.author));
      meta.appendChild(el('span', '', m.pending ? L.lSending : m.time));
      if (m.can_delete) {
        const del = el('button', '', L.lDelete);
        del.type = 'button';
        del.addEventListener('click', () => { if (confirm(L.lConfirm)) send({ action: 'delete', id: m.id }); });
        meta.appendChild(del);
      }
      wrap.appendChild(el('div', 'bubble', m.body));
      wrap.appendChild(meta);
      return wrap;
    }

    function render(messages) {
      current = messages;
      const all = messages.concat(pending.map((body) => ({ body, mine: true, pending: true })));
      const sig = JSON.stringify(all);
      if (sig === signature) return;
      signature = sig;
      const nearBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 80;
      log.replaceChildren();
      if (!all.length) log.appendChild(el('p', 'empty', L.lEmpty));
      all.forEach((m) => log.appendChild(bubble(m)));
      if (nearBottom || !log.dataset.loaded) log.scrollTop = log.scrollHeight;
      log.dataset.loaded = '1';

      // New messages from someone else while another tab is open: put a dot on the Chat tab.
      const newest = messages.length ? messages[messages.length - 1] : null;
      if (newest && lastId !== null && newest.id !== lastId && !newest.mine && !chatVisible() && tabLink) {
        tabLink.classList.add('has-new');
      }
      if (newest) lastId = newest.id;
    }

    function showError(text) {
      let note = form.querySelector('.chat-error');
      if (!note) { note = el('p', 'chat-error'); note.setAttribute('role', 'alert'); form.after(note); }
      note.textContent = text;
      clearTimeout(note.timer);
      note.timer = setTimeout(() => note.remove(), 6000);
    }

    async function request(options) {
      const number = ++asked;
      const res = await fetch(L.url, { cache: 'no-store', ...options });
      if (!res.ok) return res;
      const data = await res.json();
      if (number >= shown) { shown = number; render(data.messages); }  // ignore answers older than what is shown
      return res;
    }

    async function load() {
      try { await request({ headers: { 'X-Requested-With': 'fetch' } }); } catch (e) { /* offline: keep what we have */ }
    }

    async function send(fields) {
      const body = new FormData();
      Object.entries(fields).forEach(([k, v]) => body.set(k, v));
      try {
        const res = await request({ method: 'POST', body, headers: headers() });
        if (res.ok) return true;
        if (res.status === 403) showError(L.lExpired);
        else {
          let message = L.lFailed;
          try { message = (await res.json()).error || message; } catch (e) { /* not JSON */ }
          showError(message);
        }
      } catch (e) {
        showError(L.lOffline);
      }
      return false;
    }

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      input.value = '';
      pending.push(text);
      log.dataset.loaded = '';
      signature = '';
      render(current);      // shows the greyed-out message at once, the saved one replaces it
      const ok = await send({ body: text });
      pending.splice(pending.indexOf(text), 1);
      if (!ok) { input.value = text; signature = ''; }
      load();
    });
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); }
    });

    document.addEventListener('tab:shown', () => setTimeout(() => {
      if (chatVisible() && tabLink) tabLink.classList.remove('has-new');
      log.scrollTop = log.scrollHeight;
      load();
    }));
    const start = () => { if (!timer) { load(); timer = setInterval(load, 2000); } };
    const stop = () => { clearInterval(timer); timer = null; };
    document.addEventListener('visibilitychange', () => (document.hidden ? stop() : start()));
    window.addEventListener('focus', load);
    if (!document.hidden) start();
  });
})();
