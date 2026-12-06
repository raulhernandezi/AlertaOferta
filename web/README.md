# Frontend web de Pisos baratos

React + TypeScript + Vite. Habla directamente con Supabase usando solo la clave pública.

## Arrancar

La guía completa (proyecto Supabase, esquema, scraper y despliegue) está en el [README de la raíz](../README.md#web-scraper--supabase--frontend).

```bash
cd web
cp .env.example .env   # y rellenar VITE_SUPABASE_URL y VITE_SUPABASE_ANON_KEY (anon, nunca la service key)
npm ci
npm run dev            # http://localhost:5173
```

Si faltan las variables, la app muestra un error claro al arrancar.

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

Lo hace `.github/workflows/pages.yml` (push a `master` que toque `web/**` o el propio workflow, o a mano con `workflow_dispatch` desde Actions) con
`VITE_BASE=/AlertaOferta/`. Los secrets y la configuración de Pages están en el
[README de la raíz](../README.md#5-despliegue-en-github-pages). La app no tiene router: el detalle (una página completa, no un modal) y los filtros
viajan en la query string (`?anuncio=`, `?fav=`...), así que funcionan bajo el subpath.

## Identificación

Sin login: al entrar se elige uno de los usuarios de la tabla `usuarios` (lista cerrada cargada de Supabase, solo
lectura para la clave anon; las altas se hacen por SQL) y se guarda en `localStorage` (`pisos-baratos:user`). Se lee
con el hook `useUser()` (`{ name, usuarios, errorUsuarios, recargarUsuarios, setName, clearName }`), disponible dentro
de `<UserProvider>`. Si el nombre guardado ya no está en la tabla, `name` es `null` y se vuelve a pedir; mientras la
lista carga o falla no se monta la app. "Cambiar usuario" en la cabecera solo cambia la identidad local: lo guardado
antes en la base (favoritos, comentarios) sigue asociado al usuario anterior.

## Diseño

Mobile-first (breakpoints a 640, 1024 y 1440 px). Tokens de color y tipografía como variables CSS en `src/index.css`;
fuentes autoalojadas con `@fontsource-variable` (Bricolage Grotesque para títulos y precios, Figtree para el texto).
En escritorio el listado lleva un panel de filtros fijo a la izquierda; en móvil se despliega con el botón "Filtros".
El detalle es una página (`?anuncio=<fuente>:<id>`): "Volver al listado" y el botón Atrás conservan filtros, scroll y foco.
