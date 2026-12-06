/** Fila de la tabla `listings` de Supabase (ver supabase/schema.sql). */
export interface Listing {
  source: string
  source_id: string
  url: string | null
  title: string | null
  municipio: string | null
  provincia: string | null
  postal_code: string | null
  price: number | null
  effective_price: number | null
  m2: number | null
  eur_m2: number | null
  rooms: number | null
  property_type: string | null
  discount: number | null
  ref_eur_m2: number | null
  is_auction: boolean
  is_cesion_remate: boolean
  origen: string | null
  tags: string[]
  warnings: string[]
  photo_url: string | null
  description: string | null
  auction_fields: Record<string, unknown> | null
  status: string
  first_seen: string
  last_seen: string
}
