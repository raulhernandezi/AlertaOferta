import type { Listing } from '../types'

/** Mismo umbral que `criterios.precio_estrella` de config.yaml del scraper. */
export const PRECIO_ESTRELLA = 85000
/** Fuentes que son servicers bancarios (SERVICER_SOURCES en notify/format.py). */
const FUENTES_BANCO = new Set(['solvia'])

const ETIQUETAS_ORIGEN: Record<string, string> = {
  judicial: 'Judicial',
  notarial: 'Notarial',
  aeat: 'AEAT',
  administrativa: 'Administrativa',
}
const ETIQUETAS_TAG: Record<string, string> = {
  ventaflash: 'Venta flash',
  situacion_especial: 'Situación especial',
}

export interface Badge {
  clave: string
  texto: string
  tipo: 'estrella' | 'subasta' | 'remate' | 'banco' | 'tag'
}

export function badgesDe(a: Listing): Badge[] {
  const precio = a.effective_price ?? a.price
  const badges: Badge[] = []
  if (precio != null && precio <= PRECIO_ESTRELLA) {
    badges.push({ clave: 'estrella', texto: '⭐ Estrella', tipo: 'estrella' })
  }
  if (a.is_auction) {
    const origen = a.origen ? ETIQUETAS_ORIGEN[a.origen] : undefined
    badges.push({
      clave: 'subasta',
      texto: origen ? `Subasta · ${origen}` : 'Subasta',
      tipo: 'subasta',
    })
  }
  if (a.is_cesion_remate) badges.push({ clave: 'remate', texto: 'Cesión de remate', tipo: 'remate' })
  if (FUENTES_BANCO.has(a.source)) badges.push({ clave: 'banco', texto: 'Banco', tipo: 'banco' })
  for (const t of a.tags ?? []) {
    badges.push({ clave: `tag-${t}`, texto: ETIQUETAS_TAG[t] ?? t.replace(/_/g, ' '), tipo: 'tag' })
  }
  return badges
}
