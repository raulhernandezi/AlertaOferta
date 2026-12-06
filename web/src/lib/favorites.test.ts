import { describe, expect, it, vi } from 'vitest'

vi.mock('./supabase', () => ({ supabase: {} }))

import {
  agruparFavoritos,
  aplicarFiltroFavoritos,
  clave,
  type ConsultaFiltrable,
} from './favorites'

function consultaFalsa() {
  const llamadas: string[] = []
  const q: ConsultaFiltrable = {
    eq: (c, v) => (llamadas.push(`eq ${c} ${v}`), q),
    neq: (c, v) => (llamadas.push(`neq ${c} ${v}`), q),
    gte: () => q,
    lte: () => q,
    ilike: () => q,
    or: () => q,
  }
  return { q, llamadas }
}

describe('favoritos', () => {
  it('agrupa por anuncio con nombres ordenados y sin repetir', () => {
    const mapa = agruparFavoritos([
      { user_name: 'Luis', source: 'boe', source_id: '1' },
      { user_name: 'Ana', source: 'boe', source_id: '1' },
      { user_name: 'Ana', source: 'boe', source_id: '1' },
      { user_name: 'Ana', source: 'solvia', source_id: '9' },
    ])
    expect(mapa.get(clave('boe', '1'))).toEqual(['Ana', 'Luis'])
    expect(mapa.get(clave('solvia', '9'))).toEqual(['Ana'])
    expect(mapa.size).toBe(2)
  })

  it('aplica el filtro según la opción elegida', () => {
    const a = consultaFalsa()
    aplicarFiltroFavoritos(a.q, 'mios', 'Ana')
    expect(a.llamadas).toEqual(['eq favorites.user_name Ana'])
    const b = consultaFalsa()
    aplicarFiltroFavoritos(b.q, 'otros', 'Ana')
    expect(b.llamadas).toEqual(['neq favorites.user_name Ana'])
    const c = consultaFalsa()
    aplicarFiltroFavoritos(c.q, 'todos', 'Ana')
    expect(c.llamadas).toEqual([])
  })
})
