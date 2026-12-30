"""JobShield AI backend (FastAPI). Run: python app.py"""
import os, re, time, socket, ipaddress
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse, urljoin
import httpx, joblib, uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, Header, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from scipy.sparse import hstack
from ml.features import extra, clean, SIGNALS

load_dotenv(Path(__file__).parent / ".env")
URL = os.getenv("SUPABASE_URL", "").rstrip("/"); ANON = os.getenv("SUPABASE_ANON_KEY", ""); SVC = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", ""); TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", ""); TELEGRAM_GROUP_ID = os.getenv("TELEGRAM_GROUP_ID", "")
app = FastAPI(docs_url=None, redoc_url=None)
try: MODEL = joblib.load(Path(__file__).parent / "ml" / "model.joblib")
except Exception: MODEL = None

# ---------- security: headers + simple rate limit ----------
HITS = defaultdict(list)
@app.middleware("http")
async def guard(req: Request, nxt):
    if req.url.path.startswith("/api"):
        ip = req.client.host if req.client else "x"; now = time.time()
        HITS[ip] = [t for t in HITS[ip] if now - t < 60]
        if len(HITS[ip]) >= 120: return JSONResponse({"error": "Too many requests"}, 429)
        HITS[ip].append(now)
    r = await nxt(req)
    r.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline'; connect-src 'self' https://cdn.jsdelivr.net https://*.supabase.co wss://*.supabase.co; img-src 'self' data:"
    r.headers["X-Content-Type-Options"] = "nosniff"; r.headers["X-Frame-Options"] = "DENY"; r.headers["Referrer-Policy"] = "same-origin"
    return r

# ---------- supabase helpers (service key only on the server) ----------
def db(method, table, params=None, body=None):
    h = {"apikey": SVC, "Content-Type": "application/json", "Prefer": "return=minimal"}
    r = httpx.request(method, f"{URL}/rest/v1/{table}", headers=h, params=params, json=body, timeout=10)
    if r.status_code >= 400: raise HTTPException(500, "Database error")
    return r.json() if r.text else None
def get_user(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "): raise HTTPException(401, "Not signed in")
    r = httpx.get(f"{URL}/auth/v1/user", headers={"apikey": ANON, "Authorization": authorization}, timeout=10)
    if r.status_code != 200: raise HTTPException(401, "Session expired")
    u = r.json(); uid = u["id"]
    p = db("GET", "profiles", {"id": f"eq.{uid}", "select": "full_name,status"})
    ro = db("GET", "user_roles", {"user_id": f"eq.{uid}", "select": "role"})
    if not p or p[0]["status"] != "active": raise HTTPException(403, "Account is not active")
    return {"id": uid, "email": u.get("email"), "name": p[0]["full_name"] or u.get("email", ""), "role": ro[0]["role"] if ro else "user"}
def get_admin(u=Depends(get_user)):
    if u["role"] != "admin": raise HTTPException(403, "Admin only")
    return u
def log(admin_id, action, target, meta=None): db("POST", "admin_logs", body={"admin_id": admin_id, "action": action, "target": str(target), "meta": meta or {}})

def telegram_notify(title, **details):
    targets = list(dict.fromkeys(t for t in (TELEGRAM_CHAT_ID, TELEGRAM_GROUP_ID) if t))
    if not TELEGRAM_BOT_TOKEN or not targets: return False
    lines = [title]
    for key, value in details.items():
        value = re.sub(r"[\r\n]+", " ", str(value or "")).strip()[:300]
        if value: lines.append(f"{key}: {value}")
    sent = False
    for chat in targets:
        try:
            r = httpx.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                           json={"chat_id": chat, "text": "\n".join(lines)}, timeout=5)
            if not r.is_success: print("TELEGRAM ERROR:", chat, r.text[:200])
            sent = sent or (r.is_success and bool(r.json().get("ok")))
        except Exception as ex:
            print("TELEGRAM ERROR:", chat, ex)
    return sent

