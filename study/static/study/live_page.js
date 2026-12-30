/* Live study room / partner space.
   Every 4 s the page asks the server for a short fingerprint of its content (polls, votes, sessions,
   tasks, resources, members, meetings, to-dos). When somebody else changed something, the page reloads
   itself on the same tab and scroll position. If you are in the middle of typing, it does not reload:
   a small bar offers "Show changes" instead, so nothing you typed is lost. The chat has its own live updates. */
(function () {
  const box = document.querySelector('[data-live-page]');
  if (!box) return;
  const url = box.dataset.livePage;
  let version = box.dataset.version;
  let typed = false;
  let bar = null;
  const key = 'live-scroll:' + location.pathname;

  // Come back to the same place after an automatic reload.
  const saved = sessionStorage.getItem(key);
  if (saved !== null) {
    sessionStorage.removeItem(key);
    window.scrollTo(0, parseInt(saved, 10) || 0);
  }

  const inChat = (el) => el && el.closest && el.closest('[data-chat]');
  document.addEventListener('input', (e) => { if (!inChat(e.target)) typed = true; });
  document.addEventListener('submit', () => { typed = false; });

  function busy() {
    const el = document.activeElement;
    const typing = el && el.matches && el.matches('input, textarea, select');
    const chatHasText = [...document.querySelectorAll('[data-chat] textarea, [data-chat] input[type=text], [data-chat] input:not([type])')]
      .some((i) => i.value.trim());
    return typed || chatHasText || typing;
  }

  function reload() {
    sessionStorage.setItem(key, String(window.scrollY));
    location.reload();
  }

  function offer() {
    if (bar) return;
    bar = document.createElement('div');
    bar.className = 'live-bar';
    bar.setAttribute('role', 'status');
    const text = document.createElement('span');
    text.textContent = box.dataset.lChanged;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'btn-sm';
    button.textContent = box.dataset.lReload;
    button.addEventListener('click', reload);
    bar.append(text, button);
    document.body.appendChild(bar);
  }

  async function check() {
    if (document.hidden) return;
    try {
      const response = await fetch(url, { headers: { 'x-requested-with': 'fetch' }, cache: 'no-store' });
      if (!response.ok) return;
      const data = await response.json();
      if (data.version === version) return;
      if (busy()) offer(); else reload();
    } catch (e) { /* offline for a moment: try again next time */ }
  }

  setInterval(check, 4000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) check(); });
})();
