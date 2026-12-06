import { beforeEach, describe, expect, it, vi } from 'vitest'

const consulta = vi.hoisted(() => {
  const llamadas: [string, ...unknown[]][] = []
  let resultado: { data: unknown; error: { message: string } | null } = { data: [], error: null }
  const cadena: Record<string, unknown> = {}
  for (const m of ['select', 'eq', 'order']) {
    cadena[m] = (...args: unknown[]) => {
      llamadas.push([m, ...args])
      return cadena
    }
  }
  cadena.limit = (...args: unknown[]) => {
    llamadas.push(['limit', ...args])
    return Promise.resolve(resultado)
  }
  return {
    llamadas,
    cadena,
    set: (r: typeof resultado) => {
      resultado = r
    },
  }
})
vi.mock('./supabase', () => ({ supabase: { from: () => consulta.cadena } }))

import { fetchListing } from './detalle'

beforeEach(() => {
  consulta.llamadas.length = 0
})

describe('fetchListing', () => {
  it('solo pide anuncios con status ok y tolera duplicados', async () => {
    consulta.set({ data: [{ source_id: 'a' }, { source_id: 'b' }], error: null })
    const r = await fetchListing({ source: 'boe', source_id: 'a' })
    expect(r).toEqual({ source_id: 'a' })
    expect(consulta.llamadas).toContainEqual(['eq', 'status', 'ok'])
    expect(consulta.llamadas).toContainEqual(['limit', 1])
  })

  it('devuelve null si no hay filas y lanza si hay error', async () => {
    consulta.set({ data: [], error: null })
    expect(await fetchListing({ source: 'boe', source_id: 'a' })).toBeNull()
    consulta.set({ data: null, error: { message: 'fallo' } })
    await expect(fetchListing({ source: 'boe', source_id: 'a' })).rejects.toThrow('fallo')
  })
})
