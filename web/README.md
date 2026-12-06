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
- `npm test`: tests con Vitest + Testing Library (jsdom, sin red).
- `npm run lint`: análisis estático con oxlint (el linter de la plantilla de Vite).
- `npm run preview`: sirve `dist/` en local.

## Variables de entorno

- `VITE_SUPABASE_URL` y `VITE_SUPABASE_ANON_KEY`: obligatorias (clave publishable, pública por diseño).
- `VITE_BASE`: prefijo de ruta para servir bajo un subpath (p. ej. `/pisos-baratos/` en GitHub Pages). Por defecto `/`.

## Identificación

Sin login: al entrar se pide un nombre (1 a 50 caracteres, como el CHECK de `user_name` en la base) que se guarda en
`localStorage` (`pisos-baratos:user`). Se lee con el hook `useUser()` (`{ name, setName, clearName }`), disponible
dentro de `<UserProvider>`. "Cambiar nombre" en la cabecera solo cambia la identidad local: lo guardado antes en la
base (favoritos, comentarios) sigue asociado al nombre antiguo.
