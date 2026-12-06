---
name: ciclo-pr
description: Orquesta el ciclo completo de tareas de Jira desde la sesión principal: coger tareas de "Tareas por hacer", lanzar el agente implementador en background, lanzar el revisor, resolver hallazgos, mergear si el CI está verde, mover Jira a "In test" y limpiar worktrees y ramas. Úsala cuando el usuario pida "coge la siguiente tarea", "sigue con las tareas", o cuando un agente informe de que su PR está listo.
---

# Ciclo de PR autónomo (sesión principal)

Reglas acordadas con el usuario (2026-12-06): no revisa PRs a mano; si tras la revisión no hay problemas se mergea y se sigue con la siguiente tarea; si hay problemas o conflictos, se resuelven con agentes. Se le consulta solo para decisiones que son suyas (diseño, algo destructivo o fuera del alcance, secretos/claves que debe poner él, acciones del dashboard).

Datos de Jira (cloudId, ids de transición, JQL de la cola) en `.claude/local/jira.md`; los worktrees no ven ficheros ignorados, así que **pásalos al agente en el encargo**.

## 1. Elegir y lanzar
1. Cola: JQL de `.claude/local/jira.md`. Epics y tareas de Backlog no se cogen. Revisa enlaces "blocked by" no resueltos: no lances tareas bloqueadas.
2. Para cada tarea desbloqueada lanza el agente `implementador-jira` (`run_in_background: true`; ya trae worktree y modelo). Encargo mínimo: clave de la tarea + datos de Jira + cualquier decisión o contexto que no esté en la tarea. Puedes lanzar varias tareas en paralelo si tocan zonas distintas del código; si chocan, en serie.
3. No dupliques el trabajo del agente mientras corre.

## 2. Revisar
Cuando el implementador informe con el PR en "En revisión", lanza el agente `revisor-pr` (background) con: nº de PR, tarea y criterios de aceptación. Toda tarea que llega a "En revisión" tiene su revisión; el revisor comenta en el PR, no corrige.

## 3. Resolver hallazgos
- Sin bloqueantes y sin importantes: sigue al paso 4.
- Importantes (accesibilidad, seguridad, veracidad, regresiones) o bloqueantes: reanuda al implementador con `SendMessage` pasándole el enlace del comentario y qué arreglar, pídele push y CI verde; si el cambio es grande, vuelve a lanzar el revisor.
- Menores: arregla los baratos en la misma tanda; el resto, déjalos anotados como seguimiento en el informe.
- Conflictos con master (otra tarea mergeada antes): reanuda al implementador para que haga merge de `origin/master`, re-ejecute comprobaciones y empuje.

## 4. Mergear (solo con CI verde)
1. `gh pr checks <n>` en verde y `gh pr view <n> --json mergeStateStatus` = `CLEAN`. Un check `cancel` por `concurrency` no es un fallo, pero mira el último run real. El hook `pr_merge_gate.py` bloquea el merge si el CI no está en verde: no lo esquives.
2. `gh pr merge <n> --merge --delete-branch`.
3. Jira: tarea a "In test" (id de "Building" en `.claude/local/jira.md`).
4. `git checkout master && git pull --ff-only origin master`.
5. Limpieza (verifica antes que la rama del worktree coincide con la del PR mergeado):
   ```bash
   git worktree remove .claude/worktrees/agent-<id>      # no uses --force salvo que solo queden ficheros ignorados
   git branch -d <rama-feature> worktree-agent-<id>
   git push origin --delete <rama-feature>               # si --delete-branch no la borró
   git fetch --prune; git worktree list; git branch -a
   ```
   Nunca borres worktrees de PRs abiertos ni de agentes en marcha.
6. Si el PR cambia `web/`, Pages se despliega solo al mergear (`pages.yml`): comprueba que el run termina bien (`gh run list --workflow pages.yml --limit 1`).

## 5. Seguir
Informa en pocas líneas (qué se mergeó, hallazgos, qué queda) y coge la siguiente tarea de la cola. Si la cola está vacía, dilo y resume pendientes del usuario.

## Cosas que no hace Claude
- `gh secret set` / subir claves: lo bloquea el sistema de permisos; las pone el usuario con `! …` en el prompt (ver skill `operar-despliegue`).
- Cerrar tareas como "Finalizada": lo hace el usuario al validarlas, salvo que queden obsoletas y él lo haya aprobado.
- Reescribir historial, forzar pushes, cambiar visibilidad del repo sin que lo haya pedido.
