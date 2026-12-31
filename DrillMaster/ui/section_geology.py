"""DrillMaster — Géologie de surface sur la coupe 2D (v2.9.400).

Une couche POLYGONE du projet QGIS (carte géologique) est intersectée
avec la ligne de coupe P1–P2 ; chaque tronçon traversé devient un
segment ``(along_début, along_fin, unité)`` dessiné comme un BANDEAU
fin collé sous la ligne de sol.

Principes (décisions de conception) :
- c'est la géologie À L'AFFLEUREMENT, rien d'interprété en profondeur ;
- 3 affichages : BARRE d'unités dans une voie réservée au-dessus de l'axe
  (défaut, contacts projetés à la verticale en pointillé), BANDEAU sous la
  ligne de sol, ou les deux ;
- épaisseur FIXE en pixels, donc indépendante de l'échelle ;
- polygones qui se recouvrent (veine posée sur une unité) : le plus ÉTROIT
  passe au-dessus, comme sur la carte ;
- étiquettes DANS la barre / le bandeau (tronquées « Peg… » si besoin,
  inclinées selon la pente) ; la légende fait foi ;
- la projection des contacts est un pointillé NON interprété.

Aucun état n'est mis en cache : le calcul est refait à chaque rendu.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import QCoreApplication, QPointF, Qt
from qgis.PyQt.QtGui import (
    QBrush, QColor, QFont, QFontMetrics, QFontMetricsF, QPen, QPolygonF,
    QPixmap, QPainter)
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QSpinBox, QWidget)


def _tr(text):
    return QCoreApplication.translate("SectionWidget", text)


# Palette de repli (tons géologiques sobres, lisibles sur fond blanc).
_FALLBACK_PALETTE = [
    "#D99A9A", "#8FA68F", "#EBDCA0", "#9DB7CF", "#C9A978", "#B5A3C9",
    "#A8C4A0", "#D9B38C", "#8FB8B8", "#C98FA6", "#B8B88F", "#9AA5B8",
    "#CFC1A3", "#A68F8F", "#8FA6C9", "#C9C98F",
]

GEOLOGY_STYLE_KEYS = (
    "show_geology", "geology_layer", "geology_field", "geology_thickness",
    "geology_labels", "geology_contacts", "geology_project",
    "geology_mode",
)

GEOLOGY_DEFAULTS = {
    "show_geology": False,
    "geology_layer": "",
    "geology_field": "",
    "geology_thickness": 12,
    "geology_labels": True,
    "geology_contacts": True,
    "geology_project": True,
    "geology_mode": "bar",
}


def geology_display_attrs():
    """Mapping clé de style → attribut du canvas (comme geotech)."""
    return {
        "show_geology": "_show_geology",
        "geology_layer": "_geology_layer_id",
        "geology_field": "_geology_field",
        "geology_thickness": "_geology_thickness",
        "geology_labels": "_geology_labels",
        "geology_contacts": "_geology_contacts",
        "geology_project": "_geology_project",
        "geology_mode": "_geology_mode",
    }


def init_canvas_state(canvas):
    """Valeurs initiales du canvas (appelé depuis son __init__)."""
    canvas._show_geology = False
    canvas._geology_layer_id = ""
    canvas._geology_field = ""
    canvas._geology_thickness = 12
    canvas._geology_labels = True
    canvas._geology_contacts = True
    canvas._geology_project = True
    canvas._geology_mode = "bar"
    canvas._geology_data = None      # {"segments", "colours", "status"}
    canvas.geology_provider = None


# ----------------------------------------------------------------------
# Couches QGIS
# ----------------------------------------------------------------------
def _is_polygon_layer(layer) -> bool:
    try:
        from qgis.core import QgsVectorLayer, QgsWkbTypes
    except Exception:
        return False
    if not isinstance(layer, QgsVectorLayer):
        return False
    try:
        return "olygon" in QgsWkbTypes.displayString(layer.wkbType())
    except Exception:
        pass
    try:
        return QgsWkbTypes.geometryType(
            layer.wkbType()) == QgsWkbTypes.PolygonGeometry
    except Exception:
        return False


def qgis_polygon_layers():
    """Couches polygones du projet QGIS actif, en ``(id, couche)``."""
    try:
        from qgis.core import QgsProject
        items = list(QgsProject.instance().mapLayers().items())
    except Exception as _exc:
        from ..core.diagnostics import log_swallowed
        log_swallowed("Géologie de surface : listing des couches", _exc)
        return []
    out = [(lid, lyr) for lid, lyr in items if _is_polygon_layer(lyr)]
    out.sort(key=lambda it: (it[1].name() or "").casefold())
    return out


def layer_fields(layer):
    try:
        return [f.name() for f in layer.fields()]
    except Exception:
        return []


def guess_unit_field(layer):
    """Champ le plus probable pour l'unité (nom/code/litho…)."""
    names = layer_fields(layer)
    prefs = ("unit", "unite", "unité", "litho", "lithology", "lithologie",
             "formation", "nom", "name", "code", "geol", "type", "desc")
    low = {n.lower(): n for n in names}
    for p in prefs:
        for ln, real in low.items():
            if p in ln:
                return real
    return names[0] if names else ""


