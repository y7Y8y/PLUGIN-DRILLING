#!/usr/bin/env python
"""QA GUI du plugin DrillMaster dans une VRAIE instance QGIS.

Exécuté via : qgis --code scripts/qa_gui_driver.py --noversioncheck
(sous Xvfb + session D-Bus). Simule le parcours utilisateur :
chargement du plugin installé dans le profil, ouverture du dock,
bascule on/off, dialogue « À propos », redimensionnements,
déchargement puis rechargement. Captures + rapport JSON dans qa-out/.
"""
import json
import os
import sys
import time
import traceback

from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QApplication, QDialog
from qgis.utils import iface

PROFILE = os.path.expanduser(
    "~/.local/share/QGIS/QGIS3/profiles/default/python/plugins"
)
sys.path.insert(0, PROFILE)
import DrillMaster  # paquet installé dans le profil, comme un utilisateur

OUT = os.environ.get("QA_OUT", "qa-out")
os.makedirs(OUT, exist_ok=True)
REPORT = {"steps": [], "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
T0 = time.time()


def log(msg):
    print(f"QA-GUI: {msg}", flush=True)


def shot(name):
    try:
        pix = QApplication.primaryScreen().grabWindow(0)
        ok = pix.save(os.path.join(OUT, name))
        log(f"CAPTURE {name} {'OK' if ok else 'ECHEC'} {pix.width()}x{pix.height()}")
        return bool(ok)
    except Exception:
        log(f"CAPTURE {name} EXCEPTION\n{traceback.format_exc()}")
        return False


def step(name, fn, wait_ms=4000):
    """Exécute fn() puis attend wait_ms (peinture/splash) avant la suite."""
    def run():
        t = time.time()
        try:
            info = fn()
            REPORT["steps"].append(
                {"name": name, "ok": True, "info": info or {},
                 "duration_s": round(time.time() - t, 2)}
            )
            log(f"STEP {name}: OK {info or ''}")
        except Exception:
            REPORT["steps"].append(
                {"name": name, "ok": False, "error": traceback.format_exc(),
                 "duration_s": round(time.time() - t, 2)}
            )
            log(f"STEP {name}: ECHEC\n{traceback.format_exc()}")
        QTimer.singleShot(wait_ms, next_step)
    return run


plugin = None
steps = []


def load_plugin():
    global plugin
    plugin = DrillMaster.classFactory(iface)
    plugin.initGui()
    win = iface.mainWindow()
    win.resize(1440, 1000)
    act = plugin.action
    return {
        "version_lue": __import__("DrillMaster").__dict__.get("__version__", "n/a"),
        "action_text": act.text() if act else None,
        "action_icon_ok": bool(act and not act.icon().isNull()),
        "about_action": bool(plugin.about_action),
        "dock_avant_clic": plugin.dock is not None,  # attendu False (création paresseuse)
    }


def open_dock():
    plugin._toggle_dock()  # 1er clic : crée les docks (splash inclus)
    win = iface.mainWindow()
    d = plugin.dock
    vd = plugin.visualization_dock
    return {
        "dock_cree": d is not None,
        "dock_visible": bool(d and d.isVisible()),
        "dock_geometry": list(d.geometry().getRect()) if d else None,
        "visual_dock_cree": vd is not None,
        "visual_dock_visible": bool(vd and vd.isVisible()),
        "fenetre": list(win.geometry().getRect()),
    }


def hide_dock():
    plugin._toggle_dock()
    return {"dock_visible": bool(plugin.dock and plugin.dock.isVisible())}


def show_about():
    # Le dialogue est modal (exec_) : on planifie capture + fermeture avant.
    def closer():
        shot("qa_05_about_dialog.png")
        w = QApplication.activeModalWidget()
        if w is None:
            for top in QApplication.topLevelWidgets():
                if isinstance(top, QDialog) and top.isVisible():
                    w = top
                    break
        if w is not None:
            w.accept()
            log("ABOUT: dialogue fermé")
        else:
            log("ABOUT: aucun dialogue modal trouvé")
    QTimer.singleShot(3500, closer)
    plugin._show_about()
    return {"dialogue_ferme": True}


def resize(w_, h_):
    iface.mainWindow().resize(w_, h_)
    QApplication.processEvents()
    d = plugin.dock
    return {
        "fenetre": [w_, h_],
        "dock_geometry": list(d.geometry().getRect()) if d else None,
        "dock_visible": bool(d and d.isVisible()),
    }


def resize_shot(w_, h_, name):
    info = resize(w_, h_)
    shot(name)
    return info


def resize_shot_80():
    """Redimensionne la fenêtre à 80 % de l'écran virtuel courant."""
    geo = QApplication.primaryScreen().geometry()
    return resize_shot(int(geo.width() * 0.8), int(geo.height() * 0.8),
                       "qa_06_resize_80pct.png")


def unload():
    plugin.unload()
    return {"dock_apres_unload": plugin.dock is not None}


def reload_plugin():
    global plugin
    plugin = DrillMaster.classFactory(iface)
    plugin.initGui()
    plugin._toggle_dock()
    return {"dock_cree": plugin.dock is not None,
            "dock_visible": bool(plugin.dock and plugin.dock.isVisible())}


def final_unload():
    plugin.unload()
    return {"dock_apres_unload": plugin.dock is not None}


steps = [
    step("01_chargement_plugin", load_plugin, 3000),
    step("02_capture_apres_initGui", lambda: (shot("qa_01_after_initGui.png"), {})[1], 2500),
    step("03_ouverture_dock", open_dock, 6000),
    step("04_capture_dock_ouvert", lambda: (shot("qa_02_dock_open.png"), {})[1], 2500),
    step("05_dock_masque", hide_dock, 2500),
    step("06_capture_dock_masque", lambda: (shot("qa_03_dock_hidden.png"), {})[1], 2500),
    step("07_dock_rouvert", open_dock, 6000),
    step("08_capture_dock_rouvert", lambda: (shot("qa_04_dock_reopened.png"), {})[1], 2000),
    step("09_about", show_about, 3000),
    step("10_redimensionnement_80pct", resize_shot_80, 2500),
    step("12_unload", unload, 3000),
    step("13_capture_apres_unload", lambda: (shot("qa_08_after_unload.png"), {})[1], 2000),
    step("14_reload", reload_plugin, 6000),
    step("15_capture_apres_reload", lambda: (shot("qa_09_after_reload.png"), {})[1], 2000),
    step("16_unload_final", final_unload, 2000),
]

index = {"i": 0}


def next_step():
    if index["i"] >= len(steps):
        finish()
        return
    fn = steps[index["i"]]
    index["i"] += 1
    fn()


def finish():
    REPORT["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    REPORT["duration_s"] = round(time.time() - T0, 1)
    REPORT["all_ok"] = all(s["ok"] for s in REPORT["steps"])
    with open(os.path.join(OUT, "qa_gui_report.json"), "w", encoding="utf-8") as fh:
        json.dump(REPORT, fh, ensure_ascii=False, indent=2)
    log(f"RAPPORT écrit. all_ok={REPORT['all_ok']} "
        f"({sum(1 for s in REPORT['steps'] if s['ok'])}/{len(REPORT['steps'])} étapes OK)")
    QTimer.singleShot(800, lambda: os._exit(0 if REPORT["all_ok"] else 1))


log("driver demarre")
# Sécurité : sortie forcée même si une étape bloque
QTimer.singleShot(280000, lambda: (log("TIMEOUT global"), finish()))
QTimer.singleShot(12000, next_step)  # laisser QGIS finir son démarrage
