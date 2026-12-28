-- Single bakery. No Data API grants or public access.
create table bakery.owner_jobs (
    ticket uuid primary key,
    owner_id uuid not null,
    kind text not null check (kind in ('invoice','dub')),
    provider_id text not null check (length(provider_id) between 1 and 256),
    target text,
    created_at timestamptz not null default now(),
    expires_at timestamptz not null default now() + interval '24 hours',
    check ((kind = 'dub') = (target is not null))
);
create index owner_jobs_expiry on bakery.owner_jobs(expires_at);
alter table bakery.owner_jobs enable row level security;
revoke all on bakery.owner_jobs from public;

create table bakery.owner_limits (
    owner_id uuid not null,
    category text not null,
    window_start timestamptz not null,
    calls int not null check (calls > 0),
    primary key (owner_id, category)
);
alter table bakery.owner_limits enable row level security;
revoke all on bakery.owner_limits from public;