# ---------- scoring ----------
RULES = [(r"(registration|processing|security|training|refundable)\s+(fee|deposit)|pay\s+(rs|inr|₹|\$)", 30, "Asks for a fee or deposit"),
 (r"guaranteed\s+(job|placement|selection)|100% (job|placement)", 20, "Guaranteed job claim"),
 (r"(aadhaar|aadhar|pan card|bank account|otp|cvv|password|passport)", 22, "Asks for sensitive personal data"),
 (r"(urgent|immediately|limited (seats|slots)|apply today|hurry)", 10, "Pressure to act quickly"),
 (r"(whatsapp|telegram)\b", 14, "Hiring through WhatsApp/Telegram"),
 (r"(earn|income).{0,20}(per (day|week)|daily)|lakhs? per month", 12, "Unrealistic earnings promise"),
 (r"(gmail|yahoo|outlook|hotmail)\.com", 10, "Recruiter uses a free email address")]
GOOD = [(r"https://", "Uses an HTTPS link"), (r"(interview|technical round|hr round)", "Mentions an interview process"), (r"(responsibilit|qualification|skills)", "Has clear role requirements")]
def level(s): return "Low Risk" if s <= 30 else "Moderate Risk" if s <= 60 else "High Risk" if s <= 80 else "Critical Risk"
def rules(text, salary=0, exp=0):
    t = text.lower(); s = 0; bad = []; good = [m for p, m in GOOD if re.search(p, t)]
    for p, w, m in RULES:
        if re.search(p, t): s += w; bad.append(m)
    if salary > 300000 and exp < 1: s += 15; bad.append("Very high salary for a fresher")
    return max(0, min(100, s - min(len(good) * 3, 9))), bad, good
def ml_predict(text):
    if not MODEL: return None
    t = clean(text); X = hstack([MODEL["tfidf"].transform([t]), extra([t])], format="csr")
    p = float(MODEL["clf"].predict_proba(X)[0][1]); v = X.toarray()[0] * MODEL["clf"].coef_[0]
    names = list(MODEL["tfidf"].get_feature_names_out()) + list(SIGNALS.keys())
    top = [names[i] for i in v.argsort()[::-1][:5] if v[i] > 0]
    return {"p": p, "top": top, "version": MODEL["version"]}
VERIFY = ["Open the company's official careers page yourself.", "Confirm the recruiter by email or phone from the official website.",
          "Never pay fees or share OTP, Aadhaar, CVV, password or bank details.", "Ask for an offer letter and verify the interview process."]
def hybrid(text, salary=0, exp=0):
    rs, bad, good = rules(text, salary, exp); m = ml_predict(text); mp = round(m["p"] * 100) if m else None
    score = round(0.5 * rs + 0.5 * mp) if m else rs
    if rs >= 60: score = max(score, 60)
    fake = (m["p"] >= 0.5) if m else score >= 50
    return {"score": score, "level": level(score), "verdict": "Likely fake" if fake else "Likely genuine", "rule_score": rs, "ml_score": mp,
            "ml_available": bool(m), "model_version": m["version"] if m else None, "flags": bad, "positives": good,
            "top_signals": m["top"] if m else [], "verify": VERIFY, "disclaimer": "An estimate, not proof. Always verify independently."}
def num(v):
    try: return float(v or 0)
    except ValueError: return 0

# ---------- routes ----------
@app.get("/api/config")
def config():
    if not URL or not ANON:
        raise HTTPException(500, "Supabase environment variables are missing")
    return {"url": URL, "anonKey": ANON}

@app.get("/api/health")
def health(): return {"ok": True, "ml_loaded": bool(MODEL)}
@app.get("/api/me")
def me(u=Depends(get_user)): return u

@app.post("/api/telegram/event")
def telegram_event(b: dict, u=Depends(get_user)):
    if b.get("event") != "login": raise HTTPException(400, "Unsupported notification event")
    telegram_notify("User logged in", name=u["name"], email=u.get("email"))
    return {"ok": True}

