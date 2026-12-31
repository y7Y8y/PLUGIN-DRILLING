#!/usr/bin/env python
"""PoC : rendu d'une carte par le moteur QGIS réel, sans interface.

Crée une couche mémoire (triangle autour d'Abidjan), l'ajoute au projet,
et la rend en PNG via QgsMapRendererParallelJob (le moteur de rendu QGIS).
Usage : python3 scripts/poc_render.py sortie.png
"""
import sys

from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor
from qgis.core import (
    QgsApplication,
    QgsFeature,
    QgsGeometry,
    QgsMapRendererParallelJob,
    QgsMapSettings,
    QgsPointXY,
    QgsProject,
    QgsVectorLayer,
)

out = sys.argv[1] if len(sys.argv) > 1 else "poc_render.png"

qgs = QgsApplication([], False)
qgs.initQgis()
print("QGIS", QgsApplication.applicationVersion(), "| préfixe:", QgsApplication.prefixPath())

layer = QgsVectorLayer("Polygon?crs=EPSG:4326&field=nom:string(20)", "poc", "memory")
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
assert layer.dataProvider().addFeatures([feat]), "échec ajout entité"
layer.updateExtents()
QgsProject.instance().addMapLayer(layer)

settings = QgsMapSettings()
settings.setLayers([layer])
settings.setExtent(layer.extent())
settings.setOutputSize(QSize(900, 700))
settings.setBackgroundColor(QColor(207, 232, 245))

job = QgsMapRendererParallelJob(settings)
job.start()
job.waitForFinished()
img = job.renderedImage()
assert img.save(out), f"échec sauvegarde {out}"
print(f"Rendu QGIS OK : {out} ({img.width()}x{img.height()})")

qgs.exitQgis()
