begin;

create extension if not exists pgcrypto;

-- 1. PROFILES TABLE

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text,
  display_name text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 2. PLAYBOOKS TABLE

create table if not exists public.playbooks (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete cascade,
  name text not null,
  version text not null,
  is_shared boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (user_id is not null or is_shared)
);

-- 3. PLAYBOOK RULES TABLE

create table if not exists public.playbook_rules (
  id uuid primary key default gen_random_uuid(),
  playbook_id uuid not null references public.playbooks(id) on delete cascade,
  rule_id text not null,
  category text not null,
  description text not null,
  operator text not null,
  threshold text,
  severity text not null check (severity in ('high', 'medium', 'low')),
  explanation text not null,
  created_at timestamptz not null default now(),
  unique (playbook_id, rule_id)
);

-- 4. CONTRACTS TABLE

create table if not exists public.contracts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null check (length(title) between 1 and 240),
  source_filename text,
  original_text text not null check (length(original_text) <= 200000),
  status text not null default 'uploaded'
    check (status in ('uploaded', 'analyzing', 'completed', 'failed')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 5. ANALYSIS RUNS TABLE

create table if not exists public.analysis_runs (
  id uuid primary key default gen_random_uuid(),
  contract_id uuid not null references public.contracts(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  playbook_id uuid references public.playbooks(id) on delete set null,
  playbook_version text not null,
  status text not null default 'pending'
    check (status in ('pending', 'running', 'completed', 'failed')),
  provider text not null,
  stage_progress jsonb not null default '[]'::jsonb,
  error_message text,
  created_at timestamptz not null default now(),
  completed_at timestamptz,
  unique (id, contract_id, user_id)
);

-- 6. CLAUSES TABLE

create table if not exists public.clauses (
  id uuid primary key default gen_random_uuid(),
  analysis_run_id uuid not null references public.analysis_runs(id) on delete cascade,
  contract_id uuid not null references public.contracts(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  clause_id text not null,
  position integer not null check (position >= 0),
  category text not null,
  original_text text not null,
  created_at timestamptz not null default now(),
  unique (analysis_run_id, clause_id),
  unique (analysis_run_id, contract_id, user_id, clause_id)
);

-- 7. FINDINGS TABLE

create table if not exists public.findings (
  id uuid primary key default gen_random_uuid(),
  analysis_run_id uuid not null,
  contract_id uuid not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  clause_id text,
  finding_id text not null,
  category text not null,
  original_clause text not null default '',
  evidence text not null default '',
  rule_id text not null,
  status text not null
    check (
      status in (
        'compliant',
        'violation',
        'uncertain',
        'not_applicable',
        'insufficient'
      )
    ),
  severity text not null
    check (severity in ('high', 'medium', 'low')),
  explanation text not null,
  replacement text not null default '',
  confidence integer not null
    check (confidence between 0 and 100),
  confidence_explanation text not null,
  human_review_required boolean not null default false,
  human_review_reason text not null default '',
  created_at timestamptz not null default now(),

  unique (analysis_run_id, finding_id),

  foreign key (analysis_run_id, contract_id, user_id)
    references public.analysis_runs(id, contract_id, user_id)
    on delete cascade,

  foreign key (analysis_run_id, contract_id, user_id, clause_id)
    references public.clauses(
      analysis_run_id,
      contract_id,
      user_id,
      clause_id
    )
);

-- 8. REVIEW DECISIONS TABLE

create table if not exists public.review_decisions (
  id uuid primary key default gen_random_uuid(),
  finding_id uuid not null unique
    references public.findings(id) on delete cascade,
  user_id uuid not null
    references auth.users(id) on delete cascade,
  decision text not null
    check (decision in ('accepted', 'rejected', 'escalated', 'pending')),
  replacement text not null default '',
  reviewer_comment text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 9. AUDIT LOGS TABLE

create table if not exists public.audit_logs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null
    references auth.users(id) on delete cascade,
  contract_id uuid
    references public.contracts(id) on delete set null,
  action text not null,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

-- 10. DATABASE INDEXES

create index if not exists contracts_user_created_idx
  on public.contracts (user_id, created_at desc);

create index if not exists analyses_contract_created_idx
  on public.analysis_runs (contract_id, created_at desc);

create index if not exists clauses_user_contract_idx
  on public.clauses (user_id, contract_id);

create index if not exists findings_user_status_idx
  on public.findings (user_id, status, human_review_required);

create index if not exists audit_logs_user_created_idx
  on public.audit_logs (user_id, created_at desc);

create unique index if not exists shared_playbook_version_unique
  on public.playbooks (name, version)
  where is_shared and user_id is null;

-- 11. AUTOMATIC TIMESTAMP FUNCTION

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- 12. AUTOMATIC USER PROFILE CREATION

create or replace function public.create_profile_for_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, email)
  values (new.id, new.email)
  on conflict (id)
  do update set email = excluded.email;

  return new;
end;
$$;

-- 13. DATABASE TRIGGERS

drop trigger if exists auth_user_profile on auth.users;

create trigger auth_user_profile
  after insert or update of email on auth.users
  for each row
  execute function public.create_profile_for_new_user();

drop trigger if exists profiles_updated_at on public.profiles;

create trigger profiles_updated_at
  before update on public.profiles
  for each row
  execute function public.set_updated_at();

drop trigger if exists playbooks_updated_at on public.playbooks;

create trigger playbooks_updated_at
  before update on public.playbooks
  for each row
  execute function public.set_updated_at();

drop trigger if exists contracts_updated_at on public.contracts;

create trigger contracts_updated_at
  before update on public.contracts
  for each row
  execute function public.set_updated_at();

drop trigger if exists review_decisions_updated_at
  on public.review_decisions;

create trigger review_decisions_updated_at
  before update on public.review_decisions
  for each row
  execute function public.set_updated_at();

-- 14. ENABLE ROW LEVEL SECURITY

alter table public.profiles enable row level security;
alter table public.playbooks enable row level security;
alter table public.playbook_rules enable row level security;
alter table public.contracts enable row level security;
alter table public.analysis_runs enable row level security;
alter table public.clauses enable row level security;
alter table public.findings enable row level security;
alter table public.review_decisions enable row level security;
alter table public.audit_logs enable row level security;

-- 15. PROFILE SECURITY POLICIES

drop policy if exists "profiles_select_own" on public.profiles;

create policy "profiles_select_own"
on public.profiles
for select to authenticated
using (id = (select auth.uid()));

drop policy if exists "profiles_insert_own" on public.profiles;

create policy "profiles_insert_own"
on public.profiles
for insert to authenticated
with check (id = (select auth.uid()));

drop policy if exists "profiles_update_own" on public.profiles;

create policy "profiles_update_own"
on public.profiles
for update to authenticated
using (id = (select auth.uid()))
with check (id = (select auth.uid()));

-- 16. PLAYBOOK SECURITY POLICIES

drop policy if exists "playbooks_read_shared_or_owned"
on public.playbooks;

create policy "playbooks_read_shared_or_owned"
on public.playbooks
for select to authenticated
using (
  is_shared or user_id = (select auth.uid())
);

drop policy if exists "playbooks_insert_own"
on public.playbooks;

create policy "playbooks_insert_own"
on public.playbooks
for insert to authenticated
with check (
  user_id = (select auth.uid()) and not is_shared
);

drop policy if exists "playbooks_update_own"
on public.playbooks;

create policy "playbooks_update_own"
on public.playbooks
for update to authenticated
using (
  user_id = (select auth.uid()) and not is_shared
)
with check (
  user_id = (select auth.uid()) and not is_shared
);

drop policy if exists "playbooks_delete_own"
on public.playbooks;

create policy "playbooks_delete_own"
on public.playbooks
for delete to authenticated
using (
  user_id = (select auth.uid()) and not is_shared
);

-- 17. PLAYBOOK RULES SECURITY

drop policy if exists "rules_read_shared_or_owned"
on public.playbook_rules;

create policy "rules_read_shared_or_owned"
on public.playbook_rules
for select to authenticated
using (
  exists (
    select 1
    from public.playbooks p
    where p.id = playbook_rules.playbook_id
    and (
      p.is_shared
      or p.user_id = (select auth.uid())
    )
  )
);

drop policy if exists "rules_write_owned"
on public.playbook_rules;

create policy "rules_write_owned"
on public.playbook_rules
for all to authenticated
using (
  exists (
    select 1
    from public.playbooks p
    where p.id = playbook_rules.playbook_id
    and p.user_id = (select auth.uid())
    and not p.is_shared
  )
)
with check (
  exists (
    select 1
    from public.playbooks p
    where p.id = playbook_rules.playbook_id
    and p.user_id = (select auth.uid())
    and not p.is_shared
  )
);

-- 18. CONTRACT SECURITY

drop policy if exists "contracts_user_scope"
on public.contracts;

create policy "contracts_user_scope"
on public.contracts
for all to authenticated
using (user_id = (select auth.uid()))
with check (user_id = (select auth.uid()));

-- 19. ANALYSIS RUN SECURITY

drop policy if exists "analysis_runs_user_scope"
on public.analysis_runs;

create policy "analysis_runs_user_scope"
on public.analysis_runs
for all to authenticated
using (
  user_id = (select auth.uid())
  and exists (
    select 1
    from public.contracts c
    where c.id = analysis_runs.contract_id
    and c.user_id = (select auth.uid())
  )
)
with check (
  user_id = (select auth.uid())
  and exists (
    select 1
    from public.contracts c
    where c.id = analysis_runs.contract_id
    and c.user_id = (select auth.uid())
  )
);

-- 20. CLAUSES SECURITY

drop policy if exists "clauses_user_scope"
on public.clauses;

create policy "clauses_user_scope"
on public.clauses
for all to authenticated
using (
  user_id = (select auth.uid())
  and exists (
    select 1
    from public.analysis_runs a
    join public.contracts c
      on c.id = a.contract_id
    where a.id = clauses.analysis_run_id
    and a.user_id = (select auth.uid())
    and c.id = clauses.contract_id
    and c.user_id = (select auth.uid())
  )
)
with check (
  user_id = (select auth.uid())
  and exists (
    select 1
    from public.analysis_runs a
    join public.contracts c
      on c.id = a.contract_id
    where a.id = clauses.analysis_run_id
    and a.user_id = (select auth.uid())
    and c.id = clauses.contract_id
    and c.user_id = (select auth.uid())
  )
);

-- 21. FINDINGS SECURITY

drop policy if exists "findings_user_scope"
on public.findings;

create policy "findings_user_scope"
on public.findings
for all to authenticated
using (
  user_id = (select auth.uid())
  and exists (
    select 1
    from public.analysis_runs a
    join public.contracts c
      on c.id = a.contract_id
    where a.id = findings.analysis_run_id
    and a.user_id = (select auth.uid())
    and c.id = findings.contract_id
    and c.user_id = (select auth.uid())
  )
)
with check (
  user_id = (select auth.uid())
  and exists (
    select 1
    from public.analysis_runs a
    join public.contracts c
      on c.id = a.contract_id
    where a.id = findings.analysis_run_id
    and a.user_id = (select auth.uid())
    and c.id = findings.contract_id
    and c.user_id = (select auth.uid())
  )
);

-- 22. REVIEW DECISIONS SECURITY (UUID ERROR FIX)

drop policy if exists "review_decisions_user_scope"
on public.review_decisions;

create policy "review_decisions_user_scope"
on public.review_decisions
for all to authenticated
using (
  user_id = (select auth.uid())
  and exists (
    select 1
    from public.findings f
    where f.id = review_decisions.finding_id
    and f.user_id = (select auth.uid())
  )
)
with check (
  user_id = (select auth.uid())
  and exists (
    select 1
    from public.findings f
    where f.id = review_decisions.finding_id
    and f.user_id = (select auth.uid())
  )
);

-- 23. AUDIT LOG SECURITY

drop policy if exists "audit_logs_select_own"
on public.audit_logs;

create policy "audit_logs_select_own"
on public.audit_logs
for select to authenticated
using (
  user_id = (select auth.uid())
  and (
    contract_id is null
    or exists (
      select 1
      from public.contracts c
      where c.id = audit_logs.contract_id
      and c.user_id = (select auth.uid())
    )
  )
);

drop policy if exists "audit_logs_insert_own"
on public.audit_logs;

create policy "audit_logs_insert_own"
on public.audit_logs
for insert to authenticated
with check (
  user_id = (select auth.uid())
  and (
    contract_id is null
    or exists (
      select 1
      from public.contracts c
      where c.id = audit_logs.contract_id
      and c.user_id = (select auth.uid())
    )
  )
);

-- 24. INSERT DEFAULT SHARED PLAYBOOK

insert into public.playbooks (
  name,
  version,
  is_shared
)
values (
  'ClauseGuard standard',
  '1.0',
  true
)
on conflict do nothing;

-- 25. INSERT SEVEN CONTRACT VALIDATION RULES

insert into public.playbook_rules (
  playbook_id,
  rule_id,
  category,
  description,
  operator,
  threshold,
  severity,
  explanation
)

select
  p.id,
  r.rule_id,
  r.category,
  r.description,
  r.operator,
  r.threshold,
  r.severity,
  r.explanation

from public.playbooks p

cross join (
  values

  (
    'LIA',
    'Liability',
    'Cap at most 12 months of fees',
    'less_than_or_equal',
    '12 months',
    'high',
    'A separate assignment note describes a 12-month minimum; shorter caps require human review.'
  ),

  (
    'TER',
    'Termination',
    'At least 30 days'' written notice',
    'greater_than_or_equal',
    '30 days',
    'medium',
    'Termination for convenience requires at least 30 days'' written notice.'
  ),

  (
    'REN',
    'Auto-renewal',
    'At least 30 days'' notice, no penalty',
    'greater_than_or_equal',
    '30 days',
    'medium',
    'Renewal notice should be at least 30 days and without a penalty.'
  ),

  (
    'DAT',
    'Data ownership',
    'Data stays with Zycus or its customer',
    'ownership',
    null,
    'high',
    'Data processed under the agreement should remain owned by Zycus or its customer.'
  ),

  (
    'IND',
    'Indemnification',
    'Mutual, not one-sided',
    'mutual',
    null,
    'high',
    'Indemnification obligations should be mutual rather than one-sided.'
  ),

  (
    'PAY',
    'Payment',
    'Net 30 or longer',
    'greater_than_or_equal',
    '30 days',
    'medium',
    'Payment is due no earlier than 30 days after a valid invoice.'
  ),

  (
    'LAW',
    'Governing law',
    'Neutral or Zycus-favorable',
    'human_interpretation',
    null,
    'medium',
    'Governing law requires human interpretation against the approved jurisdiction list.'
  )

) as r(
  rule_id,
  category,
  description,
  operator,
  threshold,
  severity,
  explanation
)

where p.is_shared
and p.name = 'ClauseGuard standard'
and p.version = '1.0'

on conflict (playbook_id, rule_id) do nothing;

commit;