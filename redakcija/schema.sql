begin;

create table public.trag24_editors (
  user_id uuid primary key references auth.users(id)
);
create table public.trag24_submissions (
  id uuid primary key default gen_random_uuid(),
  author_id uuid not null default auth.uid() references auth.users(id),
  author text not null check (length(trim(author)) between 2 and 100),
  title text not null check (length(trim(title)) between 5 and 180),
  body text not null check (length(trim(body)) between 30 and 12000),
  category text not null check (category in ('Politika','Hronika','Društvo','Sport','Ekonomija','Zabava','Vreme')),
  region text not null check (region in ('Srbija','Svet')),
  place text not null check (length(trim(place)) between 2 and 120),
  source text not null check (length(trim(source)) between 2 and 500),
  contact text not null check (length(trim(contact)) between 3 and 180),
  photo text not null check (length(photo) <= 550000 and photo ~ '^data:image/jpeg;base64,[A-Za-z0-9+/]+={0,2}$'),
  status text not null default 'pending' check (status in ('pending','revision','rejected','published')),
  note text,
  created_at timestamptz not null default now(),
  published_at timestamptz,
  reviewed_by uuid references auth.users(id),
  version integer not null default 0
);
create index on public.trag24_submissions (author_id, created_at desc);
create index on public.trag24_submissions (published_at desc) where published_at is not null;
alter table public.trag24_editors enable row level security;
alter table public.trag24_submissions enable row level security;
revoke all on public.trag24_editors, public.trag24_submissions from public, anon, authenticated;
grant select on public.trag24_editors, public.trag24_submissions to authenticated;
grant insert (id, author, title, body, category, region, place, source, contact, photo)
  on public.trag24_submissions to authenticated;

create policy editor_identity on public.trag24_editors for select to authenticated using (user_id = auth.uid());
create policy read_submissions on public.trag24_submissions for select to authenticated
  using (author_id = auth.uid() or exists (select from public.trag24_editors where user_id = auth.uid()));
create policy submit_news on public.trag24_submissions for insert to authenticated
  with check (author_id = auth.uid() and status = 'pending');

create function public.trag24_review(news_id uuid, expected_version integer, decision text, feedback text)
returns void language plpgsql security definer set search_path = '' as $$
begin
  if not exists (select from public.trag24_editors where user_id = auth.uid()) then
    raise exception 'Urednički pristup je obavezan.';
  end if;
  if decision is null or decision not in ('published','revision','rejected')
    or length(coalesce(feedback,'')) > 2000
    or (decision = 'revision' and coalesce(length(trim(feedback)),0) = 0) then
    raise exception 'Proverite odluku i napomenu.';
  end if;
  update public.trag24_submissions
  set status = decision, note = feedback, reviewed_by = auth.uid(), version = version + 1,
      published_at = case when decision = 'published' then clock_timestamp() end
  where id = news_id and status = 'pending' and version = expected_version;
  if not found then raise exception 'Prijava je u međuvremenu promenjena.'; end if;
end;
$$;

create function public.trag24_revise(news_id uuid, expected_version integer, changes jsonb)
returns void language plpgsql security definer set search_path = '' as $$
begin
  update public.trag24_submissions
  set author = changes->>'author', title = changes->>'title', body = changes->>'body',
      category = changes->>'category', region = changes->>'region', place = changes->>'place',
      source = changes->>'source', contact = changes->>'contact', photo = coalesce(changes->>'photo',photo),
      status = 'pending', note = null, reviewed_by = null, version = version + 1
  where id = news_id and author_id = auth.uid() and status = 'revision' and version = expected_version;
  if not found then raise exception 'Prijava više nije dostupna za doradu.'; end if;
end;
$$;

create function public.trag24_public_news(news_id uuid default null)
returns table (id uuid, title text, body text, category text, region text, place text,
  source text, author text, published_at timestamptz, photo text)
language sql stable security definer set search_path = '' as $$
  select s.id, s.title, s.body, s.category, s.region, s.place, s.source, s.author, s.published_at,
    case when news_id is not null then s.photo end
  from public.trag24_submissions s
  where s.status = 'published' and (news_id is null or s.id = news_id)
  order by s.published_at desc, s.id
  limit 100
$$;

create function public.trag24_monthly(month_start date)
returns table (author_id uuid, author text, contact text, published_count bigint)
language plpgsql stable security definer set search_path = '' as $$
begin
  if not exists (select from public.trag24_editors where user_id = auth.uid()) then
    raise exception 'Urednički pristup je obavezan.';
  end if;
  if extract(day from month_start) <> 1 then raise exception 'Izaberite mesec.'; end if;
  return query
    select s.author_id, (array_agg(s.author order by s.published_at desc, s.id))[1],
      (array_agg(s.contact order by s.published_at desc, s.id))[1], count(*)
    from public.trag24_submissions s
    where s.status = 'published'
      and s.published_at >= (month_start::timestamp at time zone 'Europe/Belgrade')
      and s.published_at < ((month_start + interval '1 month') at time zone 'Europe/Belgrade')
    group by s.author_id order by count(*) desc, s.author_id;
end;
$$;

revoke all on function public.trag24_review(uuid,integer,text,text),
  public.trag24_revise(uuid,integer,jsonb), public.trag24_monthly(date),
  public.trag24_public_news(uuid) from public, anon, authenticated;
grant execute on function public.trag24_review(uuid,integer,text,text),
  public.trag24_revise(uuid,integer,jsonb), public.trag24_monthly(date) to authenticated;
grant execute on function public.trag24_public_news(uuid) to anon, authenticated;

create table public.trag24_winners (
  month_start date primary key,
  author_id uuid not null references auth.users(id),
  selected_by uuid not null references public.trag24_editors(user_id),
  selected_at timestamptz not null default now()
);
alter table public.trag24_winners enable row level security;
revoke all on public.trag24_winners from public, anon, authenticated;
grant select on public.trag24_winners to authenticated;
create policy read_winners on public.trag24_winners for select to authenticated
  using (exists (select from public.trag24_editors where user_id = auth.uid()));

create function public.trag24_choose_winner(selected_month date, selected_author uuid)
returns void language plpgsql security definer set search_path = '' as $$
begin
  if selected_month >= date_trunc('month', now() at time zone 'Europe/Belgrade')::date then
    raise exception 'Izbor je moguć po završetku meseca.';
  end if;
  if not exists (
    select 1 from (
      select m.author_id, rank() over (order by m.published_count desc) as position
      from public.trag24_monthly(selected_month) m
    ) leaders where leaders.position = 1 and leaders.author_id = selected_author
  ) then
    raise exception 'Izaberite autora sa najviše objavljenih vesti.';
  end if;
  insert into public.trag24_winners (month_start, author_id, selected_by)
  values (selected_month, selected_author, auth.uid())
  on conflict (month_start) do nothing;
  if not found then raise exception 'Pobednik je već evidentiran.'; end if;
end;
$$;
revoke all on function public.trag24_choose_winner(date,uuid) from public, anon, authenticated;
grant execute on function public.trag24_choose_winner(date,uuid) to authenticated;

commit;
