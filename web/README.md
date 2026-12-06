# Frontend web de Pisos baratos

React + TypeScript + Vite. Habla directamente con Supabase usando solo la clave pública.

## Arrancar

```bash
cd web
cp .env.example .env.local   # opcional: ya trae la URL y la clave pública del proyecto
npm install
npm run dev                  # http://localhost:5173
```

Sin `.env.local`, define `VITE_SUPABASE_URL` y `VITE_SUPABASE_ANON_KEY` en el entorno
(o copia `.env.example`); si faltan, la app muestra un error claro.

## Scripts

- `npm run dev`: servidor de desarrollo.
- `npm run build`: comprueba tipos y genera `dist/`.
- `npm run lint`: análisis estático con oxlint (el linter de la plantilla de Vite).
- `npm run preview`: sirve `dist/` en local.

## Variables de entorno

- `VITE_SUPABASE_URL` y `VITE_SUPABASE_ANON_KEY`: obligatorias (clave publishable, pública por diseño).
- `VITE_BASE`: prefijo de ruta para servir bajo un subpath (p. ej. `/pisos-baratos/` en GitHub Pages). Por defecto `/`.
