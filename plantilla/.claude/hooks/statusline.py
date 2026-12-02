#!/usr/bin/env python3
"""Barra de estado: modelo | gasto estimado de la sesion | % de contexto.
Campos del JSON de stdin segun code.claude.com/docs/en/statusline (model.display_name,
cost.total_cost_usd, context_window.used_percentage)."""
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    d = {}
g = lambda *k: (lambda o: o)(__import__("functools").reduce(lambda a, x: (a or {}).get(x) if isinstance(a, dict) else None, k, d))
coste = f"{float(g('cost','total_cost_usd') or 0):.2f}".replace(".", ",")  # coma decimal (es-ES)
print(f"[{g('model','display_name') or '?'}] {coste} $ · ctx {int(g('context_window','used_percentage') or 0)} %")
