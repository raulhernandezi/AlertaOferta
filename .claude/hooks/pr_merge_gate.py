#!/usr/bin/env python3
"""PreToolUse (Bash): bloquea `gh pr merge` si el CI del PR no está en verde.

Entrada: JSON del hook por stdin. Salida: exit 2 + motivo en stderr para bloquear; exit 0 para dejar pasar.
Falla cerrado: si no se puede consultar el CI, no se mergea.
"""

import json
import re
import subprocess
import sys


def main() -> int:
    try:
        datos = json.load(sys.stdin)
    except ValueError:
        return 0
    comando = (datos.get("tool_input") or {}).get("command", "")
    # Atajos por la API de GitHub para mergear: no se pueden comprobar, se rechazan.
    if re.search(r"\bgh\s+api\b[^\n;&|]*pulls/\d+/merge", comando):
        print(
            "pr_merge_gate: no mergees por `gh api`; usa `gh pr merge <n>` para que se compruebe el CI.",
            file=sys.stderr,
        )
        return 2
    # `gh [opciones] pr merge`, también tras ; && | saltos de línea, `bash -c "…"` o comillas. No salta con
    # `echo gh pr merge` (la palabra gh debe abrir el comando).
    m = re.search(
        r"(?:^|[;&|(\n'\"`]\s*)(?:env\s+\S+=\S*\s+)*gh(?:\s+-{1,2}\S+(?:\s+[^\s-]\S*)?)*\s+pr\s+merge\b([^;&|\n'\"`]*)",
        comando,
    )
    if not m:
        return 0
    args = m.group(1).split()
    con_valor = {
        "--body",
        "-b",
        "--body-file",
        "-F",
        "--subject",
        "-t",
        "--match-head-commit",
        "-R",
        "--repo",
    }
    numero = None
    for i, a in enumerate(args):
        if a.isdigit() and not (i > 0 and args[i - 1] in con_valor):
            numero = a
            break
        if "/pull/" in a:
            numero = a
            break
    if numero is None:
        r = subprocess.run(
            ["gh", "pr", "view", "--json", "number", "-q", ".number"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        numero = r.stdout.strip() or None
    if numero is None:
        print(
            "pr_merge_gate: indica el número del PR en `gh pr merge <n>` para poder comprobar el CI.",
            file=sys.stderr,
        )
        return 2
    # Esta versión de gh no soporta --json en `pr checks`: se lee la salida tabulada (nombre, estado, duración, url).
    r = subprocess.run(["gh", "pr", "checks", numero], capture_output=True, text=True, timeout=60)
    checks = []
    for linea in r.stdout.splitlines():
        campos = linea.split("\t")
        if len(campos) >= 2 and campos[1].strip():
            checks.append({"name": campos[0].strip(), "bucket": campos[1].strip()})
    if not checks:
        print(
            f"pr_merge_gate: no se pudo leer el CI del PR #{numero} ({r.stderr.strip() or 'sin checks'}). No se mergea.",
            file=sys.stderr,
        )
        return 2
    malos = [
        f"{c['name']}: {c['bucket']}" for c in checks if c["bucket"] not in ("pass", "skipping")
    ]
    if malos:
        print(
            f"pr_merge_gate: el PR #{numero} NO tiene el CI en verde ({'; '.join(malos)}). "
            "Espera o arregla; si es un run `cancel` por concurrency, relanza el check y vuelve a mirar.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # falla cerrado: Claude Code solo bloquea con exit 2
        print(
            f"pr_merge_gate: error inesperado ({type(e).__name__}); no se mergea hasta poder comprobar el CI.",
            file=sys.stderr,
        )
        sys.exit(2)