# ----------------------------------------------------------------------
# Échantillonnage : intersection ligne de coupe × polygones
# ----------------------------------------------------------------------
def _clean_value(val) -> str:
    if val is None:
        return "—"
    text = str(val).strip()
    return "—" if text in ("", "NULL", "None") else text


def _collect_polylines(geom):
    """Polylignes (listes de QgsPointXY) contenues dans ``geom``."""
    out = []
    if geom is None or geom.isNull():
        return out
    try:
        from qgis.core import QgsWkbTypes
        name = QgsWkbTypes.displayString(geom.wkbType())
    except Exception:
        name = ""
    if "Collection" in name:
        for part in geom.asGeometryCollection():
            out.extend(_collect_polylines(part))
        return out
    if "LineString" in name:
        try:
            if geom.isMultipart():
                out.extend(geom.asMultiPolyline())
            else:
                out.append(geom.asPolyline())
        except Exception:
            pass
    return out


def geology_segments(layer, field, line, a0, a1):
    """Segments ``[(along0, along1, unité)]`` + raison d'échec éventuelle.

    ``line`` : SectionLine (coordonnées du CRS du projet).  Les
    abscisses ``a0…a1`` sont mesurées depuis P1 (comme le reste de la
    coupe).  Retour ``(segments, why)`` : ``why`` = "" si ≥ 1 segment.
    """
    try:
        from qgis.core import (
            QgsCoordinateTransform, QgsFeatureRequest, QgsGeometry,
            QgsPointXY, QgsProject)
    except Exception:
        return [], _tr("QGIS indisponible")
    if layer is None:
        return [], _tr("aucune couche choisie")
    if field not in layer_fields(layer):
        return [], _tr("champ « {} » introuvable").format(field or "?")
    length = float(line.length)
    if length <= 0 or a1 - a0 <= 1e-9:
        return [], _tr("ligne de coupe invalide")
    ux, uy = float(line.unit_x), float(line.unit_y)
    x1, y1 = float(line.x1), float(line.y1)

    def at(a):
        return QgsPointXY(x1 + ux * a, y1 + uy * a)

    project_crs = QgsProject.instance().crs()
    layer_crs = layer.crs()
    to_layer = to_project = None
    try:
        if (project_crs.isValid() and layer_crs.isValid()
                and project_crs != layer_crs):
            to_layer = QgsCoordinateTransform(
                project_crs, layer_crs, QgsProject.instance())
            to_project = QgsCoordinateTransform(
                layer_crs, project_crs, QgsProject.instance())
    except Exception as _exc:
        from ..core.diagnostics import log_swallowed
        log_swallowed("Géologie de surface : transformation CRS", _exc)
        to_layer = to_project = None

    line_geom = QgsGeometry.fromPolylineXY([at(a0), at(a1)])
    if to_layer is not None:
        try:
            line_geom.transform(to_layer)
        except Exception:
            return [], _tr("reprojection de la ligne impossible")
    request = QgsFeatureRequest()
    try:
        box = line_geom.boundingBox()
        box.grow(max(box.width(), box.height()) * 0.01 + 1e-9)
        request.setFilterRect(box)
    except Exception:
        pass

    raw = []
    n_feat = 0
    for feat in layer.getFeatures(request):
        geom = feat.geometry()
        if geom is None or geom.isNull():
            continue
        n_feat += 1
        try:
            if not geom.isGeosValid():
                geom = geom.makeValid()
            inter = geom.intersection(line_geom)
        except Exception:
            continue
        if inter is None or inter.isNull() or inter.isEmpty():
            continue
        code = _clean_value(feat[field])
        for poly in _collect_polylines(inter):
            if len(poly) < 2:
                continue
            alongs = []
            for pt in poly:
                if to_project is not None:
                    try:
                        pt = to_project.transform(pt)
                    except Exception:
                        continue
                alongs.append(
                    (pt.x() - x1) * ux + (pt.y() - y1) * uy)
            if len(alongs) < 2:
                continue
            lo = max(min(alongs), a0)
            hi = min(max(alongs), a1)
            if hi - lo > 1e-6:
                raw.append((lo, hi, code))
    if not raw:
        if n_feat == 0:
            return [], _tr(
                "la ligne de coupe ne traverse aucun polygone de la couche "
                "(vérifier l'emprise et le CRS)")
        return [], _tr("aucun tronçon de la ligne dans les polygones")

    # Polygones qui se RECOUVRENT (ex. une veine de pegmatite posée sur le
    # micaschiste) : le plus ÉTROIT passe au-dessus, comme sur la carte.
    # (v2.9.398 rognait le polygone étroit jusqu'à le faire disparaître.)
    painted = []                      # intervalles disjoints (lo, hi, code)
    for lo, hi, code in sorted(raw, key=lambda s: -(s[1] - s[0])):
        kept = []
        for plo, phi, pcode in painted:
            if phi <= lo or plo >= hi:
                kept.append((plo, phi, pcode))
                continue
            if plo < lo:
                kept.append((plo, lo, pcode))
            if phi > hi:
                kept.append((hi, phi, pcode))
        kept.append((lo, hi, code))
        painted = kept
    painted.sort(key=lambda s: (s[0], s[1]))
    tol = max(1e-6, length * 1e-4)
    merged = []
    for lo, hi, code in painted:
        if hi - lo <= 1e-6:
            continue
        if merged and merged[-1][2] == code and lo - merged[-1][1] <= tol:
            merged[-1] = (merged[-1][0], hi, code)
        else:
            merged.append((lo, hi, code))
    return merged, ""


