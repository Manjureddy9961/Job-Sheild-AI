import { sb, $, h, logo, logout, SHIELD } from './app.js';
logo($('#logo'), false); $('#sh').innerHTML = SHIELD;
const T = [['🔎', 'Job verification', 'Review job details and spot common warning signs.', 'Paste a job post and get an ML verdict: likely genuine or likely fake, with reasons.'],
 ['▦', 'Company verification', 'Check company and recruiter information.', 'Compare the company website, email domain and contact details.'],
 ['↗', 'URL scanner', 'Inspect a job link for suspicious signals.', 'We safely open the link and look for look-alike domains and scam wording.'],
 ['✳', 'AI safety chatbot', 'Ask questions about job scams and safe applications.', 'Get quick answers on fees, fake recruiters and safe applying.'],
 ['◷', 'My history', 'Return to previous checks after signing in.', 'Every check is saved privately to your account.'],
 ['▤', 'Resume analyzer ↗', 'Open the separate resume review experience.', 'Opens the resume tool in a new tab.']];
const tl = $('#tl'), panel = $('#panel');
function pick(i) { [...tl.children].forEach((c, k) => c.classList.toggle('on', k === i)); panel.replaceChildren();
  const e = h('div', 'eyebrow', 'Your safety workspace'), n = h('div', 'muted', `0${i + 1} / 06`), t = h('h2', '', T[i][1]), p = h('p', 'muted', T[i][3]), a = h('a', '', 'Continue →'); a.href = '/login.html';
  panel.append(e, n, t, p, a, h('p', 'muted', 'AI results can be incomplete. Confirm important details directly with trusted sources.')); }
T.forEach((x, i) => { const c = h('div', 'card tool hover'); const ic = h('div', 'ico', x[0]); c.append(ic, h('b', '', x[1]), h('p', 'muted', x[2])); c.onclick = () => pick(i); tl.append(c); });
pick(0);
const { data } = await sb.auth.getSession();
if (data.session) { $('#login').textContent = 'Dashboard →'; $('#login').href = '/dashboard.html'; $('#start').href = '/dashboard.html'; $('#out').hidden = false; $('#out').onclick = logout; }