@app.post("/api/telegram/registration")
def telegram_registration(b: dict):
    uid = str(b.get("user_id") or "")
    if not re.fullmatch(r"[0-9a-f-]{36}", uid) or not URL or not SVC: return {"ok": False}
    if not TELEGRAM_BOT_TOKEN or not (TELEGRAM_CHAT_ID or TELEGRAM_GROUP_ID): return {"ok": False}
    try:
        r = httpx.get(f"{URL}/auth/v1/admin/users/{uid}", headers={"apikey": SVC, "Authorization": f"Bearer {SVC}"}, timeout=10)
        if r.status_code != 200: return {"ok": False}
        user = r.json(); created_at = datetime.fromisoformat(user["created_at"].replace("Z", "+00:00"))
        age = datetime.now(timezone.utc) - created_at
        if age > timedelta(days=1) or age < -timedelta(minutes=5): return {"ok": False}
        if db("GET", "admin_logs", {"action": "eq.telegram_registration_notice", "target": f"eq.{uid}", "select": "id", "limit": "1"}):
            return {"ok": True, "already_notified": True}
        metadata = user.get("user_metadata") or {}
        sent = telegram_notify("New user registered", name=metadata.get("full_name"), email=user.get("email"))
        if sent:
            db("POST", "admin_logs", body={"action": "telegram_registration_notice", "target": uid, "meta": {"email": user.get("email")}})
        return {"ok": sent}
    except Exception:
        return {"ok": False}

def community_matches(text):
    rows = db("GET", "community_reports", {"status": "eq.approved", "select": "target", "limit": "200"}) or []
    return [r["target"] for r in rows if len(r["target"]) > 3 and r["target"].lower() in text.lower()]

@app.post("/api/check-job")
def check_job(b: dict, u=Depends(get_user)):
    f = {k: str(b.get(k) or "")[:15000] for k in ("role", "company", "description", "salary", "experience", "url", "email")}
    if len(f["description"]) < 20: raise HTTPException(400, "Paste the job description (at least 20 characters).")
    text = " ".join([f["role"], f["company"], f["description"], f["url"], f["email"]])
    r = hybrid(text, num(f["salary"]), num(f["experience"]))
    hits = community_matches(text)
    if hits: r["flags"].insert(0, "Matches an approved community report (unverified allegation): " + hits[0]); r["score"] = max(r["score"], 61); r["level"] = level(r["score"])
    db("POST", "job_analyses", body={"user_id": u["id"], "job_title": f["role"][:200], "company": f["company"][:200], "score": r["score"], "level": r["level"],
        "ml_probability": r["ml_score"], "model_version": r["model_version"], "result": r})
    return r

