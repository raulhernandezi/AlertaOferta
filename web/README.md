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
- `VITE_BASE`: prefijo de ruta para servir bajo un subpath (p. ej. `/AlertaOferta/` en GitHub Pages). Por defecto `/`.

## Despliegue en GitHub Pages

El workflow `.github/workflows/pages.yml` construye `web/` y lo publica en
<https://raulhernandezi.github.io/AlertaOferta/> en cada push a `master` que toque `web/**` o el propio
workflow, y a mano desde Actions (*Run workflow*). Usa `VITE_BASE=/AlertaOferta/`. La app no tiene router:
el detalle y los filtros viajan en la query string (`?anuncio=`, `?fav=`...), así que funcionan bajo el subpath.

Configuración (una sola vez):

1. Secrets del repositorio (no se escriben en el código):
   `gh secret set VITE_SUPABASE_URL` y `gh secret set VITE_SUPABASE_ANON_KEY` (te pedirá el valor), o en
   *Settings → Secrets and variables → Actions → New repository secret*. Si falta alguno, el workflow
   falla al principio con un mensaje claro.
2. Habilitar Pages: *Settings → Pages → Build and deployment → Source: GitHub Actions*.
3. Lanza el workflow (*Actions → Desplegar web en GitHub Pages → Run workflow*) o haz push a `master`.

Si rotas la clave, actualiza el secret y relanza el workflow.

## Identificación

Sin login: al entrar se pide un nombre (1 a 50 caracteres, como el CHECK de `user_name` en la base) que se guarda en
`localStorage` (`pisos-baratos:user`). Se lee con el hook `useUser()` (`{ name, setName, clearName }`), disponible
dentro de `<UserProvider>`. "Cambiar nombre" en la cabecera solo cambia la identidad local: lo guardado antes en la
base (favoritos, comentarios) sigue asociado al nombre antiguo.
