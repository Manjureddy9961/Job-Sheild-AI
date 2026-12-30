import { createClient } from 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/+esm';
const cfg = await (await fetch('/api/config')).json();
export const sb = createClient(cfg.url, cfg.anonKey);
export const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
export const h = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }; // textContent = XSS-safe
export function toast(msg) { let t = $('#toasts'); if (!t) { t = h('div'); t.id = 'toasts'; document.body.append(t); } const d = h('div', 'toast', msg); t.append(d); setTimeout(() => d.remove(), 3500); }
export async function api(path, method = 'GET', body) {
  const { data } = await sb.auth.getSession();
  const r = await fetch('/api' + path, { method, headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + (data.session?.access_token || '') }, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({}));
  if (r.status === 401 || (r.status === 403 && /not active/.test(j.error || ''))) {
  await sb.auth.signOut({ scope: 'local' }).catch(() => {});
  Object.keys(localStorage).filter(k => k.startsWith('sb-')).forEach(k => localStorage.removeItem(k));
  if (!location.pathname.endsWith('/login.html')) location.href = '/login.html?msg=expired';
  throw new Error(j.error || 'Session expired');
}
}
export async function needSession() { const { data } = await sb.auth.getSession(); if (!data.session) { location.href = '/login.html'; throw 0; } }
export async function logout() { if (!confirm('Log out of JobShield AI?')) return; await sb.auth.signOut(); location.href = '/index.html'; }
export function count(el, to) { const t0 = performance.now(); (function f(t) { const k = Math.min(1, (t - t0) / 700); el.textContent = Math.round(to * k); if (k < 1) requestAnimationFrame(f); })(t0); }
export const SHIELD = '<svg viewBox="0 0 48 48"><defs><linearGradient id="sg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#38bdf8"/><stop offset="1" stop-color="#7c3aed"/></linearGradient></defs><path d="M24 3l17 6v13c0 11-7 19-17 23C14 41 7 33 7 22V9z" fill="url(#sg)"/><path d="M16 24l6 6 11-12" stroke="#fff" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>';
export function logo(box, withTag = true) { box.innerHTML = SHIELD + '<div><b>JobShield AI</b>' + (withTag ? '<small>DETECT · REVIEW · STAY SAFE</small>' : '') + '</div>'; }
export function gauge(box, score) { const g = h('div', 'gauge'); g.append(h('span', '0')); g.style.setProperty('--c', score <= 30 ? 'var(--ok)' : score <= 60 ? 'var(--warn)' : 'var(--bad)'); box.append(g);
  const t0 = performance.now(); (function f(t) { const k = Math.min(1, (t - t0) / 800); g.style.setProperty('--v', score * k); g.firstChild.textContent = Math.round(score * k) + '%'; if (k < 1) requestAnimationFrame(f); })(t0); }
export function result(box, r) {
  box.replaceChildren(); gauge(box, r.score);
  if (r.verdict) box.append(h('span', 'verdict ' + (r.verdict === 'Likely fake' ? 'bad' : 'good'), (r.verdict === 'Likely fake' ? '⚠ ' : '✓ ') + r.verdict));
  box.append(h('h3', '', r.level));
  if (r.ml_available) box.append(h('p', 'muted', `ML fake probability ${r.ml_score}% · Rule score ${r.rule_score}% · model ${r.model_version}`));
  else if (r.verdict) box.append(h('p', 'muted', 'Rule-based score only: the ML model is not loaded yet (run ml/train.py).'));
  for (const [t, a] of [['Why this was flagged', r.flags], ['Top ML signals', r.top_signals], ['Positive signs', r.positives], ['How to verify', r.verify]]) if (a?.length) { box.append(h('b', '', t)); const ul = h('ul'); a.forEach(x => ul.append(h('li', '', x))); box.append(ul); }
  box.append(h('p', 'muted', r.disclaimer || 'An estimate, not proof.'));
}
