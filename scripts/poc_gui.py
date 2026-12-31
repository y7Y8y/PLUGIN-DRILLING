#!/usr/bin/env python
"""PoC : ouvre la vraie interface QGIS, charge une couche, capture la fenêtre.

Exécuté via : qgis --code scripts/poc_gui.py --noversioncheck
(sous Xvfb + session D-Bus). `iface` est fourni par QGIS.
La capture grabWindow(0) est l'écran réel du serveur X virtuel.
"""
import os
import sys
import traceback

print("POC-GUI: script demarre", flush=True)

try:
    from qgis.PyQt.QtCore import QTimer
    from qgis.PyQt.QtGui import QColor
    from qgis.PyQt.QtWidgets import QApplication
    from qgis.core import (
        QgsFeature,
        QgsGeometry,
        QgsPointXY,
        QgsProject,
        QgsRectangle,
        QgsVectorLayer,
    )
    from qgis.utils import iface

    win = iface.mainWindow()
    win.setWindowTitle("QGIS PoC — Arena QA")
    win.resize(1440, 1000)
    print("POC-GUI: fenetre principale obtenue", flush=True)

    layer = QgsVectorLayer(
        "Polygon?crs=EPSG:4326&field=nom:string(20)", "poc-gui", "memory"
    )
    feat = QgsFeature()
    feat.setGeometry(
        QgsGeometry.fromPolygonXY(
            [[
                QgsPointXY(-4.6, 5.0),
                QgsPointXY(-3.4, 5.0),
                QgsPointXY(-4.0, 6.1),
                QgsPointXY(-4.6, 5.0),
            ]]
        )
    )
    feat.setAttributes(["Côte d'Ivoire"])
    layer.dataProvider().addFeatures([feat])
    layer.updateExtents()
    QgsProject.instance().addMapLayer(layer)

    canvas = iface.mapCanvas()
    ext = layer.extent()
    canvas.setExtent(
        QgsRectangle(
            ext.xMinimum() - 0.3,
            ext.yMinimum() - 0.3,
            ext.xMaximum() + 0.3,
            ext.yMaximum() + 0.3,
        )
    )
    if hasattr(canvas, "setCanvasColor"):
        canvas.setCanvasColor(QColor(207, 232, 245))  # QGIS >= 3.4x
    elif hasattr(canvas, "setBackgroundColor"):
        canvas.setBackgroundColor(QColor(207, 232, 245))  # anciennes versions
    canvas.refresh()
    print("POC-GUI: couche chargee, canvas pret", flush=True)

    captured = {"done": False}

    def shot():
        if captured["done"]:
            return
        captured["done"] = True
        try:
            screen = QApplication.primaryScreen()
            pixmap = screen.grabWindow(0)
            ok = pixmap.save("poc-out/poc_gui.png")
            print(
                "POC-GUI: CAPTURE", "OK" if ok else "ECHEC",
                f"{pixmap.width()}x{pixmap.height()}",
                flush=True,
            )
        except Exception:
            traceback.print_exc()
        finally:
            # Sortie forcée : ne pas dépendre de la boucle QGIS pour terminer
            QTimer.singleShot(800, lambda: os._exit(0 if captured["done"] else 1))

    QTimer.singleShot(20000, shot)

except Exception:
    traceback.print_exc()
    print("POC-GUI: ECHEC script", flush=True)
    QTimer.singleShot(500, lambda: os._exit(1))
