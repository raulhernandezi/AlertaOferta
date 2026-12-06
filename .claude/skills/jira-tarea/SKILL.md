---
name: jira-tarea
description: Flujo para trabajar en una tarea de Jira (rama desde master, mover a In Progress, implementar, abrir merge request y mover a In Review). Úsala siempre que vayas a trabajar en una tarea o error sacado de Jira (p. ej. "AO-4", "trabaja en la tarea X de Jira").
---

# Trabajar en una tarea de Jira

Sigue estos pasos en orden cada vez que trabajes en una tarea extraída de Jira.
Site de Jira: `https://rhzdigitalagencia.atlassian.net` (cloudId `249c785f-9798-4574-8f9b-671515901597`, proyecto `AO`).

## Qué tareas coger

Solo se trabaja en tareas que estén en la columna **To Do** (en este Jira se llama "Tareas por hacer"). La columna **Backlog** son tareas que el usuario aún está definiendo: **nunca las cojas**, aunque estén asignadas al usuario.

No hay avisos automáticos: la skill se ejecuta cuando el usuario lo pide (p. ej. "coge la siguiente tarea de To Do"). Si no indica una clave concreta, busca con `searchJiraIssuesUsingJql`:

```
project = AO AND status = "Tareas por hacer" AND assignee = currentUser() ORDER BY priority DESC, created ASC
```

- Si hay varias, coge la primera (mayor prioridad, más antigua) y lista las demás al usuario.
- Si no hay ninguna, dilo y termina sin crear ramas.
- Si el usuario indica una clave concreta (p. ej. "AO-7") pero la tarea está en Backlog, no la inicies: avísale de que aún no está en To Do.

## 0. Leer la tarea

Obtén la tarea con `getJiraIssue` (o `searchJiraIssuesUsingJql`) y anota: clave (`AO-4`), resumen, tipo de incidencia, descripción y criterios de aceptación.
Si la descripción es ambigua y no se puede deducir la interpretación más probable, pregunta al usuario antes de seguir.

## 1. Crear la rama desde master actualizada

```bash
git status --short            # si hay cambios sin commitear del usuario, avisa y no los pises
git checkout master
git pull --ff-only origin master
git checkout -b <prefijo>/<CLAVE>-<Nombre_tarea>
```

- **Prefijo**: `fix` si el tipo de incidencia es **Error / Bug**; `feature` en cualquier otro caso (**Tarea**, Historia, etc.).
- **Nombre**: el resumen de la tarea con espacios → `_`, sin tildes ni caracteres especiales (solo letras, números, `_` y `-`), conservando mayúsculas iniciales.
  Ejemplo: tarea `AO-4` "Tarea Prueba" (tipo Tarea) → `feature/AO-4-Tarea_Prueba`.
- Si la rama ya existe, cámbiate a ella en vez de recrearla.

## 2. Mover la tarea a "In Progress"

1. Obtén las transiciones disponibles de la incidencia (`getTransitionsForJiraIssue` vía `discover`/`executeRead` si no es una herramienta directa).
2. Elige la que lleve a **In Progress**. Este Jira está en español, así que el nombre real puede ser "En curso", "En progreso" o similar: elige por el nombre más parecido o por categoría de estado "En curso"/"In Progress".
3. Aplícala con `transitionJiraIssue`.
4. Si no existe tal transición, dilo al usuario y continúa.

## 3. Trabajar en la tarea

- Haz los cambios en la rama creada, respetando `CLAUDE.md` (texto de cara al usuario en español, tests sin red, etc.).
- Ejecuta `uv run pytest` y `uv run ruff check . && uv run ruff format .` antes de dar la tarea por terminada. Si algo falla, arréglalo o repórtalo.
- Haz commits con el mensaje empezando por la clave: `AO-4: <descripción>`, terminando con la línea de atribución indicada por el sistema (`Co-Authored-By: ...`).

## 4. Crear la merge request (pull request) hacia master

```bash
git push -u origin <rama>
gh pr create --base master --head <rama> --title "<CLAVE>: <resumen>" --body "<descripción>"
```

- El cuerpo incluye: enlace a la tarea de Jira, resumen de los cambios y cómo se probó. Termínalo con la línea de atribución indicada por el sistema (`🤖 Generated with [Claude Code](https://claude.com/claude-code)`).
- **Nunca hagas merge** de la PR.
- Si no hay remoto o `gh` no está autenticado, díselo al usuario en vez de improvisar otro método.

## 5. Mover la tarea a "In Review"

Igual que el paso 2, pero a **In Review** (puede llamarse "En revisión"). Opcionalmente añade un comentario en Jira con el enlace a la PR (`addOrEditJiraIssueComment`).

## 6. Revisión por otro agente (plugin `code-review`)

Cuando la tarea ya esté en "In Review" y la PR creada, lanza **otro agente** que la revise. No revises tú mismo tu propio código: la idea es una segunda opinión con contexto limpio.

Usa la herramienta `Agent` (`subagent_type: "general-purpose"`) con un prompt autocontenido, por ejemplo:

```
Revisa la pull request <URL o nº> del repositorio actual (rama <rama> → master) usando la skill
`code-review:code-review` (Skill tool, args: el número o URL de la PR). La tarea de Jira es <CLAVE>: <resumen>
(<criterios de aceptación>). Comprueba además que la PR cumple lo que pide la tarea y las reglas de CLAUDE.md.
Publica los hallazgos como comentarios en la PR (--comment). No modifiques código, no hagas merge y no cambies
el estado de la tarea en Jira. Devuelve la lista de hallazgos ordenada por gravedad (archivo:línea, problema,
escenario de fallo) o "sin hallazgos".
```

- El revisor **publica los hallazgos como comentarios en la PR**: invoca el plugin con `--comment` (`code-review:code-review` con args `<PR> --comment`). El usuario revisará la PR junto a esos comentarios.
- Cuando el agente termine, resume al usuario sus hallazgos y di cuántos comentarios dejó en la PR. **No corrijas nada por tu cuenta**: espera a que el usuario te indique qué cambios hacer. Cuando lo haga, aplícalos en la misma rama (nuevo commit, push). La tarea sigue en "In Review" mientras tanto.
- No muevas la tarea a "Done" ni hagas merge: eso lo decide el usuario.

## Informe final

Resume al usuario: rama creada, PR (enlace), estado final de la tarea en Jira, resultado de la revisión del agente `code-review`, y cualquier paso omitido o que falló.
