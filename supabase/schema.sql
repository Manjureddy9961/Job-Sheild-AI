-- Run once in Supabase SQL Editor (safe to re-run).
create extension if not exists pgcrypto;
create table if not exists profiles(id uuid primary key references auth.users(id) on delete cascade, full_name text, email text, mobile_number text,
  status text not null default 'active' check (status in ('active','suspended')), created_at timestamptz default now());
alter table profiles add column if not exists mobile_number text;
create table if not exists user_roles(user_id uuid primary key references auth.users(id) on delete cascade, role text not null default 'user' check (role in ('user','admin')));
create table if not exists job_analyses(id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
  job_title text, company text, score int check (score between 0 and 100), level text, ml_probability int, model_version text, result jsonb, created_at timestamptz default now());
create table if not exists url_scans(id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
  url text, score int check (score between 0 and 100), level text, result jsonb, created_at timestamptz default now());
create table if not exists community_reports(id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
  target text not null, description text not null, status text not null default 'pending' check (status in ('pending','approved','rejected')), created_at timestamptz default now());
create table if not exists admin_logs(id uuid primary key default gen_random_uuid(), admin_id uuid references auth.users(id) on delete set null, action text, target text, meta jsonb, created_at timestamptz default now());
create index if not exists ja_user on job_analyses(user_id, created_at desc); create index if not exists us_user on url_scans(user_id, created_at desc);
create or replace function handle_new_user() returns trigger language plpgsql security definer set search_path=public as $$
begin insert into profiles(id,full_name,email,mobile_number) values (new.id, new.raw_user_meta_data->>'full_name', new.email, new.raw_user_meta_data->>'mobile_number'); insert into user_roles(user_id) values (new.id); return new; end $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users for each row execute function handle_new_user();
-- RLS: the app talks to the database through the backend (service key); direct browser access is read-only on own rows.
alter table profiles enable row level security; alter table user_roles enable row level security; alter table job_analyses enable row level security;
alter table url_scans enable row level security; alter table community_reports enable row level security; alter table admin_logs enable row level security;
drop policy if exists p_own on profiles; create policy p_own on profiles for select using (auth.uid()=id);
drop policy if exists r_own on user_roles; create policy r_own on user_roles for select using (auth.uid()=user_id);
drop policy if exists j_own on job_analyses; create policy j_own on job_analyses for select using (auth.uid()=user_id);
drop policy if exists u_own on url_scans; create policy u_own on url_scans for select using (auth.uid()=user_id);
drop policy if exists c_read on community_reports; create policy c_read on community_reports for select using (status='approved' or auth.uid()=user_id);
grant usage on schema public to service_role; grant all on all tables in schema public to service_role;
-- First admin: register on the site, then run:
-- update user_roles set role='admin' where user_id=(select id from auth.users where email='YOUR_EMAIL');
