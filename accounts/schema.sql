-- Accounts database (Supabase): sign-in and a watch list that follows the person. No emails.
-- Paste all of this into the SQL editor of a new project, once. See docs/design/accounts-plan.md.
-- Sign-in itself is Supabase's auth.users table. Deleting that row deletes everything below.

create table public.watches (
    user_id uuid not null references auth.users (id) on delete cascade,
    package text not null check (package ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$'),
    created_at timestamptz not null default now(),
    primary key (user_id, package)
);
alter table public.watches enable row level security;

-- Signed-in people get only what the page needs; people who are not signed in get nothing.
revoke all on public.watches from anon, authenticated;
grant select, insert, delete on public.watches to authenticated;

create policy "read own watches" on public.watches
    for select to authenticated using ((select auth.uid()) = user_id);
create policy "add own watches" on public.watches
    for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "remove own watches" on public.watches
    for delete to authenticated using ((select auth.uid()) = user_id);

-- At most 500 packages each, so one account cannot fill the free database. The lock stops two
-- requests at the same moment from both passing the check.
create function public.limit_watches() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
    perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(new.user_id::text, 0));
    if (select count(*) from public.watches where user_id = new.user_id) >= 500 then
        raise exception 'A list can hold 500 packages.';
    end if;
    return new;
end $$;
create trigger watch_limit before insert on public.watches
    for each row execute function public.limit_watches();

-- Removes the account of whoever calls it, and with it their list.
create function public.delete_my_account() returns void
language sql security definer set search_path = '' as $$
    delete from auth.users where id = (select auth.uid());
$$;

-- A free project is paused after a week without use. The data refresh calls this to keep it awake.
create function public.ping() returns date
language sql stable set search_path = '' as $$ select current_date $$;

revoke execute on function public.limit_watches() from public, anon, authenticated;
revoke execute on function public.delete_my_account() from public, anon, authenticated;
grant execute on function public.delete_my_account() to authenticated;
revoke execute on function public.ping() from public;
grant execute on function public.ping() to anon, authenticated;
