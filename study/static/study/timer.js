/* Pomodoro timer with a progress ring. Uses wall-clock deadlines so it stays accurate in background tabs. */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const panel = document.querySelector('.timer');
  if (!panel) return;
  const L = panel.dataset;
  const ring = $('ring');
  const arc = $('ring-progress');
  const LENGTH = 2 * Math.PI * 52;
  arc.style.strokeDasharray = LENGTH;

  let phase = 'work';
  let initial = 25;
  let remaining = 25 * 60;
  let deadline = 0;
  let tick = null;

  const value = (id, max) => Math.max(1, Math.min(max, Number($(id).value) || 1));

  function show() {
    const m = String(Math.floor(remaining / 60)).padStart(2, '0');
    const s = String(remaining % 60).padStart(2, '0');
    $('clock').textContent = `${m}:${s}`;
    arc.style.strokeDashoffset = LENGTH * (1 - remaining / (initial * 60));
    document.title = tick ? `${m}:${s} · SmartStudy` : document.title.replace(/^\d\d:\d\d · /, '');
  }
  function stop() { if (tick) { clearInterval(tick); tick = null; } }
  function reset(mode) {
    stop();
    phase = mode;
    initial = mode === 'work' ? value('work', 60) : value('break', 30);
    remaining = initial * 60;
    $('phase').textContent = mode === 'work' ? L.lWork : L.lBreak;
    ring.classList.toggle('break', mode === 'break');
    show();
  }
  function update() {
    remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    show();
    if (!remaining) {
      stop();
      show();
      if (phase === 'work') {
        $('id_minutes').value = initial;
        $('source').value = 'timer';
        $('timer-status').textContent = L.lWorkDone;
        $('id_course').focus();
      } else {
        $('timer-status').textContent = L.lBreakDone;
      }
    }
  }
  function start() {
    if (tick) return;
    if (!remaining) reset(phase);
    deadline = Date.now() + remaining * 1000;
    tick = setInterval(update, 250);
    update();
  }

  $('start').onclick = start;
  $('pause').onclick = () => { if (tick) update(); stop(); show(); };
  $('reset').onclick = () => reset('work');
  $('break-start').onclick = () => { reset('break'); start(); };
  $('work').onchange = () => { if (!tick && phase === 'work') reset('work'); };
  $('break').onchange = () => { if (!tick && phase === 'break') reset('break'); };
  $('id_minutes').addEventListener('input', () => { $('source').value = 'manual'; });
  $('focus-mode').onclick = (e) => {
    const on = document.body.classList.toggle('focus-mode');
    e.currentTarget.textContent = on ? e.currentTarget.dataset.on : e.currentTarget.dataset.off;
  };
  reset('work');
})();
