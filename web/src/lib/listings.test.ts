import { beforeEach, describe, expect, it, vi } from 'vitest'

const consulta = vi.hoisted(() => {
  const llamadas: [string, unknown[]][] = []
  const resultado = { data: [] as unknown[], error: null as { message: string } | null }
  const builder: Record<string, unknown> = {}
  for (const m of ['select', 'order', 'range', 'eq', 'neq', 'gte', 'lte', 'ilike', 'or']) {
    builder[m] = (...args: unknown[]) => {
      llamadas.push([m, args])
      return m === 'range' ? Promise.resolve(resultado) : builder
    }
  }
  // Consulta de recuento (`select(..., { head: true })`): se espera directamente.
  builder.then = (ok: (v: unknown) => unknown, ko: (e: unknown) => unknown) =>
    Promise.resolve({ count: 42, error: resultado.error }).then(ok, ko)
  return { llamadas, resultado, from: vi.fn(() => builder) }
})
vi.mock('./supabase', () => ({ supabase: { from: consulta.from } }))

import { countListings, fetchListings } from './listings'
import { FILTROS_VACIOS } from './filters'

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

  it('aplica los filtros en Supabase antes de ordenar y paginar', async () => {
    await fetchListings({
      orden: 'fecha',
      pagina: 0,
      filtros: {
        ...FILTROS_VACIOS,
        tipo: 'subasta',
        provincia: '28',
        precioMax: 90000,
        descuentoMin: 20,
        habitaciones: 3,
        soloCesionRemate: true,
      },
    })
    const nombres = consulta.llamadas.map(([m]) => m)
    expect(nombres.indexOf('order')).toBeGreaterThan(nombres.lastIndexOf('eq'))
    expect(consulta.llamadas).toEqual(
      expect.arrayContaining([
        ['eq', ['is_auction', true]],
        ['eq', ['provincia', '28']],
        ['lte', ['effective_price', 90000]],
        ['gte', ['discount', 0.2]],
        ['gte', ['rooms', 3]],
        ['eq', ['is_cesion_remate', true]],
      ]),
    )
  })
})

describe('favoritos (AO-16) dentro de los filtros', () => {
  // Comportamiento esperado de PostgREST: `favorites!inner(user_name)` embebe los favoritos como
  // array de cada anuncio y descarta los anuncios sin hijos tras filtrar; no multiplica filas
  // padre, así que dos socios con el mismo anuncio no lo duplican ni inflan el recuento.
  // No verificable offline: prueba manual con dos nombres guardando el mismo anuncio.
  it('"otros" y "mios" usan el join interno y filtran por el usuario embebido', async () => {
    await fetchListings({
      orden: 'fecha',
      pagina: 0,
      usuario: 'Ana',
      filtros: { ...FILTROS_VACIOS, favoritos: 'otros' },
    })
    await countListings({ ...FILTROS_VACIOS, favoritos: 'mios' }, 'Ana')
    const selects = consulta.llamadas.filter(([m]) => m === 'select').map(([, a]) => a[0])
    expect(selects).toEqual(['*, favorites!inner(user_name)', '*, favorites!inner(user_name)'])
    expect(consulta.llamadas).toContainEqual(['neq', ['favorites.user_name', 'Ana']])
    expect(consulta.llamadas).toContainEqual(['eq', ['favorites.user_name', 'Ana']])
  })
})

describe('countListings', () => {
  it('devuelve el recuento aplicando los mismos filtros', async () => {
    const total = await countListings({ ...FILTROS_VACIOS, fuente: 'boe' })
    expect(total).toBe(42)
    expect(consulta.llamadas[0]).toEqual(['select', ['*', { count: 'exact', head: true }]])
    expect(consulta.llamadas).toContainEqual(['eq', ['source', 'boe']])
  })

  it('con texto usa un recuento estimado (planned) en vez de exact', async () => {
    await countListings({ ...FILTROS_VACIOS, texto: 'reformar' })
    expect(consulta.llamadas[0]).toEqual(['select', ['*', { count: 'planned', head: true }]])
  })

  it('lanza un error con el mensaje de Supabase', async () => {
    consulta.resultado.error = { message: 'boom' }
    await expect(countListings()).rejects.toThrow('boom')
  })
})