def _renderer_colours(layer, field):
    """Couleurs du rendu « catégorisé » de la couche, si disponible."""
    out = {}
    try:
        renderer = layer.renderer()
        if (renderer is not None and renderer.type() == "categorizedSymbol"
                and renderer.classAttribute() == field):
            for cat in renderer.categories():
                sym = cat.symbol()
                if sym is not None:
                    out[_clean_value(cat.value())] = sym.color().name()
    except Exception:
        return {}
    return out


def unit_colours(layer, field, codes):
    """Couleur stable par unité : rendu QGIS si catégorisé, sinon palette."""
    known = _renderer_colours(layer, field) if layer is not None else {}
    colours = {}
    used = 0
    for code in sorted(set(codes), key=lambda c: c.casefold()):
        if code in known:
            colours[code] = known[code]
        else:
            colours[code] = _FALLBACK_PALETTE[used % len(_FALLBACK_PALETTE)]
            used += 1
    return colours


# ----------------------------------------------------------------------
# Fournisseur (appelé par le canvas à chaque rendu)
# ----------------------------------------------------------------------
def geology_provider(dock, a0, a1):
    """Calcule les segments pour la coupe courante.

    Retourne ``{"segments", "colours", "status"}`` ou ``None`` quand la
    fonction est désactivée.  Met à jour le statut du panneau.
    """
    canvas = dock.canvas
    if not getattr(canvas, "_show_geology", False):
        _set_status(dock, "")
        return None
    line = getattr(dock, "_line", None)
    lid = getattr(canvas, "_geology_layer_id", "") or ""
    field = getattr(canvas, "_geology_field", "") or ""
    if line is None or not lid:
        _set_status(dock, _tr("Choisissez une couche de polygones."))
        return None
    layer = None
    for cand_id, cand in qgis_polygon_layers():
        if cand_id == lid:
            layer = cand
            break
    if layer is None:
        _set_status(dock, _tr("Couche introuvable dans le projet QGIS."))
        return None
    segments, why = geology_segments(layer, field, line, a0, a1)
    if not segments:
        _set_status(dock, why)
        return None
    codes = [c for _a, _b, c in segments]
    colours = unit_colours(layer, field, codes)
    units = len(set(codes))
    _set_status(dock, _tr(
        "{} tronçon(s) · {} unité(s) à l'affleurement.").format(
            len(segments), units))
    return {"segments": segments, "colours": colours, "status": ""}


