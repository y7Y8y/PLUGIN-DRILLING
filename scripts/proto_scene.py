#!/usr/bin/env python
"""Prototype RÉEL (Qt) de la nouvelle interface DrillMaster.

Rendu hors-écran (offscreen) du widget complet vers une image : vrais widgets
Qt, vrais glyphes du plugin (DrillMaster.ui.glyphs), vraie palette, rendu
géologique au QPainter (hachures lithologiques, trajectoires déviées, grille,
échelle). Déterministe : pas de fenêtre, pas de boucle d'événements à risquer.

Usage (runner QGIS) :
    QT_QPA_PLATFORM=offscreen python3 scripts/proto_scene.py
"""
import math
import os
import sys
import traceback

from qgis.PyQt.QtCore import QPointF, Qt
from qgis.PyQt.QtGui import (
    QBrush, QColor, QFont, QImage, QPainter, QPen, QPolygonF,
)
from qgis.PyQt.QtWidgets import (
    QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QToolButton,
    QVBoxLayout, QWidget,
)

sys.path.insert(0, os.getcwd())
from DrillMaster.ui.glyphs import icon  # noqa: E402  (vrais glyphes du plugin)

OUT = os.environ.get("PROTO_OUT", "qa-out")
os.makedirs(OUT, exist_ok=True)

# ---- palette (extraite du plugin) ----
BRAND = "#171D22"; SIGNAL = "#00E5FF"; INK = "#2C3E50"
CARD = "#FFFFFF"; LINE = "#E2E4E7"; MED = "#626A73"; LIGHT = "#969DA5"

# ---- lithologies : couleur + hachure géologique réelle ----
LITHO = {
    "couverture":  ("#8B7355", Qt.Dense1Pattern),
    "saprolite":   ("#C88A4A", Qt.Dense2Pattern),
    "latérite":    ("#A0522D", Qt.Dense3Pattern),
    "grès":        ("#C9A66B", Qt.Dense4Pattern),
    "conglomérat": ("#B08D57", Qt.Dense5Pattern),
    "schiste":     ("#6B7A8F", Qt.HorPattern),
    "épidiorite":  ("#4E7A5E", Qt.FDiagPattern),
    "dolomie":     ("#A8B8A0", Qt.Dense7Pattern),
    "quartz":      ("#D9D9E3", Qt.CrossPattern),
    "sulfures":    ("#8A5A44", Qt.DiagCrossPattern),
}
HOLES = [
    {"id": "F-01", "x": 40,  "collar": 210, "depth": 160, "dev": 6,
     "litho": [(0, 12, "couverture"), (12, 40, "saprolite"), (40, 95, "schiste"), (95, 150, "épidiorite")],
     "assay": [(60, 78), (120, 132)]},
    {"id": "F-02", "x": 120, "collar": 205, "depth": 175, "dev": -8,
     "litho": [(0, 8, "latérite"), (8, 55, "grès"), (55, 110, "conglomérat"), (110, 170, "schiste")],
     "assay": [(70, 84)]},
    {"id": "F-03", "x": 210, "collar": 198, "depth": 185, "dev": 10,
     "litho": [(0, 15, "couverture"), (15, 70, "schiste"), (70, 130, "épidiorite"), (130, 180, "quartz")],
     "assay": [(88, 104), (150, 166)]},
    {"id": "F-04", "x": 300, "collar": 192, "depth": 150, "dev": -5,
     "litho": [(0, 10, "latérite"), (10, 60, "dolomie"), (60, 120, "schiste"), (120, 145, "sulfures")],
     "assay": [(122, 140)]},
    {"id": "F-05", "x": 380, "collar": 188, "depth": 165, "dev": 7,
     "litho": [(0, 14, "couverture"), (14, 80, "grès"), (80, 140, "conglomérat"), (140, 160, "épidiorite")],
     "assay": [(95, 110)]},
]
LAYERS = ["Forages", "Piste supérieure (toit)", "Piste inférieure (mur)",
          "Contact granodiorite", "MNT 5 m", "Affleurements", "S1 schistosité"]

X0, X1, Z0, Z1 = 0, 420, 20, 215


def mnt_z(x):
    return 206 + 3 * math.sin(x / 60) + 1.5 * math.cos(x / 23)


