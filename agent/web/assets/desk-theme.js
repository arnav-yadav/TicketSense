/*
  desk-theme.js: the light/dark grade switch, shared by the landing page (/) and the cockpit (/app).

  1. In <head>, before any stylesheet, set the grade so the wrong one never flashes (one line, keep as is):

     <script>!function(d){var g;try{g=new URLSearchParams(location.search).get('grade')||localStorage.getItem('desk-theme')}catch(e){}if(g!=='light'&&g!=='dark')g=matchMedia('(prefers-color-scheme: light)').matches?'light':'dark';d.setAttribute('data-grade',g)}(document.documentElement)</script>

     Order: ?grade=light|dark in the URL (for links and screenshots), then the stored choice, then
     the system setting.
  2. Link assets/desk-theme.css and load this file (plain or as a module, anywhere after <body> starts).
  3. Any <button data-grade-toggle> switches the grade on a click. Name it "Light mode" (its text or a
     .desk-grade__label span); it gets aria-pressed="true" while the light grade is on. desk-theme.css
     styles a .desk-grade button: a 44px round control showing a sun in dark and a moon in light.

  A click stores the choice in localStorage "desk-theme" ("dark" | "light"). Until a visitor clicks,
  the grade follows the system setting live. Other scripts can listen for the "desk-grade" event on
  document (detail: { grade }) or call window.DeskTheme.set('light' | 'dark') / .toggle() / .get().
*/
(() => {
  const KEY = 'desk-theme';
  const root = document.documentElement;
  const mq = window.matchMedia ? matchMedia('(prefers-color-scheme: light)') : null;
  const stored = () => { try { const v = localStorage.getItem(KEY); return v === 'light' || v === 'dark' ? v : null; } catch { return null; } };
  const get = () => (root.getAttribute('data-grade') === 'light' ? 'light' : 'dark');

  // keep the browser's theme-color in step with the grade
  const refreshKit = () => {
    const bg = getComputedStyle(root).getPropertyValue('--p-bg').trim();
    root.dataset.tone = get();
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta && bg) meta.setAttribute('content', bg);
  };

  const paint = () => {
    const g = get();
    document.querySelectorAll('[data-grade-toggle]').forEach(b => {
      b.setAttribute('aria-pressed', g === 'light' ? 'true' : 'false');
    });
  };

  const set = (g, save) => {
    if (g !== 'light' && g !== 'dark') return;
    const changed = g !== get();
    root.setAttribute('data-grade', g);
    if (save) { try { localStorage.setItem(KEY, g); } catch { /* private mode: the switch still works for this visit */ } }
    paint();
    if (changed) {
      refreshKit();
      document.dispatchEvent(new CustomEvent('desk-grade', { detail: { grade: g } }));
    }
  };

  const boot = () => {
    if (!root.hasAttribute('data-grade')) set(stored() || (mq && mq.matches ? 'light' : 'dark'), false);
    paint();
    document.addEventListener('click', e => {
      const b = e.target.closest && e.target.closest('[data-grade-toggle]');
      if (!b) return;
      set(get() === 'light' ? 'dark' : 'light', true);
    });
    if (mq && mq.addEventListener) mq.addEventListener('change', e => { if (!stored()) set(e.matches ? 'light' : 'dark', false); });
  };

  window.DeskTheme = { get, set: g => set(g, true), toggle: () => set(get() === 'light' ? 'dark' : 'light', true) };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot, { once: true });
  else boot();
})();