def _set_status(dock, text):
    label = getattr(dock, "geology_status", None)
    if label is not None:
        label.setText(text)


# ----------------------------------------------------------------------
# Dessin
# ----------------------------------------------------------------------
def _interp_elev(raw, along):
    if along <= raw[0][0]:
        return raw[0][1]
    if along >= raw[-1][0]:
        return raw[-1][1]
    for (xa, ya), (xb, yb) in zip(raw, raw[1:]):
        if xa <= along <= xb:
            if xb - xa < 1e-12:
                return ya
            return ya + (along - xa) / (xb - xa) * (yb - ya)
    return raw[-1][1]


def _ground_points(raw, lo, hi):
    """Points (along, elev) du profil entre lo et hi, bornes interpolées."""
    pts = [(lo, _interp_elev(raw, lo))]
    pts += [(a, e) for a, e in raw if lo + 1e-9 < a < hi - 1e-9]
    pts.append((hi, _interp_elev(raw, hi)))
    return pts


def _endpoint_label_h(canvas):
    """Hauteur des repères « P1 (0) » / « P2 (…) » posés sur l'axe.

    La barre doit rester AU-DESSUS (retour écran : elle les recouvrait).
    Même police et même formule que ``_draw_grid`` (hauteur + 3 px).
    """
    try:
        size = int(getattr(canvas, "_axis_value_font_size", 9))
        return float(QFontMetrics(QFont("Segoe UI", size)).height()) + 3.0
    except Exception:
        return 20.0


def _lane_px(canvas):
    """Hauteur de la barre du bas (px) : suit l'épaisseur réglée."""
    return max(14.0, float(getattr(canvas, "_geology_thickness", 12)) + 6.0)


def prepare_geology(canvas, sr):
    """AVANT le calcul de l'emprise : données + voie réservée en bas.

    La barre d'unités vit dans une voie PROPRE sous toutes les données
    (on abaisse ``min_elev`` juste assez, comme pour les noms de teneurs) :
    elle ne peut donc ni toucher l'axe, ni les graduations, ni les noms
    de pistes.  Idempotent : ``_apply_common_elev_window`` restitue
    ``min_elev`` avant chaque rendu.
    """
    canvas._geology_data = None
    if not getattr(canvas, "_show_geology", False):
        return
    provider = getattr(canvas, "geology_provider", None)
    if provider is None:
        return
    try:
        data = provider(float(sr.min_along), float(sr.max_along))
    except Exception as _exc:
        from ..core.diagnostics import log_swallowed
        log_swallowed("Géologie de surface : calcul", _exc)
        data = None
    canvas._geology_data = data
    mode = getattr(canvas, "_geology_mode", "bar")
    sy = float(getattr(canvas, "_sy", 0.0) or 0.0)
    if data and mode in ("bar", "both") and sy > 0:
        pad_m = (_lane_px(canvas) + _endpoint_label_h(canvas) + 14.0) / sy
        sr.min_elev -= pad_m
        sr._geo_pad_m = pad_m


