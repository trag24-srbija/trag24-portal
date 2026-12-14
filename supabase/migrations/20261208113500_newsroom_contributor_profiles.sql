-- Apply first to a disposable clone of TRAG 24 Redakcija; do not apply to Arena.
begin;
create table public.newsroom_contributor_profiles (
  user_id uuid primary key default auth.uid() references auth.users(id) on delete cascade,
  full_name text not null check (char_length(btrim(full_name)) between 2 and 120),
  locality text not null check (char_length(btrim(locality)) between 2 and 120),
  phone text not null check (phone ~ '^[+]?[0-9][0-9 ()-]{5,28}[0-9]$'
    and length(regexp_replace(phone, '[^0-9]', '', 'g')) between 7 and 15),
  birth_year integer not null check (birth_year between 1900 and extract(year from current_date)),
  gender text not null check (gender in ('m','z','drugo','bez')),
  created_at timestamptz not null default now()
);
alter table public.newsroom_contributor_profiles enable row level security;
revoke all on public.newsroom_contributor_profiles from public, anon, authenticated;
grant select (user_id,full_name,locality,phone,birth_year,gender), insert (full_name,locality,phone,birth_year,gender)
  on public.newsroom_contributor_profiles to authenticated;
create policy contributor_profile_read_own on public.newsroom_contributor_profiles
  for select to authenticated using (user_id = (select auth.uid()));
create policy contributor_profile_insert_own on public.newsroom_contributor_profiles
  for insert to authenticated with check (user_id = (select auth.uid()));

-- Existing invited accounts keep their old behavior. Every account created after this migration
-- must confirm its email and complete its profile before entering the existing review queue.
create schema if not exists newsroom_private;
create table newsroom_private.contributor_rollout (enabled_after timestamptz not null);
insert into newsroom_private.contributor_rollout values (transaction_timestamp());
revoke all on newsroom_private.contributor_rollout from public, anon, authenticated;

create function newsroom_private.require_verified_contributor()
returns trigger language plpgsql security definer set search_path = ''
as $$
declare member_id uuid := auth.uid(); accepted_after timestamptz; account_created timestamptz; email_verified timestamptz;
begin
  if member_id is null then
    if auth.role() = 'anon' then raise exception 'Prijava je potrebna.' using errcode = '42501'; end if;
    return new; -- Internal functions/migrations still obey existing table grants and policies.
  end if;
  if new.author_id is distinct from member_id then
    raise exception 'Vest može poslati samo ulogovani autor.' using errcode = '42501';
  end if;
  select enabled_after into strict accepted_after from newsroom_private.contributor_rollout;
  select u.created_at, u.email_confirmed_at into account_created,email_verified
    from auth.users u where u.id=member_id;
  if account_created is null then raise exception 'Nepoznat nalog.' using errcode = '42501'; end if;
  if account_created >= accepted_after then
    if email_verified is null then raise exception 'Potvrdi imejl.' using errcode = '42501'; end if;
    if not exists(select 1 from public.newsroom_contributor_profiles p where p.user_id=member_id) then
      raise exception 'Prvo popuni profil saradnika.' using errcode = '42501';
    end if;
  end if;
  return new;
end;
$$;
revoke all on function newsroom_private.require_verified_contributor() from public, anon, authenticated;
create trigger require_verified_contributor_before_submit
  before insert on public.newsroom_submissions for each row execute function newsroom_private.require_verified_contributor();
commit;
