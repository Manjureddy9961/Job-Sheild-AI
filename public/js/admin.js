import { api, $, $$, h, toast, logout, needSession, logo, count } from './app.js';
await needSession(); logo($('#logo'), false); $('#out').onclick = logout;
let st; try { st = await api('/admin/stats'); } catch { location.href = '/login.html'; }
Object.entries(st).forEach(([k, v]) => { const c = h('div', 'card hover'), b = h('b', '', '0'); b.style.cssText = 'font-size:2rem;color:var(--cy)'; c.append(b, h('div', 'muted', k)); $('#stats').append(c); count(b, v); });
$$('#tabs button').forEach(b => b.onclick = () => { $$('#tabs button').forEach(x => x.classList.toggle('on', x === b)); $$('.tab').forEach(t => t.hidden = t.id !== b.dataset.t); });
const head = (t, a) => { t.replaceChildren(); const r = h('tr'); a.forEach(x => r.append(h('th', '', x))); t.append(r); };
const act = (txt, cls, fn, q) => { const b = h('button', 'btn sm ' + cls, txt); b.onclick = async () => { if (!confirm(q)) return; try { await fn(); toast('Done'); users(); reports(); logs(); } catch (e) { toast(e.message); } }; return b; };
async function users() { const t = $('#ut'); head(t, ['Name', 'Mobile', 'Email', 'Status', 'Role', '']); for (const u of await api('/admin/users?q=' + encodeURIComponent($('#q').value))) { const r = h('tr'); [u.full_name || '-', u.mobile_number || '-', u.email, u.status, u.role].forEach(x => r.append(h('td', '', x))); const d = h('td');
  d.append(u.status === 'active' ? act('Suspend', 'danger', () => api('/admin/users/' + u.id, 'PATCH', { status: 'suspended' }), 'Suspend this user?') : act('Restore', '', () => api('/admin/users/' + u.id, 'PATCH', { status: 'active' }), 'Restore this user?'),
    act(u.role === 'admin' ? 'Make user' : 'Make admin', 'ghost', () => api('/admin/users/' + u.id, 'PATCH', { role: u.role === 'admin' ? 'user' : 'admin' }), 'Change role?')); r.append(d); t.append(r); } }
async function reports() { const t = $('#rt'); head(t, ['Target', 'Description', 'Status', '']); for (const x of await api('/admin/reports')) { const r = h('tr'); [x.target.slice(0, 40), x.description.slice(0, 60), x.status].forEach(v => r.append(h('td', '', v))); const d = h('td');
  d.append(act('Approve', '', () => api('/admin/reports/' + x.id, 'PATCH', { status: 'approved' }), 'Approve? It will show as a warning to all users.'), act('Reject', 'ghost', () => api('/admin/reports/' + x.id, 'PATCH', { status: 'rejected' }), 'Reject this report?')); r.append(d); t.append(r); } }
async function logs() { const t = $('#lt'); head(t, ['When', 'Action', 'Target']); for (const l of await api('/admin/logs')) { const r = h('tr'); [new Date(l.created_at).toLocaleString(), l.action, l.target].forEach(v => r.append(h('td', '', v))); t.append(r); } }
$('#q').oninput = users; users(); reports(); logs();