def draw_geology(canvas, sr):
    """Dessine la géologie de surface (barre du bas et/ou bandeau)."""
    data = getattr(canvas, "_geology_data", None)
    if not getattr(canvas, "_show_geology", False) or not data:
        return
    mode = getattr(canvas, "_geology_mode", "bar")
    raw = sorted((float(a), float(e)) for a, e in (sr.surface or [])
                 if a is not None and e is not None)
    has_ground = len(raw) >= 2
    thickness = max(3.0, float(getattr(canvas, "_geology_thickness", 12)))
    a_lo, a_hi = float(sr.min_along), float(sr.max_along)
    tol = max(1e-6, (a_hi - a_lo) * 1e-4)
    segments = data["segments"]
    colours = data["colours"]

    ribbon_bottom = 2.0
    if mode in ("ribbon", "both") and has_ground:
        ribbon_bottom = _draw_ribbon(
            canvas, sr, raw, segments, colours, thickness, a_lo, a_hi, tol,
            labels=(mode == "ribbon"))

    bar_top = None
    if mode in ("bar", "both"):
        bar_top = _draw_bar(canvas, sr, segments, colours, a_lo, a_hi, tol)

    # contacts : projection verticale (pointillé gris, NON interprétée)
    if getattr(canvas, "_geology_project", False) and has_ground:
        for a in _contacts(segments, a_lo, a_hi, tol):
            p = canvas._to_scene(a, _interp_elev(raw, a))
            y0 = p.y() + ribbon_bottom + 1.0
            y1 = (bar_top if bar_top is not None
                  else canvas._to_scene(a, sr.min_elev).y())
            if y1 > y0:
                item = canvas.scene.addLine(
                    p.x(), y0, p.x(), y1,
                    QPen(QColor("#7F8C8D"), 1.0, Qt.DotLine))
                item.setZValue(2.8)
                item.setToolTip(_tr(
                    "Projection verticale du contact — non interprétée"))


def _contacts(segments, a_lo, a_hi, tol):
    marks = set()
    for lo, hi, _code in segments:
        if lo > a_lo + tol:
            marks.add(round(lo, 6))
        if hi < a_hi - tol:
            marks.add(round(hi, 6))
    return sorted(marks)


def _draw_ribbon(canvas, sr, raw, segments, colours, thickness,
                 a_lo, a_hi, tol, labels):
    """Bandeau collé sous la ligne de sol (z 2.9) ; retourne son bas (px)."""
    gap = 1.6                      # sous le trait de sol (2 px)
    unit = getattr(canvas, "_distance_unit", "m")
    font = QFont("Segoe UI")
    font.setPixelSize(int(max(6, min(12, thickness - 3))))
    font.setBold(True)
    metrics = QFontMetricsF(font)
    for lo, hi, code in segments:
        pts = _ground_points(raw, lo, hi)
        top = [canvas._to_scene(a, e) + QPointF(0, gap) for a, e in pts]
        bottom = [QPointF(p.x(), p.y() + thickness) for p in top]
        colour = QColor(colours.get(code, "#CCCCCC"))
        item = canvas.scene.addPolygon(
            QPolygonF(top + bottom[::-1]), QPen(Qt.NoPen), QBrush(colour))
        item.setZValue(2.9)
        item.setToolTip(_tr("Géologie de surface : {}\n{:.1f} – {:.1f} {}")
                        .format(code, lo, hi, unit))
        if labels and getattr(canvas, "_geology_labels", True):
            _draw_ribbon_label(canvas, code, colour, lo, hi, raw, metrics,
                               font, thickness, gap)
    if getattr(canvas, "_geology_contacts", True):
        pen = QPen(QColor("#2B2B2B"), 1.2)
        for a in _contacts(segments, a_lo, a_hi, tol):
            p = canvas._to_scene(a, _interp_elev(raw, a))
            line = canvas.scene.addLine(
                p.x(), p.y() - 3, p.x(), p.y() + gap + thickness + 3, pen)
            line.setZValue(3.45)
    return gap + thickness


