---
name: jira-tarea
description: Flujo del IMPLEMENTADOR para una tarea de Jira del proyecto AO: rama desde master, tarea a "En curso", implementar con tests, PR a master y tarea a "En revisión". Termina con el PR abierto; no revisa ni mergea (eso lo hace la skill ciclo-pr). Úsala al trabajar en una tarea o error sacado de Jira (p. ej. "AO-4", "trabaja en la tarea X").
---

# Trabajar en una tarea de Jira (implementador)

Los datos del sitio de Jira (URL, cloudId, ids de transición) **no están en el repo**: léelos de `.claude/local/jira.md` (ignorado por git). Si trabajas en un worktree de agente ese fichero no existe: te los pasa el orquestador en el encargo. Si no los tienes, pídelos; no los inventes ni los escribas en ningún fichero versionado.

Quién hace qué: tú implementas hasta dejar el PR abierto y la tarea en "En revisión". La revisión (agente `revisor-pr`), el merge y el cierre los hace la skill `ciclo-pr` desde la sesión principal.

## Qué tareas coger

Solo las que estén en "Tareas por hacer". Las de "Backlog" están aún en definición: **nunca las cojas**. Si el usuario no da clave, busca con `searchJiraIssuesUsingJql` la cola indicada en `.claude/local/jira.md` y coge la primera (mayor prioridad, más antigua); si hay varias, lista las demás. Si no hay ninguna, dilo y termina sin crear ramas. Si el usuario pide una clave concreta que está en Backlog, avísale y no la inicies.

## 0. Leer la tarea
`getJiraIssue`: clave, resumen, tipo, descripción y criterios de aceptación. Si es ambigua y no se deduce la interpretación más probable, pregunta antes de seguir. Si choca con una decisión ya tomada (consulta la memoria `pisos-baratos-decisions` y `CLAUDE.md`), párate y explícalo.

## 1. Rama desde master actualizada
```bash
git status --short            # cambios sin commitear del usuario: avisa, no los pises
git fetch origin && git checkout -b <prefijo>/<CLAVE>-<Nombre_tarea> origin/master
```
(En un worktree de agente la rama de trabajo ya existe: créala desde `origin/master` igualmente.)
- Prefijo `fix` si el tipo es Error/Bug; `feature` en cualquier otro caso.
- Nombre: resumen con espacios → `_`, sin tildes ni caracteres especiales (solo letras, números, `_` y `-`). Ejemplo: `feature/AO-4-Tarea_Prueba`.
- Si la rama ya existe, cámbiate a ella.

## 2. Tarea a "En curso"
`transitionJiraIssue` con el id de "En curso" de `.claude/local/jira.md`. Si no existe, dilo y continúa.

## 3. Implementar
- Respeta `CLAUDE.md` (español de cara al usuario, tests sin red, `SupabaseStorage` como única persistencia, la service key nunca en `web/`).
- Comprobaciones según lo que toques:
  - Python: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`
  - `web/`: `cd web && npm ci && npm run lint && npm test && npm run build`
- Nunca pongas claves ni la URL real de Supabase en el repo: placeholders. Los hooks de `.claude/hooks/` bloquean commits/pushes con secretos.
- Commits `AO-4: <descripción>` terminando con la línea `Co-Authored-By` indicada por el sistema.
- Skills útiles: `cambiar-esquema` (tocar `supabase/schema.sql`), `anadir-fuente` (nuevo portal), `verificar-ui` (cambios visuales).

## 4. Pull request hacia master
```bash
git push -u origin <rama>
gh pr create --base master --head <rama> --title "<CLAVE>: <resumen>" --body "<descripción>"
```
Cuerpo en español: enlace a la tarea (la URL sale de `.claude/local/jira.md`, no la copies a ficheros del repo), cambios, cómo se probó, y la línea de atribución del sistema (`🤖 Generated with [Claude Code](https://claude.com/claude-code)`). **Nunca mergees.** Espera `gh pr checks <n>` en verde y arregla lo que falle.

## 5. Tarea a "En revisión"
Transición correspondiente; opcionalmente un comentario en Jira con el enlace al PR.

## Informe final
URL del PR, qué cambió, decisiones tomadas, qué verificaste de verdad (comandos y resultado) y qué NO pudiste verificar.
