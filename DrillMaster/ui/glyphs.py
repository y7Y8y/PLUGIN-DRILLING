"""Glyphes DrillMaster : trait fin, sans remplissage, grille 16 × 16.

Dessinés au QPainter : aucun fichier image, nets à toute résolution.
La couleur reste celle du texte (la couleur est réservée aux données).
"""
from qgis.PyQt.QtCore import QPointF, QRectF, Qt
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

INK = "#2C3E50"


def _lines(p, *segments):
    for x1, y1, x2, y2 in segments:
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _path(p, *points):
    for a, b in zip(points, points[1:]):
        p.drawLine(QPointF(*a), QPointF(*b))


def _section(p):   # profil du terrain et deux forages
    _path(p, (1, 6), (5, 4), (10, 6), (15, 3))
    _lines(p, (5, 4, 8, 14), (11, 6, 13, 13))


def _holes(p):     # collet et trajectoire
    p.drawEllipse(QPointF(4, 4), 2.2, 2.2)
    _path(p, (5.5, 5.5), (9, 9), (11, 14))


def _tracks(p):    # colonnes parallèles
    for x, h in ((2, 12), (6.5, 9), (11, 11)):
        p.drawRect(QRectF(x, 2, 3, h))


def _display(p):   # curseurs de réglage
    _lines(p, (2, 4, 14, 4), (2, 8, 14, 8), (2, 12, 14, 12))
    for x, y in ((10, 4), (5, 8), (11, 12)):
        _lines(p, (x, y - 2, x, y + 2))


def _topo(p):      # courbes de niveau
    _path(p, (1, 9), (5, 4), (9, 7), (12, 5), (15, 8))
    _path(p, (1, 13), (5, 9), (9, 11), (12, 10), (15, 12))


def _geology(p):   # couches inclinées
    p.drawRect(QRectF(2, 2, 12, 12))
    _lines(p, (2, 6, 14, 9), (2, 10, 14, 13))


def _legend(p):    # puces et libellés
    for y in (3.5, 8, 12.5):
        p.drawRect(QRectF(2, y - 1.5, 3, 3))
        _lines(p, (7.5, y, 14, y))


def _undo(p):
    _path(p, (6, 3), (3, 6), (6, 9))
    _path(p, (3, 6), (10, 6), (13, 9), (10, 13), (7, 13))


def _redo(p):
    _path(p, (10, 3), (13, 6), (10, 9))
    _path(p, (13, 6), (6, 6), (3, 9), (6, 13), (9, 13))


def _data(p):      # fichier entrant
    _path(p, (3, 9), (3, 14), (13, 14), (13, 9))
    _lines(p, (8, 2, 8, 10))
    _path(p, (5, 7), (8, 10), (11, 7))


def _done(p):
    _path(p, (3, 8.5), (6.5, 12), (13, 4))


def _exag(p):      # flèche verticale étirée
    _lines(p, (8, 2, 8, 14), (3, 5, 13, 5), (3, 11, 13, 11))
    _path(p, (6, 4), (8, 2), (10, 4))
    _path(p, (6, 12), (8, 14), (10, 12))


_DRAW = {
    "exag": _exag,
    "data": _data, "done": _done,
    "section": _section, "holes": _holes, "tracks": _tracks,
    "display": _display, "topo": _topo, "geology": _geology,
    "legend": _legend, "undo": _undo, "redo": _redo,
}


def _pixmap(width):
    pm = QPixmap(width * 3, 16 * 3)
    pm.setDevicePixelRatio(3)
    pm.fill(Qt.transparent)
    return pm


def _painter(pm, color):
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), 1.3)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    return p


def icon(name, color=INK):
    pm = _pixmap(16)
    p = _painter(pm, color)
    _DRAW[name](p)
    p.end()
    return QIcon(pm)


def header_icon(name, expanded):
    """Chevron d'accordéon suivi du glyphe (largeur 30)."""
    pm = _pixmap(30)
    p = _painter(pm, INK)
    if expanded:
        _path(p, (1.5, 6), (5, 10), (8.5, 6))
    else:
        _path(p, (3, 4.5), (7, 8), (3, 11.5))
    p.translate(13, 0)
    _DRAW[name](p)
    p.end()
    return QIcon(pm)