def _draw_ribbon_label(canvas, code, colour, lo, hi, raw, metrics, font,
                       thickness, gap):
    """Étiquette DANS le bandeau, inclinée selon la pente du sol."""
    text = str(code)
    p0 = canvas._to_scene(lo, _interp_elev(raw, lo))
    p1 = canvas._to_scene(hi, _interp_elev(raw, hi))
    room = p1.x() - p0.x() - 10
    if room < 24 or metrics.height() > thickness + 4:
        return
    text = metrics.elidedText(text, Qt.ElideRight, int(room))
    if len(text.replace("…", "")) < 3:
        return
    tw = metrics.horizontalAdvance(text) if hasattr(
        metrics, "horizontalAdvance") else metrics.width(text)
    th = metrics.height()
    mid = (lo + hi) / 2.0
    sx = max(float(getattr(canvas, "_sx", 1.0)), 1e-9)
    half = (tw / 2.0) / sx
    pa = canvas._to_scene(mid - half, _interp_elev(raw, mid - half))
    pb = canvas._to_scene(mid + half, _interp_elev(raw, mid + half))
    pm = canvas._to_scene(mid, _interp_elev(raw, mid))
    import math as _m
    angle = _m.degrees(_m.atan2(pb.y() - pa.y(), max(pb.x() - pa.x(), 1e-9)))
    if abs(angle) > 35:
        return                      # trop raide : la légende suffit
    cy = pm.y() + gap + thickness / 2.0
    ink = QColor("#FFFFFF") if colour.lightness() < 120 else QColor("#1F2A33")
    label = canvas.scene.addSimpleText(text, font)
    label.setBrush(QBrush(ink))
    label.setTransformOriginPoint(tw / 2.0, th / 2.0)
    label.setPos(pm.x() - tw / 2.0, cy - th / 2.0)
    label.setRotation(angle)
    label.setZValue(3.0)
    label.setAcceptedMouseButtons(Qt.NoButton)


def _draw_bar(canvas, sr, segments, colours, a_lo, a_hi, tol):
    """Barre d'unités dans la voie réservée au-dessus de l'axe (px: bas)."""
    bar_h = _lane_px(canvas)
    unit = getattr(canvas, "_distance_unit", "m")
    plot_bottom = canvas._to_scene(a_lo, sr.min_elev).y()
    y1 = plot_bottom - _endpoint_label_h(canvas) - 6.0   # au-dessus de P1/P2
    y0 = y1 - bar_h
    x_left = canvas._to_scene(a_lo, sr.min_elev).x()
    x_right = canvas._to_scene(a_hi, sr.min_elev).x()
    track = canvas.scene.addRect(
        x_left, y0, x_right - x_left, bar_h,
        QPen(QColor("#AAB7B8"), 0.8), QBrush(QColor("#FFFFFF")))
    track.setZValue(2.85)
    font = QFont("Segoe UI")
    font.setPixelSize(int(max(7, min(12, bar_h - 6))))
    font.setBold(True)
    metrics = QFontMetricsF(font)
    for lo, hi, code in segments:
        xa = canvas._to_scene(max(lo, a_lo), sr.min_elev).x()
        xb = canvas._to_scene(min(hi, a_hi), sr.min_elev).x()
        colour = QColor(colours.get(code, "#CCCCCC"))
        rect = canvas.scene.addRect(
            xa, y0, xb - xa, bar_h, QPen(Qt.NoPen), QBrush(colour))
        rect.setZValue(2.9)
        rect.setToolTip(_tr("Géologie de surface : {}\n{:.1f} – {:.1f} {}")
                        .format(code, lo, hi, unit))
        if getattr(canvas, "_geology_labels", True):
            room = xb - xa - 8
            if room >= 22:
                text = metrics.elidedText(str(code), Qt.ElideRight, int(room))
                if len(text.replace("…", "")) >= 3:
                    tw = metrics.horizontalAdvance(text) if hasattr(
                        metrics, "horizontalAdvance") else metrics.width(text)
                    ink = (QColor("#FFFFFF") if colour.lightness() < 120
                           else QColor("#1F2A33"))
                    label = canvas.scene.addSimpleText(text, font)
                    label.setBrush(QBrush(ink))
                    label.setPos((xa + xb) / 2.0 - tw / 2.0,
                                 (y0 + y1) / 2.0 - metrics.height() / 2.0)
                    label.setZValue(3.0)
                    label.setAcceptedMouseButtons(Qt.NoButton)
    if getattr(canvas, "_geology_contacts", True):
        pen = QPen(QColor("#2B2B2B"), 1.0)
        for a in _contacts(segments, a_lo, a_hi, tol):
            x = canvas._to_scene(a, sr.min_elev).x()
            line = canvas.scene.addLine(x, y0, x, y1, pen)
            line.setZValue(3.45)
    return y0


