// Servidor mock: sirve web/dist bajo /AlertaOferta/ y simula PostgREST (/rest/v1/*) con 14 anuncios de ejemplo.
// Uso: node scripts/verificar_ui/mock_postgrest.mjs web/dist   (PORT opcional, 4173 por defecto)
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'

const dist = process.argv[2]
const items = Array.from({ length: 14 }, (_, i) => ({
  source: i % 3 === 0 ? 'boe' : i % 3 === 1 ? 'pisoscom' : 'solvia',
  source_id: `ID-${i}`,
  url: 'https://ejemplo.es/' + i,
  title: i % 2 ? `Piso reformable en Getafe zona centro nº ${i}` : `Vivienda en subasta, Alcalá de Henares ${i}`,
  municipio: i % 2 ? 'Getafe' : 'Alcalá de Henares',
  provincia: '28',
  postal_code: '28901',
  price: 60000 + i * 7000,
  effective_price: 62000 + i * 7000,
  m2: 60 + i,
  eur_m2: 1000 + i * 30,
  rooms: 2 + (i % 3),
  property_type: 'Vivienda',
  discount: i % 4 === 0 ? null : 0.15 + (i % 5) * 0.06,
  ref_eur_m2: 2100,
  is_auction: i % 3 === 0,
  is_cesion_remate: i % 6 === 0,
  origen: 'judicial',
  tags: i % 5 === 0 ? ['ventaflash'] : [],
  warnings: i % 2 ? ['ocupación no verificada'] : [],
  photo_url: i % 4 === 3 ? null : `data:image/svg+xml;utf8,${encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' width='640' height='400'><rect width='640' height='400' fill='hsl(${i * 40},25%,60%)'/><rect x='200' y='120' width='240' height='200' fill='hsl(${i * 40},25%,85%)'/></svg>`)}`,
  description: 'Piso luminoso a reformar.\nCerca del metro y de todos los servicios. Comunidad al corriente.',
  auction_fields: i % 3 === 0 ? { origen: 'judicial', tasacion: 90000, deposito: '3.500,00 €', fecha_fin: '20-12-2026' } : {},
  status: 'ok',
  first_seen: '2026-11-01T00:00:00Z',
  last_seen: '2026-12-01T00:00:00Z',
}))
const cors = {
  'access-control-allow-origin': '*',
  'access-control-allow-headers': '*',
  'access-control-allow-methods': '*',
  'access-control-expose-headers': 'content-range',
}
http
  .createServer((req, res) => {
    const u = new URL(req.url, 'http://x')
    if (req.method === 'OPTIONS') return res.writeHead(204, cors).end()
    if (u.pathname.startsWith('/rest/v1/')) {
      const t = u.pathname.split('/').pop()
      let data = t === 'listings' ? items : t === 'usuarios' ? ['Jose', 'Puga', 'Raúl H', 'Raúl J'].map((nombre) => ({ nombre })) : []
      if (t === 'listings' && u.searchParams.get('source')) {
        const s = u.searchParams.get('source').replace('eq.', '')
        const id = u.searchParams.get('source_id')?.replace('eq.', '')
        data = items.filter((x) => x.source === s && x.source_id === id)
      }
      const h = { ...cors, 'content-type': 'application/json', 'content-range': `0-${Math.max(data.length - 1, 0)}/${data.length}` }
      return res.writeHead(200, h).end(req.method === 'HEAD' ? '' : JSON.stringify(data))
    }
    let f = path.join(dist, u.pathname.replace('/AlertaOferta', ''))
    if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(dist, 'index.html')
    const ext = path.extname(f)
    const types = { '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html', '.woff2': 'font/woff2', '.svg': 'image/svg+xml' }
    res.writeHead(200, { 'content-type': types[ext] ?? 'application/octet-stream' }).end(fs.readFileSync(f))
  })
  .listen(Number(process.env.PORT ?? 4173), '127.0.0.1')
