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
    # Solo `gh pr merge` como comando (no dentro de un echo o un grep).
    m = re.search(r"(?:^|[;&|(]\s*|&&\s*)gh\s+pr\s+merge\b([^;&|]*)", comando)
    if not m:
        return 0
    args = m.group(1).split()
    numero = next((a for a in args if a.isdigit()), None)
    if numero is None:
        r = subprocess.run(["gh", "pr", "view", "--json", "number", "-q", ".number"], capture_output=True, text=True)
        numero = r.stdout.strip() or None
    if numero is None:
        print("pr_merge_gate: indica el número del PR en `gh pr merge <n>` para poder comprobar el CI.", file=sys.stderr)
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
    malos = [f"{c['name']}: {c['bucket']}" for c in checks if c["bucket"] not in ("pass", "skipping")]
    if malos:
        print(
            f"pr_merge_gate: el PR #{numero} NO tiene el CI en verde ({'; '.join(malos)}). "
            "Espera o arregla; si es un run `cancel` por concurrency, relanza el check y vuelve a mirar.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
