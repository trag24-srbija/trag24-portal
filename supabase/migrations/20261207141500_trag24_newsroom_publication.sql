-- Staging only: do not apply this migration to the live database from a PR.
-- Pilot is the server default. Only a trusted production intake may opt new rows into live.
begin;
alter table public.newsroom_submissions
  add column if not exists publication_lane text not null default 'pilot'
  check (publication_lane in ('pilot','live'));

create schema if not exists newsroom_private;
create table if not exists newsroom_private.publications (
  id uuid primary key,
  title text not null,
  body text not null,
  category text not null,
  photo_path text,
  published_at timestamptz not null default now()
);
revoke all on newsroom_private.publications from public, anon, authenticated;

create or replace function public.trag24_public_newsroom()
returns table(id uuid, title text, body text, category text, published_at timestamptz, has_photo boolean)
language sql stable security definer set search_path = ''
as $$
  select p.id, p.title, p.body, p.category, p.published_at, p.photo_path is not null
  from newsroom_private.publications p
  order by p.published_at desc, p.id desc
  limit 100
$$;
revoke all on function public.trag24_public_newsroom() from public;
grant execute on function public.trag24_public_newsroom() to anon, authenticated;

create or replace function public.trag24_approve_and_publish(p_id uuid, p_include_photo boolean default false)
returns void language plpgsql security definer set search_path = ''
as $$
declare item public.newsroom_submissions%rowtype;
begin
  if not coalesce(public.newsroom_is_editor(),false) then
    raise exception 'Samo urednik može da objavi vest.' using errcode = '42501';
  end if;

  select * into item from public.newsroom_submissions s where s.id=p_id for update;
  if not found or item.publication_lane <> 'live' then
    raise exception 'Probne prijave nisu za javnu objavu.' using errcode = '22023';
  end if;
  if item.status='approved' and exists(select 1 from newsroom_private.publications p where p.id=p_id) then
    return;
  end if;
  if item.status <> 'pending' then
    raise exception 'Samo vest koja čeka pregled može da se objavi.' using errcode = '22023';
  end if;
  perform public.newsroom_review(p_id, 'approved', '');
  insert into newsroom_private.publications(id,title,body,category,photo_path)
    values(item.id,item.title,item.body,item.category,case when p_include_photo then item.photo_path else null end);
end
$$;
revoke all on function public.trag24_approve_and_publish(uuid,boolean) from public, anon;
grant execute on function public.trag24_approve_and_publish(uuid,boolean) to authenticated;
-- Path is available only to the server, and only for an already published photo.
create or replace function public.trag24_published_photo_path(p_id uuid)
returns text language sql stable security definer set search_path = ''
as $$
  select p.photo_path from newsroom_private.publications p where p.id=p_id
$$;
revoke all on function public.trag24_published_photo_path(uuid) from public, anon, authenticated;
grant execute on function public.trag24_published_photo_path(uuid) to service_role;
commit;