# ----------------------------------------------------------------------
# Légende (panneau)
# ----------------------------------------------------------------------
def legend_entries(canvas):
    """``[(libellé, couleur_hex)]`` des unités réellement tracées."""
    data = getattr(canvas, "_geology_data", None)
    if not data:
        return []
    seen, out = set(), []
    for _lo, _hi, code in data["segments"]:
        if code not in seen:
            seen.add(code)
            out.append((code, data["colours"].get(code, "#CCCCCC")))
    return out


def legend_row(label, colour):
    """Rangée de légende : pastille pleine 24×14 + libellé."""
    entry = QWidget()
    row = QHBoxLayout(entry)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(5)
    swatch = QLabel()
    swatch.setFixedSize(24, 14)
    pix = QPixmap(24, 14)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setPen(QPen(QColor("#7F8C8D"), 1))
    painter.setBrush(QBrush(QColor(colour)))
    painter.drawRect(2, 3, 20, 8)
    painter.end()
    swatch.setPixmap(pix)
    text = QLabel(label)
    row.addWidget(swatch)
    row.addWidget(text, 1)
    return entry


# ----------------------------------------------------------------------
# Panneau de réglages
# ----------------------------------------------------------------------
def build_geology_group(dock):
    """Groupe « Géologie de surface » (même style que Topographie)."""
    from .styles_qt import INPUT_STYLE
    frame = dock._group_frame()
    form = QFormLayout(frame)
    form.setContentsMargins(6, 6, 6, 8)
    form.setSpacing(6)

    dock.chk_geology = QCheckBox(_tr("Afficher la géologie de surface"))
    dock.chk_geology.setChecked(False)
    dock.chk_geology.stateChanged.connect(dock._on_section_style_change)
    form.addRow(dock.chk_geology)

    dock.geology_layer_combo = QComboBox()
    dock.geology_layer_combo.setStyleSheet(INPUT_STYLE)
    dock.geology_layer_combo.setToolTip(
        _tr("Couche de polygones du projet QGIS (carte géologique)"))
    dock.geology_layer_combo.currentIndexChanged.connect(
        lambda *_: on_layer_change(dock))
    form.addRow(_tr("Couche (polygones)"), dock.geology_layer_combo)

    dock.geology_field_combo = QComboBox()
    dock.geology_field_combo.setStyleSheet(INPUT_STYLE)
    dock.geology_field_combo.setToolTip(
        _tr("Champ qui contient le nom / code de l'unité géologique"))
    dock.geology_field_combo.currentIndexChanged.connect(
        dock._on_section_style_change)
    form.addRow(_tr("Champ unité"), dock.geology_field_combo)

    dock.geology_mode_combo = QComboBox()
    dock.geology_mode_combo.setStyleSheet(INPUT_STYLE)
    dock.geology_mode_combo.addItem(
        _tr("Barre en bas + contacts projetés"), "bar")
    dock.geology_mode_combo.addItem(
        _tr("Bandeau sous la ligne de sol"), "ribbon")
    dock.geology_mode_combo.addItem(_tr("Les deux"), "both")
    dock.geology_mode_combo.currentIndexChanged.connect(
        dock._on_section_style_change)
    form.addRow(_tr("Affichage"), dock.geology_mode_combo)

    dock.geology_thickness = QSpinBox()
    dock.geology_thickness.setRange(4, 30)
    dock.geology_thickness.setValue(12)
    dock.geology_thickness.setSuffix(" px")
    dock.geology_thickness.setStyleSheet(INPUT_STYLE)
    dock.geology_thickness.valueChanged.connect(dock._on_section_style_change)
    form.addRow(_tr("Épaisseur (px)"), dock.geology_thickness)

    dock.chk_geology_labels = QCheckBox(_tr("Étiquettes des unités"))
    dock.chk_geology_labels.setChecked(True)
    dock.chk_geology_labels.stateChanged.connect(dock._on_section_style_change)
    form.addRow(dock.chk_geology_labels)

    dock.chk_geology_contacts = QCheckBox(_tr("Traits de contact"))
    dock.chk_geology_contacts.setChecked(True)
    dock.chk_geology_contacts.stateChanged.connect(
        dock._on_section_style_change)
    form.addRow(dock.chk_geology_contacts)

    dock.chk_geology_project = QCheckBox(
        _tr("Projeter les contacts (pointillé, non interprété)"))
    dock.chk_geology_project.setChecked(True)
    dock.chk_geology_project.stateChanged.connect(
        dock._on_section_style_change)
    form.addRow(dock.chk_geology_project)

    dock.geology_status = QLabel()
    dock.geology_status.setObjectName("label_hint")
    dock.geology_status.setWordWrap(True)
    form.addRow("", dock.geology_status)
    dock._geology_saved = {}
    refresh_geology_layers(dock)
    return frame


