#!/usr/bin/env python
"""PoC : ouvre la vraie interface QGIS, charge une couche, capture la fenêtre.

Exécuté via : qgis --code scripts/poc_gui.py --noversioncheck
(sous Xvfb pour un affichage virtuel). `iface` est fourni par QGIS.
La capture est faite par grabWindow(0) : c'est l'écran réel du serveur X.
"""
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QApplication
from qgis.core import (
    QgsApplication,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
)

win = iface.mainWindow()
win.setWindowTitle("QGIS PoC — Arena QA")
win.resize(1440, 1000)

layer = QgsVectorLayer("Polygon?crs=EPSG:4326&field=nom:string(20)", "poc-gui", "memory")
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
canvas.setExtent(
    QgsRectangle(
        layer.extent().xMinimum() - 0.3,
        layer.extent().yMinimum() - 0.3,
        layer.extent().xMaximum() + 0.3,
        layer.extent().yMaximum() + 0.3,
    )
)
canvas.setBackgroundColor(QColor(207, 232, 245))
canvas.refresh()
iface.legendInterface().refreshLegend() if hasattr(iface, "legendInterface") else None

captured = {"done": False}


def shot():
    if captured["done"]:
        return
    captured["done"] = True
    screen = QApplication.primaryScreen()
    pixmap = screen.grabWindow(0)
    ok = pixmap.save("poc-out/poc_gui.png")
    print("CAPTURE GUI :", "OK" if ok else "ÉCHEC", "poc-out/poc_gui.png",
          pixmap.width(), "x", pixmap.height())
    QTimer.singleShot(500, lambda: QgsApplication.exitQGIS())


# Laisse le temps à QGIS de démarrer, charger le projet et peindre le canvas
QTimer.singleShot(15000, shot)
