import { sb, api, $, $$, logo } from './app.js';
logo($('#logo'), true); let mode = 'login';
const say = (t, ok) => { $('#msg').textContent = t; $('#msg').className = ok ? 'okc' : 'err'; };
if (new URLSearchParams(location.search).get('msg') === 'expired') say('Your session expired. Log in again.');
{ const { data } = await sb.auth.getSession(); if (data.session) try { await api('/me'); location.href = '/dashboard.html'; } catch {} }
$$('.tabs button').forEach(b => b.onclick = () => { mode = b.dataset.m; $$('.tabs button').forEach(x => x.classList.toggle('ghost', x !== b));
  $('#name').hidden = mode !== 'register'; $('#mobile').hidden = mode !== 'register'; $('#pwrow').hidden = mode === 'forgot'; $('#sb').hidden = mode !== 'register'; $('#go').textContent = { login: 'Login', register: 'Create account', forgot: 'Send reset link' }[mode]; say(''); });
$('#show').onchange = e => $('#pw').type = e.target.checked ? 'text' : 'password';
$('#pw').oninput = e => { const v = e.target.value, n = [/.{8,}/, /[A-Z]/, /[a-z]/, /\d/, /[^\w\s]/].filter(r => r.test(v)).length, i = $('#sb i'); i.style.width = n * 20 + '%'; i.style.background = n < 3 ? '#fb7185' : n < 5 ? '#f59e0b' : '#22c55e'; };
$('#go').onclick = async () => {
  const email = $('#email').value.trim(), pw = $('#pw').value; if (!/^\S+@\S+\.\S+$/.test(email)) return say('Enter a valid email address.'); $('#go').disabled = true;
  try {
    if (mode === 'forgot') { const { error } = await sb.auth.resetPasswordForEmail(email, { redirectTo: location.origin + '/login.html' }); if (error) throw error; say('If the account exists, a reset link is on its way.', 1); }
    else if (mode === 'register') { if (pw.length < 8) throw new Error('Use at least 8 characters.');
      const { data, error } = await sb.auth.signUp({ email, password: pw, options: { data: { full_name: $('#name').value.trim().slice(0, 100), mobile_number: $('#mobile').value.trim().slice(0, 30) } } }); if (error) throw error;
      if (data.user?.id) await fetch('/api/telegram/registration', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ user_id: data.user.id }) }).catch(() => {});
      if (data.session) location.href = '/dashboard.html'; else say('Account created. Confirm your email, then log in.', 1); }
    else { const { error } = await sb.auth.signInWithPassword({ email, password: pw }); if (error) throw error; await api('/me'); await api('/telegram/event', 'POST', { event: 'login' }).catch(() => {}); location.href = '/dashboard.html'; }
  } catch (e) { say(e.message); } $('#go').disabled = false; };
// Hidden admin entry: a 3-second press ONLY opens the modal. The backend decides who is an admin.
let t; const start = e => { e.preventDefault(); t = setTimeout(() => { $('#logo').classList.add('glow'); $('#adm').classList.add('show'); }, 3000); }, stop = () => clearTimeout(t);
const lg = $('#logo'); lg.addEventListener('mousedown', start); lg.addEventListener('touchstart', start, { passive: false }); ['mouseup', 'mouseleave', 'touchend', 'touchcancel'].forEach(v => lg.addEventListener(v, stop));
$('#aclose').onclick = () => $('#adm').classList.remove('show');
$('#ago').onclick = async () => { $('#amsg').textContent = '';
  const { error } = await sb.auth.signInWithPassword({ email: $('#aem').value.trim(), password: $('#apw').value }); if (error) return $('#amsg').textContent = 'Invalid credentials.';
  try { const me = await api('/me'); if (me.role !== 'admin') throw 0; await api('/telegram/event', 'POST', { event: 'login' }).catch(() => {}); location.href = '/admin-dashboard.html'; } catch { await sb.auth.signOut(); $('#amsg').textContent = 'This account is not an administrator.'; } };
