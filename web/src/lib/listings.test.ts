import { beforeEach, describe, expect, it, vi } from 'vitest'

const consulta = vi.hoisted(() => {
  const llamadas: [string, unknown[]][] = []
  const resultado = { data: [] as unknown[], error: null as { message: string } | null }
  const builder: Record<string, unknown> = {}
  for (const m of ['select', 'order', 'range']) {
    builder[m] = (...args: unknown[]) => {
      llamadas.push([m, args])
      return m === 'range' ? Promise.resolve(resultado) : builder
    }
  }
  return { llamadas, resultado, from: vi.fn(() => builder) }
})
vi.mock('./supabase', () => ({ supabase: { from: consulta.from } }))

import { fetchListings } from './listings'

beforeEach(() => {
  consulta.llamadas.length = 0
  consulta.resultado.data = []
  consulta.resultado.error = null
})

describe('fetchListings', () => {
  it('ordena por fecha descendente con desempate y pagina con range', async () => {
    await fetchListings({ orden: 'fecha', pagina: 2, tamano: 10 })
    expect(consulta.from).toHaveBeenCalledWith('listings')
    const orders = consulta.llamadas.filter(([m]) => m === 'order').map(([, a]) => a)
    expect(orders[0]).toEqual(['first_seen', { ascending: false, nullsFirst: false }])
    expect(orders.slice(1).map((a) => a[0])).toEqual(['source', 'source_id'])
    expect(consulta.llamadas.find(([m]) => m === 'range')?.[1]).toEqual([20, 29])
  })

  it('descuento: mayor primero; precio: menor primero; nulos al final', async () => {
    await fetchListings({ orden: 'descuento', pagina: 0 })
    await fetchListings({ orden: 'precio', pagina: 0 })
    const primeros = consulta.llamadas
      .filter(([m]) => m === 'order')
      .map(([, a]) => a)
      .filter((a) => a[0] !== 'source' && a[0] !== 'source_id')
    expect(primeros).toEqual([
      ['discount', { ascending: false, nullsFirst: false }],
      ['effective_price', { ascending: true, nullsFirst: false }],
    ])
  })

  it('lanza un error con el mensaje de Supabase', async () => {
    consulta.resultado.error = { message: 'boom' }
    await expect(fetchListings({ orden: 'fecha', pagina: 0 })).rejects.toThrow('boom')
  })
})
