-- Esquema de la web de pisos-baratos (Supabase / Postgres).
-- Idempotente: se puede volver a ejecutar sin errores (SQL Editor del Dashboard o apply_migration).
--
-- Modelo de seguridad (app privada, SIN login):
--   * El scraper escribe en `listings` con la service_role key, que se salta RLS. `listings` es la
--     unica fuente de verdad del scraper: guarda tambien los descartados (status = 'descartado',
--     con su motivo en `reason`) y el estado de avisos (`notified_at`, `last_notified_price`).
--   * El frontend usa solo la anon (publishable) key:
--       - listings: solo lectura y SOLO de filas con status = 'ok' (los descartados no se ven).
--       - favorites y comments: lectura, alta y borrado (sin UPDATE).
--   * DECISION ASUMIDA: al no haber autenticacion, cualquiera que tenga la anon key (que es
--     publica por diseno, va en el frontend) puede leer, crear y borrar favoritos y comentarios
--     de cualquier user_name. Es aceptable para una app de uso personal/privado.

-- ---------------------------------------------------------------------------
-- Tablas
-- ---------------------------------------------------------------------------

create table if not exists public.listings (
    source            text        not null,
    source_id         text        not null,
    url               text,
    title             text,
    municipio         text,
    provincia         text,
    postal_code       text,
    price             numeric,
    effective_price   numeric,
    m2                numeric,
    eur_m2            numeric,
    rooms             integer,
    property_type     text,
    discount          numeric,
    ref_eur_m2        numeric,
    is_auction        boolean     not null default false,
    is_cesion_remate  boolean     not null default false,
    origen            text,
    tags              text[]      not null default '{}',
    warnings          text[]      not null default '{}',
    photo_url         text,
    description       text,
    auction_fields    jsonb,
    -- Campos del Listing que no se muestran en la web pero hacen falta para reconstruirlo.
    ine_code          text,
    zone              text,
    has_photos        boolean,
    cargas            numeric,
    ref_source        text,
    -- Estado del scraper (antes data/pisos.db).
    status            text        not null default 'ok',   -- 'ok' | 'descartado'
    reason            text,                                -- motivo del descarte
    notified_at       timestamptz,                         -- fecha del ultimo aviso
    last_notified_price numeric,                           -- precio en el ultimo aviso
    first_seen        timestamptz not null default now(),
    last_seen         timestamptz not null default now(),
    primary key (source, source_id)
);

-- Reaplicacion sobre una tabla ya existente: anade lo que falte.
alter table public.listings
    add column if not exists ine_code            text,
    add column if not exists zone                text,
    add column if not exists has_photos          boolean,
    add column if not exists cargas              numeric,
    add column if not exists ref_source          text,
    add column if not exists reason              text,
    add column if not exists notified_at         timestamptz,
    add column if not exists last_notified_price numeric;

do $$
begin
    if not exists (
        select 1 from pg_constraint
        where conrelid = 'public.listings'::regclass and conname = 'listings_status_check'
    ) then
        alter table public.listings
            add constraint listings_status_check check (status in ('ok', 'descartado'));
    end if;
end $$;

create table if not exists public.favorites (
    user_name   text        not null check (length(btrim(user_name)) between 1 and 50),
    source      text        not null,
    source_id   text        not null,
    created_at  timestamptz not null default now(),
    primary key (user_name, source, source_id),
    foreign key (source, source_id)
        references public.listings (source, source_id) on delete cascade
);

create table if not exists public.comments (
    id          bigint generated always as identity primary key,
    user_name   text        not null check (length(btrim(user_name)) between 1 and 50),
    source      text        not null,
    source_id   text        not null,
    body        text        not null check (length(btrim(body)) between 1 and 2000),
    created_at  timestamptz not null default now(),
    foreign key (source, source_id)
        references public.listings (source, source_id) on delete cascade
);

-- ---------------------------------------------------------------------------
-- Indices
-- ---------------------------------------------------------------------------

create index if not exists listings_first_seen_idx on public.listings (first_seen desc);
create index if not exists listings_provincia_idx  on public.listings (provincia);
create index if not exists listings_price_idx      on public.listings (price);
-- Listados del scraper (`pisos list`, recientes por estado) y limpieza por ultimo visto.
create index if not exists listings_status_first_seen_idx on public.listings (status, first_seen desc);
create index if not exists listings_last_seen_idx         on public.listings (last_seen);

-- La PK de favorites empieza por user_name: este indice cubre la FK y las consultas por anuncio.
create index if not exists favorites_listing_idx on public.favorites (source, source_id);
create index if not exists comments_listing_idx  on public.comments (source, source_id, created_at);

-- ---------------------------------------------------------------------------
-- Privilegios (minimos) y RLS
-- ---------------------------------------------------------------------------

revoke all on public.listings, public.favorites, public.comments from anon, authenticated;
revoke all on sequence public.comments_id_seq from anon, authenticated;

grant select                 on public.listings  to anon;
grant select, insert, delete on public.favorites to anon;
grant select, insert, delete on public.comments  to anon;
grant usage on sequence public.comments_id_seq to anon;

grant all on public.listings, public.favorites, public.comments to service_role;
grant all on sequence public.comments_id_seq to service_role;

alter table public.listings  enable row level security;
alter table public.favorites enable row level security;
alter table public.comments  enable row level security;

drop policy if exists listings_anon_select on public.listings;
create policy listings_anon_select on public.listings
    for select to anon using (status = 'ok');

drop policy if exists favorites_anon_select on public.favorites;
create policy favorites_anon_select on public.favorites
    for select to anon using (true);
drop policy if exists favorites_anon_insert on public.favorites;
create policy favorites_anon_insert on public.favorites
    for insert to anon with check (true);
drop policy if exists favorites_anon_delete on public.favorites;
create policy favorites_anon_delete on public.favorites
    for delete to anon using (true);

drop policy if exists comments_anon_select on public.comments;
create policy comments_anon_select on public.comments
    for select to anon using (true);
drop policy if exists comments_anon_insert on public.comments;
create policy comments_anon_insert on public.comments
    for insert to anon with check (true);
drop policy if exists comments_anon_delete on public.comments;
create policy comments_anon_delete on public.comments
    for delete to anon using (true);

-- service_role se salta RLS. Sin politicas de INSERT/UPDATE/DELETE para anon en listings, ni UPDATE en favorites/comments.
