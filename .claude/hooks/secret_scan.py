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
    ruta = os.path.join(
        os.environ.get("CLAUDE_PROJECT_DIR", "."), ".claude", "local", "secret_patterns.txt"
    )
    try:
        with open(ruta, encoding="utf-8") as f:
            lineas = [x.strip() for x in f if x.strip() and not x.startswith("#")]
            return {f"patrón local {i + 1}": x for i, x in enumerate(lineas)}
    except OSError:
        return {}


def git(*args, cwd=None):
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, cwd=cwd, timeout=60
    ).stdout


def main() -> int:
    try:
        datos = json.load(sys.stdin)
    except ValueError:
        return 0
    comando = (datos.get("tool_input") or {}).get("command", "")
    # `git [-C dir] [-c k=v] commit|push`, también tras ; && | saltos de línea, `env X=1`, `bash -c "…"` o comillas.
    sep = r"(?:^|[;&|(\n'\"`]\s*)(?:env\s+\S+=\S*\s+)*git((?:\s+-C\s+\S+|\s+-c\s+\S+|\s+--\S+)*)\s+"
    m_commit = re.search(sep + r"commit\b", comando)
    m_push = re.search(sep + r"push\b", comando)
    if not (m_commit or m_push):
        return 0
    opciones = (m_commit or m_push).group(1)
    d = re.search(r"-C\s+(\S+)", opciones)
    cwd = d.group(1) if d else None
    diffs = []
    # Cadenas como `git add -A && git commit`: el índice aún no refleja el `add`, así que se mira también
    # el árbol de trabajo completo (cambios y ficheros nuevos sin seguimiento) frente a HEAD.
    if m_commit and re.search(r"\bgit(?:\s+-\S+(?:\s+\S+)?)*\s+add\b", comando):
        diffs.append(git("diff", "HEAD", "-U0", cwd=cwd))
        for nuevo in git("ls-files", "-o", "--exclude-standard", cwd=cwd).splitlines():
            try:
                ruta = os.path.join(cwd or ".", nuevo)
                if os.path.getsize(ruta) < 1_000_000:
                    with open(ruta, encoding="utf-8", errors="ignore") as f:
                        diffs.append(f"+++ b/{nuevo}\n" + "".join("+" + x for x in f))
            except OSError:
                pass
    if m_commit:
        diffs.append(git("diff", "--cached", "-U0", cwd=cwd))
        if re.search(r"\s-\w*a\w*\b|--all\b", comando):  # commit -a / -am
            diffs.append(git("diff", "-U0", cwd=cwd))
    if m_push:
        # commits locales que aún no están en ningún remoto (vale con o sin upstream)
        diffs.append(git("log", "-p", "-U0", "HEAD", "--not", "--remotes", cwd=cwd))
    pats = {**GENERICOS, **patrones_locales()}
    hallazgos, fichero = [], "?"
    # También la propia línea de comandos (mensaje -m, variables inline): quedaría en el historial y en logs.
    for nombre, pat in pats.items():
        try:
            if re.search(pat, comando):
                hallazgos.append(f"(línea de comandos): {nombre}")
        except re.error:
            pass
    for linea in "\n".join(diffs).splitlines():
        if linea.startswith("+++ b/"):
            fichero = linea[6:]
        elif linea.startswith("+") and not linea.startswith("+++"):
            for nombre, pat in pats.items():
                try:
                    if re.search(pat, linea):
                        hallazgos.append(f"{fichero}: {nombre}")
                except re.error:
                    print(
                        f"secret_scan: expresión inválida en {nombre}; revísala en .claude/local/secret_patterns.txt",
                        file=sys.stderr,
                    )
                    return 2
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
    try:
        sys.exit(main())
    except Exception as e:  # falla cerrado
        print(
            f"secret_scan: error inesperado ({type(e).__name__}); no se sube hasta poder comprobarlo.",
            file=sys.stderr,
        )
        sys.exit(2)
