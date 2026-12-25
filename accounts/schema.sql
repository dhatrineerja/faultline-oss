-- Accounts database (Supabase). Not live yet: see docs/design/accounts-plan.md.
-- Sign-in itself is Supabase's auth.users table. Deleting that row deletes everything below.

create table public.profiles (
    user_id uuid primary key references auth.users (id) on delete cascade,
    emails_on boolean not null default true,
    -- lets the link in an email switch emails off without signing in
    unsubscribe_token uuid not null unique default gen_random_uuid(),
    last_sent_on date,
    created_at timestamptz not null default now()
);

create table public.watches (
    user_id uuid not null references auth.users (id) on delete cascade,
    package text not null check (package ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$'),
    created_at timestamptz not null default now(),
    primary key (user_id, package)
);

alter table public.profiles enable row level security;
alter table public.watches enable row level security;

-- Supabase no longer grants access by default. Signed-in people get only what the page needs;
-- people who are not signed in get nothing.
revoke all on public.profiles, public.watches from anon, authenticated;
grant select (user_id, emails_on), update (emails_on) on public.profiles to authenticated;
grant select, insert, delete on public.watches to authenticated;
grant select, update on public.profiles to service_role;
grant select on public.watches to service_role;

create policy "read own profile" on public.profiles
    for select to authenticated using ((select auth.uid()) = user_id);
create policy "change own profile" on public.profiles
    for update to authenticated using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
create policy "read own watches" on public.watches
    for select to authenticated using ((select auth.uid()) = user_id);
create policy "add own watches" on public.watches
    for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "remove own watches" on public.watches
    for delete to authenticated using ((select auth.uid()) = user_id);

-- A profile is made when someone signs up.
create function public.make_profile() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
    insert into public.profiles (user_id) values (new.id);
    return new;
end $$;
create trigger on_sign_up after insert on auth.users
    for each row execute function public.make_profile();

-- At most 500 packages each, so one account cannot fill the free database. The lock stops two
-- requests at the same moment from both passing the check.
create function public.limit_watches() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
    perform 1 from public.profiles where user_id = new.user_id for update;
    if (select count(*) from public.watches where user_id = new.user_id) >= 500 then
        raise exception 'A watch list can hold 500 packages.';
    end if;
    return new;
end $$;
create trigger watch_limit before insert on public.watches
    for each row execute function public.limit_watches();

-- The two things a person can do that touch more than their own rows.
create function public.unsubscribe(token uuid) returns void
language sql security definer set search_path = '' as $$
    update public.profiles set emails_on = false where unsubscribe_token = token;
$$;
create function public.delete_my_account() returns void
language sql security definer set search_path = '' as $$
    delete from auth.users where id = (select auth.uid());
$$;

revoke execute on function public.make_profile(), public.limit_watches() from public, anon, authenticated;
revoke execute on function public.unsubscribe(uuid), public.delete_my_account() from public, anon, authenticated;
grant execute on function public.unsubscribe(uuid) to anon, authenticated;
grant execute on function public.delete_my_account() to authenticated;
