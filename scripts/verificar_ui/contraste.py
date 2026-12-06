#!/usr/bin/env python3
"""Ratios de contraste WCAG. Lee de stdin líneas `nombre #fg #bg` y marca las que no llegan a 4.5 (texto) / 3 (componentes).

Uso: printf 'texto #14202b #eceeea\nborde-input #6b7771 #ffffff\n' | python3 scripts/verificar_ui/contraste.py
"""

import sys


def lum(h: str) -> float:
    h = h.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a: str, b: str) -> float:
    x, y = sorted([lum(a), lum(b)], reverse=True)
    return (x + 0.05) / (y + 0.05)


for linea in sys.stdin.read().strip().splitlines():
    nombre, fg, bg = linea.split()
    r = ratio(fg, bg)
    marca = "OK texto" if r >= 4.5 else ("OK componente (>=3)" if r >= 3 else "FALLA")
    print(f"{nombre:34s} {fg} vs {bg}: {r:5.2f}  {marca}")
