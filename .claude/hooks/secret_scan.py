#!/usr/bin/env python3
"""PreToolUse (Bash): rechaza `git commit` / `git push` si lo que se sube contiene claves o secretos.

Mira solo las líneas AÑADIDAS (diff). Nunca imprime el valor encontrado, solo fichero y tipo.
Patrones genéricos aquí; los específicos del proyecto (p. ej. el ref de Supabase) van en
`.claude/local/secret_patterns.txt` (ignorado por git, una expresión regular por línea).
"""
import json
import os
import re
import subprocess
import sys

GENERICOS = {
    "clave publishable de Supabase": r"sb_publishable_[A-Za-z0-9_-]{10,}",
    "clave secret de Supabase": r"sb_secret_[A-Za-z0-9_-]{10,}",
    "JWT (anon/service_role de Supabase)": r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    "token de bot de Telegram": r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b",
    "clave privada": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "token de GitHub": r"\b(?:ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}",
}


def patrones_locales():
    ruta = os.path.join(os.environ.get("CLAUDE_PROJECT_DIR", "."), ".claude", "local", "secret_patterns.txt")
    try:
        with open(ruta, encoding="utf-8") as f:
            return {"patrón local": l.strip() for l in f if l.strip() and not l.startswith("#")}
    except OSError:
        return {}


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout


def main() -> int:
    try:
        datos = json.load(sys.stdin)
    except ValueError:
        return 0
    comando = (datos.get("tool_input") or {}).get("command", "")
    es_commit = re.search(r"(?:^|[;&|(]\s*|&&\s*)git\s+(?:-C\s+\S+\s+)?commit\b", comando)
    es_push = re.search(r"(?:^|[;&|(]\s*|&&\s*)git\s+(?:-C\s+\S+\s+)?push\b", comando)
    if not (es_commit or es_push):
        return 0
    diffs = []
    if es_commit:
        diffs.append(git("diff", "--cached", "-U0"))
        if re.search(r"\s-\w*a\w*\b|--all\b", comando):  # commit -a / -am
            diffs.append(git("diff", "-U0"))
    if es_push:
        base = "@{u}" if git("rev-parse", "--abbrev-ref", "@{u}").strip() else "origin/master"
        diffs.append(git("log", "-p", "-U0", f"{base}..HEAD"))
    pats = {**GENERICOS, **patrones_locales()}
    hallazgos, fichero = [], "?"
    for linea in "\n".join(diffs).splitlines():
        if linea.startswith("+++ b/"):
            fichero = linea[6:]
        elif linea.startswith("+") and not linea.startswith("+++"):
            for nombre, pat in pats.items():
                if re.search(pat, linea):
                    hallazgos.append(f"{fichero}: {nombre}")
    if hallazgos:
        únicos = sorted(set(hallazgos))
        print(
            "secret_scan: se detectaron posibles secretos en lo que se va a subir (valores no mostrados):\n  - "
            + "\n  - ".join(únicos)
            + "\nQuítalos del código (usa placeholders y variables de entorno) y vuelve a intentarlo.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
