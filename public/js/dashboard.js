import { api, $, $$, h, toast, logout, needSession, logo, result, count } from './app.js';
await needSession(); logo($('#logo')); $('#out').onclick = logout;
const me = await api('/me'); $('#uname').textContent = me.name; $('#first').textContent = me.name.split(/[ @]/)[0]; if (me.role === 'admin') $('#adminlink').hidden = false;
function show(id) { $$('.view').forEach(v => v.hidden = v.id !== id); $$('.nav a[data-v]').forEach(a => a.classList.toggle('on', a.dataset.v === id)); scrollTo(0, 0);
  if (id === 'history' || id === 'dash') load(); if (id === 'community') reports(); }
$$('[data-v]').forEach(a => a.onclick = e => { e.preventDefault(); show(a.dataset.v); });
const badge = s => h('span', 'badge b' + (s <= 30 ? 0 : s <= 60 ? 1 : 2), s + '%');
function rows(t, list, del) { t.replaceChildren(); const hd = h('tr'); ['Type', 'Title', 'Source', 'Result', 'Date', ''].forEach(x => hd.append(h('th', '', x))); t.append(hd);
  if (!list.length) { const r = h('tr'); r.append(h('td', 'muted', 'No checks yet. Run your first check.')); t.append(r); return; }
  list.forEach(x => { const r = h('tr'); r.append(h('td', '', x.type), h('td', '', x.title.slice(0, 40)), h('td', '', (x.source || '').slice(0, 24))); const c = h('td'); c.append(badge(x.score)); r.append(c, h('td', '', new Date(x.date).toLocaleDateString()));
    const d = h('td'); if (del) { const b = h('button', 'btn danger sm', 'Delete'); b.onclick = async () => { if (!confirm('Delete this check?')) return; await api(`/history/${x.table}/${x.id}`, 'DELETE'); toast('Deleted'); load(); }; d.append(b); } r.append(d); t.append(r); }); }
let all = [];
async function load() { all = await api('/history'); rows($('#recent'), all.slice(0, 5), false); filter();
  const s = $('#stats'); s.replaceChildren(); [['Total checks', all.length], ['Lower-risk (up to 30%)', all.filter(x => x.score <= 30).length], ['Review carefully (31–60%)', all.filter(x => x.score > 30 && x.score <= 60).length], ['Higher-risk (above 60%)', all.filter(x => x.score > 60).length]]
    .forEach(([l, n]) => { const c = h('div', 'card stat hover'), b = h('b', '', '0'); const d = h('div'); d.append(b, h('span', 'muted', l)); c.append(d); s.append(c); count(b, n); }); }
function filter() { const q = $('#hq').value.toLowerCase(); rows($('#htable'), all.filter(x => (x.title + x.source).toLowerCase().includes(q)), true); }
$('#hq').oninput = filter;
const busy = async (btn, fn) => { btn.disabled = true; try { await fn(); } catch (e) { toast(e.message); } btn.disabled = false; };
$('#analyse').onclick = e => busy(e.target, async () => { const box = $('#jres'); box.replaceChildren(h('div', 'skeleton'));
  try { result(box, await api('/check-job', 'POST', { role: $('#role').value, company: $('#company').value, description: $('#desc').value, salary: $('#salary').value, experience: $('#exp').value, url: $('#jurl').value, email: $('#jemail').value })); }
  catch (err) { box.replaceChildren(h('h3', '', 'Analysis result'), h('p', 'err', err.message)); } });
$('#scan').onclick = e => busy(e.target, async () => { const box = $('#lres'); box.replaceChildren(h('div', 'skeleton'));
  try { result(box, await api('/scan-url', 'POST', { url: $('#lurl').value })); } catch (err) { box.replaceChildren(h('h3', '', 'Scan result'), h('p', 'err', err.message)); } });
async function reports() { const l = $('#rlist'); l.replaceChildren(); (await api('/reports')).forEach(r => { const d = h('div'); d.style.cssText = 'padding:10px 0;border-bottom:1px solid var(--line)'; d.append(h('b', '', r.target), h('span', 'badge ' + (r.status === 'approved' ? 'b2' : 'b1'), r.status === 'approved' ? ' community-approved' : ' unverified'), h('p', 'muted', r.description.slice(0, 160))); l.append(d); }); if (!l.children.length) l.append(h('p', 'muted', 'No reports yet.')); }
$('#rsend').onclick = e => busy(e.target, async () => { const r = await api('/reports', 'POST', { target: $('#rt').value, description: $('#rd').value }); toast(r.note); $('#rt').value = $('#rd').value = ''; reports(); });
[['Upfront fees', 'Real employers never charge for registration, training or security deposits.'], ['Asks for OTP, password or bank details', 'These are never needed to apply.'], ['Hiring only on WhatsApp or Telegram', 'Legitimate recruiters use official email and company sites.'],
 ['Free email recruiters', 'Mail from gmail or yahoo addresses instead of the company domain.'], ['Guaranteed job or huge pay', 'Offers that sound too good to be true usually are.'], ['Pressure to act now', 'Scammers rush you so you skip checking.']]
  .forEach(([t, d]) => { const c = h('div', 'card hover'); c.append(h('h3', '', '⚑ ' + t), h('p', 'muted', d)); $('#wgrid').append(c); });
fetch('/data/team.json').then(r => r.json()).then(t => t.forEach((m, i) => { const d = h('div'); d.append(h('b', '', `${i + 1}. ${m.name}`), h('div', 'muted', m.roll)); $('#team').append(d); }));
api('/alerts').then(a => { if (a.length) { const b = h('div', 'banner'); b.append(h('span', '', '⚠ Community warning (unverified report): ' + a[0].target)); const x = h('button', 'btn ghost sm', 'Dismiss'); x.onclick = () => b.remove(); b.append(x); $('#banner').append(b); } });
load();