def refresh_geology_layers(dock):
    """Recharge la liste des couches polygones (garde le choix valide)."""
    combo = getattr(dock, "geology_layer_combo", None)
    if combo is None:
        return
    layers = qgis_polygon_layers()
    keys = tuple(lid for lid, _l in layers)
    if getattr(dock, "_geology_layer_keys", None) == keys:
        return
    dock._geology_layer_keys = keys
    saved = getattr(dock, "_geology_saved", {}) or {}
    current = combo.currentData() or saved.get("geology_layer", "")
    combo.blockSignals(True)
    combo.clear()
    combo.addItem(_tr("— Aucune —"), "")
    for lid, lyr in layers:
        combo.addItem(lyr.name() or lid, lid)
    idx = combo.findData(current) if current else 0
    combo.setCurrentIndex(idx if idx >= 0 else 0)
    combo.blockSignals(False)
    refresh_fields(dock, keep=saved.get("geology_field", ""))


def refresh_fields(dock, keep=""):
    combo = dock.geology_field_combo
    lid = dock.geology_layer_combo.currentData() or ""
    layer = None
    for cand_id, cand in qgis_polygon_layers():
        if cand_id == lid:
            layer = cand
            break
    previous = keep or combo.currentData() or ""
    combo.blockSignals(True)
    combo.clear()
    names = layer_fields(layer) if layer is not None else []
    for name in names:
        combo.addItem(name, name)
    if names:
        target = previous if previous in names else guess_unit_field(layer)
        combo.setCurrentIndex(max(0, combo.findData(target)))
    combo.blockSignals(False)


def on_layer_change(dock, *_args):
    if getattr(dock, "_loading_settings", False):
        return
    refresh_fields(dock)
    dock._on_section_style_change()


def read_geology_style(dock):
    if getattr(dock, "chk_geology", None) is None:
        return dict(GEOLOGY_DEFAULTS)
    return {
        "show_geology": dock.chk_geology.isChecked(),
        "geology_layer": dock.geology_layer_combo.currentData() or "",
        "geology_field": dock.geology_field_combo.currentData() or "",
        "geology_thickness": dock.geology_thickness.value(),
        "geology_labels": dock.chk_geology_labels.isChecked(),
        "geology_contacts": dock.chk_geology_contacts.isChecked(),
        "geology_project": dock.chk_geology_project.isChecked(),
        "geology_mode": dock.geology_mode_combo.currentData() or "bar",
    }


def apply_geology_style_to_widget(dock, style):
    if getattr(dock, "chk_geology", None) is None:
        return
    values = dict(GEOLOGY_DEFAULTS)
    values.update({k: style[k] for k in GEOLOGY_STYLE_KEYS if k in style})
    dock._geology_saved = values
    dock._geology_layer_keys = None          # force la relecture des couches
    dock.chk_geology.setChecked(bool(values["show_geology"]))
    dock.geology_thickness.setValue(int(values["geology_thickness"]))
    dock.chk_geology_labels.setChecked(bool(values["geology_labels"]))
    dock.chk_geology_contacts.setChecked(bool(values["geology_contacts"]))
    dock.chk_geology_project.setChecked(bool(values["geology_project"]))
    midx = dock.geology_mode_combo.findData(values["geology_mode"])
    dock.geology_mode_combo.setCurrentIndex(midx if midx >= 0 else 0)
    refresh_geology_layers(dock)
    combo = dock.geology_layer_combo
    idx = combo.findData(values["geology_layer"])
    combo.blockSignals(True)
    combo.setCurrentIndex(idx if idx >= 0 else 0)
    combo.blockSignals(False)
    refresh_fields(dock, keep=values["geology_field"])
