#!/usr/bin/env python
"""QA headless sous QGIS RÉEL (PyQGIS) : compatibilité d'import de tous les
modules du plugin + exécution des tests outils embarqués.

Usage (sur le runner, après install de qgis) :
    QT_QPA_PLATFORM=offscreen python3 scripts/qa_headless.py
Sortie : qa-out/qa_headless.log + code retour non nul si un module casse.
"""
import importlib
import os
import subprocess
import sys
import traceback

OUT = "qa-out"
os.makedirs(OUT, exist_ok=True)

# Le plugin est installé dans le profil QGIS (comme un utilisateur) ;
# on l'importe depuis là pour tester le paquet réellement chargé.
PROFILE = os.path.expanduser(
    "~/.local/share/QGIS/QGIS3/profiles/default/python/plugins"
)
REPO = os.getcwd()
PLUGIN_ROOT = PROFILE if os.path.isdir(os.path.join(PROFILE, "DrillMaster")) else REPO
sys.path.insert(0, PLUGIN_ROOT)

failures = []
checked = 0

for pkg in ("DrillMaster.core", "DrillMaster.ui", "DrillMaster"):
    if pkg == "DrillMaster":
        mods = ["DrillMaster"]
    else:
        base = os.path.join(PLUGIN_ROOT, *pkg.split("."))
        mods = [
            f"{pkg}.{f[:-3]}"
            for f in sorted(os.listdir(base))
            if f.endswith(".py") and f != "__init__.py"
        ]
    for mod in mods:
        checked += 1
        try:
            importlib.import_module(mod)
            print(f"IMPORT OK   {mod}", flush=True)
        except Exception as exc:  # compatibilité réelle : on journalise tout
            failures.append((mod, repr(exc)))
            print(f"IMPORT FAIL {mod}: {exc!r}", flush=True)
            traceback.print_exc()

# Tests outils embarqués dans le plugin, sous le vrai PyQt5 de QGIS
tests_dir = os.path.join(PLUGIN_ROOT, "DrillMaster", "tools")
core_dir = os.path.join(PLUGIN_ROOT, "DrillMaster", "core")
env = dict(os.environ, PYTHONPATH=core_dir, QT_QPA_PLATFORM="offscreen")
for test in sorted(f for f in os.listdir(tests_dir) if f.startswith("test_")):
    proc = subprocess.run(
        [sys.executable, os.path.join(tests_dir, test)],
        capture_output=True, text=True, env=env, timeout=300,
    )
    status = "OK" if proc.returncode == 0 else f"FAIL({proc.returncode})"
    print(f"TOOL TEST {status} {test}", flush=True)
    if proc.returncode != 0:
        failures.append((test, proc.stderr[-800:]))
        print(proc.stdout[-1500:], flush=True)
        print(proc.stderr[-1500:], flush=True)

# Audit statique Qt embarqué dans le plugin
try:
    from DrillMaster.core.ui_audit import audit_ui_connections
    from pathlib import Path
    paths = sorted(Path(PLUGIN_ROOT, "DrillMaster").rglob("*.py"))
    issues = audit_ui_connections(paths)
    print(f"UI AUDIT : {len(paths)} fichiers, {len(issues)} alerte(s)", flush=True)
    for i in issues:
        print(f"  [{i.code}] {i.file}:{i.line} — {i.message}", flush=True)
except Exception as exc:
    failures.append(("ui_audit", repr(exc)))
    print(f"UI AUDIT FAIL: {exc!r}", flush=True)

print(f"\nBILAN : {checked} modules importés, {len(failures)} échec(s)", flush=True)
sys.exit(1 if failures else 0)
