# JobShield AI (Python + Supabase)
1. `python -m venv .venv` then `.venv\Scripts\Activate.ps1`, then `pip install -r requirements.txt`
2. Supabase: SQL Editor, run `supabase/schema.sql`. Auth > Providers: allow sign-ups; switch off "Confirm email" for testing.
3. `copy .env.example .env` and fill SUPABASE_URL, SUPABASE_ANON_KEY (publishable key), SUPABASE_SERVICE_ROLE_KEY (secret key).
4. Train the model: download `fake_job_postings.csv` (Kaggle "Real / Fake Job Posting Prediction") into `ml/data/`, then `python ml/train.py --data ml/data/fake_job_postings.csv`.
5. Run: `python app.py` and open http://localhost:3000
6. First admin: register on the site, then run in SQL Editor: `update user_roles set role='admin' where user_id=(select id from auth.users where email='YOUR_EMAIL');` Hold the logo for 3 seconds on the login page to open the admin login.
7. Deploy: push to GitHub, import in Vercel (FastAPI/Python detected from app.py), add the 3 env vars, redeploy. Commit `ml/model.joblib` (not the CSV). Check Vercel's current Python size limits.
Without `ml/model.joblib` the app uses rule-based scoring and shows a notice.
