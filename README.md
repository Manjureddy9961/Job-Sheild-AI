# JobShield AI (Python + Supabase)
1. `python -m venv .venv` then `.venv\Scripts\Activate.ps1`, then `pip install -r requirements.txt`
2. Supabase: SQL Editor, run `supabase/schema.sql`. Auth > Providers: allow sign-ups; switch off "Confirm email" for testing.
3. Create `.env` and fill `SUPABASE_URL`, `SUPABASE_ANON_KEY` (publishable key), and `SUPABASE_SERVICE_ROLE_KEY` (secret key). For Telegram alerts, also set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
4. Train the model: download `fake_job_postings.csv` (Kaggle "Real / Fake Job Posting Prediction") into `ml/data/`, then `python ml/train.py --data ml/data/fake_job_postings.csv`.
5. Run: `python app.py` and open http://localhost:3000
6. First admin: register on the site, then run in SQL Editor: `update user_roles set role='admin' where user_id=(select id from auth.users where email='YOUR_EMAIL');` Hold the logo for 3 seconds on the login page to open the admin login.
7. Deploy: push to GitHub, import in Vercel (FastAPI/Python detected from app.py), add the required Supabase env vars and optional Telegram env vars, then redeploy. Commit `ml/model.joblib` (not the CSV). Check Vercel's current Python size limits.
Without `ml/model.joblib` the app uses rule-based scoring and shows a notice.

## Telegram notifications
1. Create a Telegram bot with `@BotFather` and copy its token into `TELEGRAM_BOT_TOKEN` in the server environment. Never put this token in frontend code or commit it.
2. Get the destination chat ID (start the bot and retrieve it with Telegram's `getUpdates`, or add the bot to a group and use that group's chat ID), then set `TELEGRAM_CHAT_ID`.
3. Restart the app locally, or add both variables to the hosting provider and redeploy. Notifications are sent for account registration, successful login, community report submission, admin approval of a report, and each URL scan. If Telegram is unavailable or not configured, the app continues to work without blocking those actions.
4. On registration with email confirmation enabled, Telegram validates the new Supabase account and only notifies once per account (within 24 hours of creation).
