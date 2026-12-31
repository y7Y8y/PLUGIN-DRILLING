#!/usr/bin/env python
"""Audit d'architecture du plugin DrillMaster (AST, sans dépendance QGIS).

Mesure : tailles, graphe d'imports interne, modules jamais importés,
classes géantes, fonctions dupliquées, dispersion de l'état (QSettings),
candidats de fusion évidents.
"""
import ast
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "DrillMaster")
files = sorted(ROOT.rglob("*.py"))
files = [f for f in files if "__pycache__" not in f.parts]

mod_of = {}
info = {}
for f in files:
    rel = f.relative_to(ROOT.parent).with_suffix("")
    mod = ".".join(rel.parts)
    mod_of[mod] = f
    src = f.read_text(encoding="utf-8")
    tree = ast.parse(src)
    loc = len(src.splitlines())
    classes = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            classes[node.name] = (node.end_lineno or node.lineno) - node.lineno
    funcs = {
        n.name
        for n in ast.walk(tree)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module.startswith("DrillMaster") or node.level:
                imports.add(node.module)
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name.startswith("DrillMaster"):
                    imports.add(a.name)
    qsettings = src.count("QSettings")
    info[mod] = {
        "loc": loc, "classes": classes, "funcs": funcs,
        "imports": imports, "qsettings": qsettings, "file": f,
    }

# --- Graphe : qui importe quoi (résolution approximative des imports relatifs)
imported_by = Counter()
for mod, d in info.items():
    pkg = mod.rsplit(".", 1)[0]
    for imp in d["imports"]:
        target = imp
        if imp.startswith("DrillMaster"):
            target = imp
        else:  # relatif : on rattache au paquet courant
            target = f"{pkg}.{imp}" if imp else pkg
        # normalise : DrillMaster.ui.x vs DrillMaster.x
        for cand in (target, target.replace("DrillMaster.ui.", "DrillMaster."),
                     target.replace("DrillMaster.core.", "DrillMaster.")):
            if cand in info and cand != mod:
                imported_by[cand] += 1
                break

print(f"=== INVENTAIRE : {len(files)} fichiers, "
      f"{sum(d['loc'] for d in info.values())} lignes ===\n")

print("--- Top 15 fichiers par taille ---")
for mod, d in sorted(info.items(), key=lambda kv: -kv[1]["loc"])[:15]:
    print(f"  {d['loc']:>7} L  {mod}")

print("\n--- Top 10 classes par taille (dieu-objets) ---")
all_classes = []
for mod, d in info.items():
    for c, size in d["classes"].items():
        all_classes.append((size, c, mod))
for size, c, mod in sorted(all_classes, reverse=True)[:10]:
    print(f"  {size:>6} L  {c}  ({mod})")

print("\n--- Modules JAMAIS importés par un autre module (candidats morts) ---")
dead = [m for m in info if imported_by[m] == 0 and not m.endswith("__init__")
        and not m.endswith("drillmaster")]
for m in sorted(dead):
    print(f"  {info[m]['loc']:>6} L  {m}")

print("\n--- Familles de modules parallèles (redondance probable) ---")
fam = defaultdict(list)
for mod in info:
    parts = mod.split(".")
    name = parts[-1]
    stem = name.split("_")[0] if "_" in name else name
    base = "_".join(name.split("_")[:2])
    fam[base].append(mod)
for base, mods in sorted(fam.items()):
    if len(mods) >= 3:
        total = sum(info[m]["loc"] for m in mods)
        print(f"  {base}* : {len(mods)} modules, {total} L -> {', '.join(m.split('.')[-1] for m in sorted(mods))}")

print("\n--- Fonctions définies dans plusieurs modules (duplication de logique) ---")
where = defaultdict(list)
for mod, d in info.items():
    for fn in d["funcs"]:
        if not fn.startswith("__"):
            where[fn].append(mod)
dups = {fn: mods for fn, mods in where.items() if len(mods) >= 3}
for fn, mods in sorted(dups.items(), key=lambda kv: -len(kv[1]))[:15]:
    print(f"  {fn}() x{len(mods)} : {', '.join(m.split('.')[-1] for m in mods[:6])}")

print("\n--- Dispersion de l'état : usages de QSettings par fichier ---")
for mod, d in sorted(info.items(), key=lambda kv: -kv[1]["qsettings"])[:10]:
    if d["qsettings"]:
        print(f"  {d['qsettings']:>3}x  {mod}")

print("\n--- Détection de cycles d'imports (approchée, paquets) ---")
pkg_deps = defaultdict(set)
for mod, d in info.items():
    pkg = mod.rsplit(".", 1)[0]
    for imp in d["imports"]:
        ipkg = imp.rsplit(".", 1)[0] if "." in imp else imp
        if ipkg.startswith("DrillMaster") and ipkg != pkg:
            pkg_deps[pkg].add(ipkg)
            pkg_deps[ipkg]  # ensure key
# DFS simple
color = {}
cycles = []

def dfs(u, path):
    color[u] = 1
    for v in pkg_deps.get(u, ()):
        if color.get(v) == 1:
            cycles.append(path[path.index(u):] + [v] if u in path else [u, v])
        elif color.get(v, 0) == 0:
            dfs(v, path + [v])
    color[u] = 2

for pkg in list(pkg_deps):
    if color.get(pkg, 0) == 0:
        dfs(pkg, [pkg])
print(f"  cycles détectés : {len(cycles)}")
for c in cycles[:5]:
    print("   ", " -> ".join(c))
