-- Esquema de la web de pisos-baratos (Supabase / Postgres).
-- Idempotente: se puede volver a ejecutar sin errores (SQL Editor del Dashboard o apply_migration).
--
-- Modelo de seguridad (app privada, SIN login):
--   * El scraper escribe en `listings` con la service_role key, que se salta RLS.
--   * El frontend usa solo la anon (publishable) key:
--       - listings: solo lectura.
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
    status            text        not null default 'ok',
    first_seen        timestamptz not null default now(),
    last_seen         timestamptz not null default now(),
    primary key (source, source_id)
);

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
    for select to anon using (true);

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

-- Sin politicas de INSERT/UPDATE/DELETE para anon en listings, ni UPDATE en favorites/comments.