def public_host(host):
    for fam, *_, addr in socket.getaddrinfo(host, None):
        ip = ipaddress.ip_address(addr[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast: return False
    return True
JOB_SITES = ("linkedin.com", "naukri.com", "indeed.com", "glassdoor.com", "internshala.com", "foundit.in")
@app.post("/api/scan-url")
def scan_url(b: dict, u=Depends(get_user)):
    raw = str(b.get("url") or "").strip()[:2000]; p = urlparse(raw)
    if p.scheme not in ("http", "https") or not p.hostname: raise HTTPException(400, "Enter a full web address starting with http:// or https://")
    flags = []; s = 0; body = ""
    def add(w, m):
        nonlocal s; s += w; flags.append(m)
    host = p.hostname.lower(); known = host.endswith(JOB_SITES)
    if p.scheme != "https": add(20, "Not using HTTPS")
    if re.fullmatch(r"[\d.]+", host): add(25, "Address is a raw IP, not a company name")
    if "xn--" in host: add(20, "Look-alike (punycode) domain")
    if host.count(".") > 3: add(10, "Unusually many subdomains")
    if re.search(r"\.(xyz|top|click|work|buzz|tk|ml|ga|cf|gq)$", host): add(15, "Low-reputation domain ending")
    url = raw
    try:
        for _ in range(4):
            q = urlparse(url)
            if q.scheme not in ("http", "https") or not public_host(q.hostname): raise ValueError("Blocked address")
            with httpx.stream("GET", url, timeout=6, follow_redirects=False, headers={"User-Agent": "JobShieldScanner/1.0"}) as r:
                if 300 <= r.status_code < 400 and r.headers.get("location"): url = urljoin(url, r.headers["location"]); continue
                for chunk in r.iter_text():
                    body += chunk
                    if len(body) > 200000: break
                break
        else: raise ValueError("Too many redirects")
    except Exception as e: flags.append(f"Page could not be inspected ({str(e)[:60]})")
    if body:
        r2 = hybrid(re.sub(r"<[^>]+>", " ", body)); s += round(r2["score"] * 0.6); flags += r2["flags"]
        if re.search(r"type=[\"']?password", body, re.I) and not known: add(12, "Page asks for a password")
    key = os.getenv("URL_REPUTATION_API_KEY")
    if key:
        try:
            j = httpx.post("https://safebrowsing.googleapis.com/v4/threatMatches:find", params={"key": key}, timeout=5, json={"client": {"clientId": "jobshield", "clientVersion": "1"},
                "threatInfo": {"threatTypes": ["MALWARE", "SOCIAL_ENGINEERING"], "platformTypes": ["ANY_PLATFORM"], "threatEntryTypes": ["URL"], "threatEntries": [{"url": raw}]}}).json()
            if j.get("matches"): add(60, "Flagged by Google Safe Browsing")
        except Exception: pass
    s = min(100, s); res = {"score": s, "level": level(s), "flags": flags, "verify": VERIFY, "disclaimer": "A low-risk result does not guarantee a website is safe."}
    db("POST", "url_scans", body={"user_id": u["id"], "url": raw[:500], "score": s, "level": res["level"], "result": res})
    telegram_notify("Job link scanned", name=u["name"], email=u.get("email"), url=p._replace(query="", fragment="").geturl()[:300], score=f"{s}% ({res['level']})")
    return res

@app.get("/api/history")
def history(u=Depends(get_user)):
    q = {"user_id": f"eq.{u['id']}", "order": "created_at.desc", "limit": "50"}
    a = [{"type": "Job check", "title": x["job_title"] or "Untitled", "source": x["company"], "score": x["score"], "level": x["level"], "date": x["created_at"], "id": x["id"], "table": "job_analyses"}
         for x in db("GET", "job_analyses", {**q, "select": "id,job_title,company,score,level,created_at"})]
    b = [{"type": "Link scan", "title": x["url"], "source": "URL", "score": x["score"], "level": x["level"], "date": x["created_at"], "id": x["id"], "table": "url_scans"}
         for x in db("GET", "url_scans", {**q, "select": "id,url,score,level,created_at"})]
    return sorted(a + b, key=lambda r: r["date"], reverse=True)[:60]
@app.delete("/api/history/{table}/{rid}")
def del_hist(table: str, rid: str, u=Depends(get_user)):
    if table not in ("job_analyses", "url_scans") or not re.fullmatch(r"[0-9a-f-]{36}", rid): raise HTTPException(400, "Bad request")
    db("DELETE", table, {"id": f"eq.{rid}", "user_id": f"eq.{u['id']}"}); return {"ok": True}

@app.post("/api/reports")
def add_report(b: dict, u=Depends(get_user)):
    t, d = str(b.get("target") or "").strip()[:300], str(b.get("description") or "").strip()[:3000]
    if len(t) < 3 or len(d) < 10: raise HTTPException(400, "Add the company or link and describe what happened.")
    db("POST", "community_reports", body={"user_id": u["id"], "target": t, "description": d})
    telegram_notify("Community report submitted", name=u["name"], email=u.get("email"), target=t)
    return {"ok": True, "note": "Submitted as an unverified allegation, pending review."}
@app.get("/api/reports")
def reports(u=Depends(get_user)):
    return db("GET", "community_reports", {"or": f"(status.eq.approved,user_id.eq.{u['id']})", "select": "target,description,status,created_at", "order": "created_at.desc", "limit": "50"})
@app.get("/api/alerts")
def alerts(u=Depends(get_user)): return db("GET", "community_reports", {"status": "eq.approved", "select": "target", "order": "created_at.desc", "limit": "3"})

# ---------- admin ----------
@app.get("/api/admin/stats")
def stats(a=Depends(get_admin)):
    def c(t, f=None):
        r = httpx.get(f"{URL}/rest/v1/{t}", params={"select": "id", **(f or {})}, headers={"apikey": SVC, "Prefer": "count=exact", "Range": "0-0"}, timeout=10)
        return int(r.headers.get("content-range", "0/0").split("/")[-1] or 0)
    return {"Users": c("profiles"), "Active": c("profiles", {"status": "eq.active"}), "Suspended": c("profiles", {"status": "eq.suspended"}), "Job analyses": c("job_analyses"),
            "Safe": c("job_analyses", {"score": "lte.30"}), "Suspicious": c("job_analyses", {"score": "gt.30"}), "URL scans": c("url_scans"), "Reports": c("community_reports")}
@app.get("/api/admin/users")
def users(q: str = "", a=Depends(get_admin)):
    p = {"select": "id,full_name,email,mobile_number,status,created_at", "order": "created_at.desc", "limit": "200"}
    q = re.sub(r"[^\w@.\- ]", "", q)[:60]
    rows = db("GET", "profiles", p)
    roles = {r["user_id"]: r["role"] for r in db("GET", "user_roles", {"select": "user_id,role"})}
    auth_users = {}
    try:
        ar = httpx.get(f"{URL}/auth/v1/admin/users", headers={"apikey": SVC, "Authorization": f"Bearer {SVC}"}, params={"per_page": "200"}, timeout=10)
        if ar.status_code == 200:
            auth_users = {u["id"]: u for u in ar.json().get("users", [])}
    except Exception:
        pass
    result = []
    for r in rows:
        au = auth_users.get(r["id"])
        metadata = (au or {}).get("user_metadata") or (au or {}).get("raw_user_meta_data") or {}
        mobile = r.get("mobile_number") or metadata.get("mobile_number") or metadata.get("phone") or ""
        result.append({**r, "mobile_number": mobile, "role": roles.get(r["id"], "user")})
    if q:
        ql = q.lower()
        result = [r for r in result if ql in (r["full_name"] or "").lower() or ql in (r["email"] or "").lower() or ql in (r["mobile_number"] or "").lower()]
    return result
@app.patch("/api/admin/users/{uid}")
def set_user(uid: str, b: dict, a=Depends(get_admin)):
    if uid == a["id"] or not re.fullmatch(r"[0-9a-f-]{36}", uid): raise HTTPException(400, "Not allowed")
    if b.get("status") in ("active", "suspended"): db("PATCH", "profiles", {"id": f"eq.{uid}"}, {"status": b["status"]}); log(a["id"], "set_status", uid, b)
    if b.get("role") in ("user", "admin"): db("PATCH", "user_roles", {"user_id": f"eq.{uid}"}, {"role": b["role"]}); log(a["id"], "set_role", uid, b)
    return {"ok": True}
@app.get("/api/admin/reports")
def a_reports(a=Depends(get_admin)): return db("GET", "community_reports", {"select": "id,target,description,status,created_at", "order": "created_at.desc", "limit": "100"})
@app.patch("/api/admin/reports/{rid}")
def moderate(rid: str, b: dict, a=Depends(get_admin)):
    if b.get("status") not in ("approved", "rejected", "pending") or not re.fullmatch(r"[0-9a-f-]{36}", rid): raise HTTPException(400, "Bad request")
    previous = db("GET", "community_reports", {"id": f"eq.{rid}", "select": "target,status", "limit": "1"}) or []
    db("PATCH", "community_reports", {"id": f"eq.{rid}"}, {"status": b["status"]}); log(a["id"], "moderate_report", rid, b)
    if b["status"] == "approved" and previous and previous[0]["status"] != "approved":
        telegram_notify("Community job report approved", admin=a["name"], target=previous[0]["target"])
    return {"ok": True}
@app.get("/api/admin/logs")
def logs(a=Depends(get_admin)): return db("GET", "admin_logs", {"select": "action,target,created_at", "order": "created_at.desc", "limit": "100"})

PUB = Path(__file__).parent / "public"
if PUB.exists():  # on Vercel the CDN serves public/ itself
    app.mount("/", StaticFiles(directory=PUB, html=True), name="site")
if __name__ == "__main__": uvicorn.run("app:app", host="0.0.0.0", port=int(os.getenv("PORT", 3000)))
