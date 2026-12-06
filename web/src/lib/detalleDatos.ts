import { formatEuros } from './format'

export const SOURCE_NAMES: Record<string, string> = {
  boe: 'Subastas BOE',
  pisoscom: 'pisos.com',
  solvia: 'Solvia',
}

/** Mismo contenido que CESION_REMATE_CHECKLIST de notify/format.py. */
export const CHECKLIST_CESION_REMATE = [
  'Pedir nº de procedimiento, juzgado e id de subasta del BOE y verificarlos.',
  'Nota simple y certificación de cargas (las cargas anteriores NO se cancelan).',
  'Comprobar la situación posesoria.',
  'Deudas de comunidad e IBI.',
  'Pagar solo en la comparecencia ante el LAJ o con escrow.',
  'Contar con abogado propio.',
]

/** Devuelve la URL solo si es http(s); evita esquemas como `javascript:`. */
export function urlSegura(url: string | null | undefined): string | null {
  if (!url) return null
  try {
    const u = new URL(url)
    return u.protocol === 'http:' || u.protocol === 'https:' ? u.href : null
  } catch {
    return null
  }
}

const ETIQUETAS:Record<string, string> = {
  tipo_subasta: 'Tipo de subasta',
  fecha_fin: 'Fecha de fin',
  tasacion: 'Tasación',
  deposito: 'Depósito',
  cantidad_reclamada: 'Cantidad reclamada',
  puja_minima: 'Puja mínima',
  situacion_posesoria: 'Situación posesoria',
  visitable: 'Visitable',
  vivienda_habitual: 'Vivienda habitual',
  titulo_juridico: 'Título jurídico',
  referencia_catastral: 'Referencia catastral',
  direccion: 'Dirección',
  otra_info: 'Otra información',
  nota: 'Nota',
  autoridad: 'Autoridad gestora',
  estado: 'Estado',
}
const IMPORTES = new Set(['tasacion'])
/** Orden de aparición; el resto de claves va después, alfabéticamente. */
const ORDEN = [
  'tasacion',
  'deposito',
  'fecha_fin',
  'direccion',
  'puja_minima',
  'cantidad_reclamada',
  'situacion_posesoria',
  'visitable',
  'vivienda_habitual',
  'titulo_juridico',
  'referencia_catastral',
]

export interface CampoSubasta {
  clave: string
  etiqueta: string
  valor: string
}

function humanizar(clave: string): string {
  const t = clave.replace(/_/g, ' ')
  return t.charAt(0).toUpperCase() + t.slice(1)
}

/** Convierte `auction_fields` (jsonb libre) en filas etiquetadas, sin vacíos. */
export function camposSubasta(campos: Record<string, unknown> | null): CampoSubasta[] {
  if (!campos) return []
  const filas: CampoSubasta[] = []
  for (const [clave, v] of Object.entries(campos)) {
    // `origen` ya se muestra como etiqueta (badge).
    if (v == null || v === '' || clave === 'origen') continue
    let valor: string
    if (typeof v === 'number') valor = IMPORTES.has(clave) ? formatEuros(v) : String(v)
    else if (typeof v === 'boolean') valor = v ? 'Sí' : 'No'
    else if (typeof v === 'string') valor = v
    else valor = JSON.stringify(v)
    filas.push({ clave, etiqueta: ETIQUETAS[clave] ?? humanizar(clave), valor })
  }
  const pos = (c: string) => {
    const i = ORDEN.indexOf(c)
    return i === -1 ? ORDEN.length : i
  }
  return filas.sort((a, b) => pos(a.clave) - pos(b.clave) || a.clave.localeCompare(b.clave))
}