class SectionView(QWidget):
    """Vue coupe 2D : rendu géologique réel au QPainter."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(640, 520)
        self.sel = "F-03"

    def _map(self, w, h):
        L, R, T, B = 70, 28, 40, 52
        iw, ih = w - L - R, h - T - B
        sx = lambda x: L + (x - X0) / (X1 - X0) * iw
        sz = lambda z: T + (Z1 - z) / (Z1 - Z0) * ih
        return L, R, T, B, iw, ih, sx, sz

    def paintEvent(self, _):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.TextAntialiasing)
            w, h = self.width(), self.height()
            L, R, T, B, iw, ih, sx, sz = self._map(w, h)
            p.fillRect(0, 0, w, h, QColor(CARD))

            # grille technique
            p.setPen(QPen(QColor(LINE), 1))
            p.setFont(QFont("Inter", 8))
            p.setPen(QColor(LIGHT))
            for x in range(0, X1 + 1, 50):
                p.drawLine(int(sx(x)), T, int(sx(x)), h - B)
                p.drawText(int(sx(x)) - 12, h - B + 16, f"{x} m")
            for z in range(20, Z1 + 1, 20):
                p.drawLine(L, int(sz(z)), w - R, int(sz(z)))
                p.drawText(L - 40, int(sz(z)) + 3, str(z))

            # MNT (relief ombré)
            poly = QPolygonF([QPointF(sx(x), sz(mnt_z(x))) for x in range(X0, X1 + 1, 4)]
                             + [QPointF(sx(X1), T), QPointF(sx(X0), T)])
            p.setPen(QPen(QColor("#8A97A1"), 1.2))
            p.setBrush(QBrush(QColor("#DCE3E8")))
            p.drawPolygon(poly)

            # piste (surface) en pointillé
            p.setPen(QPen(QColor(SIGNAL), 2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(QPolygonF([QPointF(sx(x), sz(162 + 0.012 * x))
                                      for x in range(X0, X1 + 1, 6)]))

            # forages : colonnes lithologiques hachurées + trajectoire déviée
            for hr in HOLES:
                sel = hr["id"] == self.sel
                pt = lambda d: QPointF(sx(hr["x"] + hr["dev"] * d / hr["depth"]),
                                       sz(hr["collar"] - d))
                for a, b, code in hr["litho"]:
                    col, pat = LITHO[code]
                    p.setPen(QPen(QBrush(QColor(col), pat), 13 if sel else 10))
                    p.drawLine(pt(a), pt(b))
                for a, b in hr["assay"]:
                    p.setPen(QPen(QColor(0, 229, 255, 150), 17 if sel else 14))
                    p.drawLine(pt(a), pt(b))
                p.setPen(QPen(QColor(SIGNAL if sel else INK), 2 if sel else 1))
                p.drawPolyline(QPolygonF([pt(d) for d in range(0, hr["depth"] + 1, 5)]))
                c = pt(0)
                p.setBrush(QColor(SIGNAL if sel else INK))
                p.setPen(Qt.NoPen)
                p.drawEllipse(c, 5 if sel else 3.5, 5 if sel else 3.5)
                p.setPen(QColor(SIGNAL if sel else MED))
                p.setFont(QFont("Inter", 9, QFont.Bold if sel else QFont.Normal))
                p.drawText(int(c.x()) - 10, int(c.y()) - 10, hr["id"])

            # échelle + légende section
            p.setPen(QColor(INK))
            p.setFont(QFont("Inter", 9, QFont.Bold))
            p.drawText(L, 22, "Coupe A–A' · Kimbayo Nord · 1:1000")
            bar = 100 / (X1 - X0) * iw
            y = h - 22
            p.setPen(QPen(QColor(INK), 3))
            p.drawLine(int(L), y, int(L + bar), y)
            p.setFont(QFont("Inter", 8))
            p.drawText(int(L + bar / 2) - 14, y - 5, "100 m")
            p.setPen(QColor(MED))
            p.setFont(QFont("Inter", 9, QFont.Bold))
            p.drawText(L, h - 6, "Distance le long de la coupe (m)")
            p.save()
            p.translate(16, T + ih / 2)
            p.rotate(-90)
            p.drawText(-60, 0, "Altitude (m NGF)")
            p.restore()
        except Exception:
            traceback.print_exc()
        finally:
            p.end()


def build_central():
    central = QWidget()
    lay = QHBoxLayout(central)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)

    # rail de glyphes (vrais glyphes du plugin)
    rail = QWidget()
    rail.setFixedWidth(56)
    rail.setStyleSheet(f"background:{BRAND};")
    rv = QVBoxLayout(rail)
    rv.setContentsMargins(6, 10, 6, 10)
    rv.setSpacing(4)
    mark = QLabel("▮▮▮")
    mark.setStyleSheet(f"color:{SIGNAL};font-size:13px;letter-spacing:-2px;")
    mark.setAlignment(Qt.AlignCenter)
    rv.addWidget(mark)
    for g in ["section", "holes", "tracks", "display", "topo", "geology", "legend", "data"]:
        b = QToolButton()
        b.setIcon(icon(g, SIGNAL if g == "section" else "#A9B0B8"))
        b.setIconSize(b.iconSize() * 1.25)
        b.setAutoRaise(True)
        b.setFixedSize(44, 44)
        b.setToolTip(g)
        rv.addWidget(b)
    rv.addStretch(1)

    view = SectionView()

    # panneau couches (liste réelle, cochables)
    side = QWidget()
    side.setFixedWidth(230)
    side.setStyleSheet(f"background:{CARD};border-left:1px solid {LINE};")
    sv = QVBoxLayout(side)
    sv.setContentsMargins(14, 14, 14, 14)
    sv.setSpacing(6)
    t = QLabel("Couches de la scène")
    t.setStyleSheet(f"font-size:11px;font-weight:700;color:{MED};text-transform:uppercase;letter-spacing:.6px;")
    sv.addWidget(t)
    lst = QListWidget()
    for name in LAYERS:
        it = QListWidgetItem(name)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked)
        lst.addItem(it)
    sv.addWidget(lst)
    sv.addStretch(1)
    hint = QLabel("Prototype Qt réel — glyphes et palette du plugin")
    hint.setStyleSheet(f"font-size:11px;color:{LIGHT};")
    hint.setWordWrap(True)
    sv.addWidget(hint)

    lay.addWidget(rail)
    lay.addWidget(view, 1)
    lay.addWidget(side)
    return central


def main():
    from qgis.core import QgsApplication
    qgs = QgsApplication([], False)
    qgs.initQgis()
    W, H = 1180, 780
    central = build_central()
    central.resize(W, H)
    central.layout().activate()
    img = QImage(W, H, QImage.Format_ARGB32)
    img.fill(QColor(CARD))
    p = QPainter(img)
    try:
        central.render(p)
    except Exception:
        traceback.print_exc()
    finally:
        p.end()
    ok = img.save(os.path.join(OUT, "proto_scene.png"))
    print("PROTO: RENDU", "OK" if ok else "ECHEC", W, "x", H, flush=True)
    qgs.exitQgis()
    os._exit(0 if ok else 1)


main()
