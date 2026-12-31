"""
DrillMaster — Cross-Section Generation (V2)
============================================
Projects drillhole trajectories onto a vertical plane defined by a
2-point section line on the QGIS map.

V2 changes:
  - SectionLine computes azimuth, direction label
  - Offset calculated PER trajectory point (not just collar)
  - Real elevation kept separate from exaggerated elevation
  - SectionResult stores section metadata for display
"""

from __future__ import annotations

import colorsys
import hashlib
import math
from dataclasses import dataclass, field
from typing import Optional

from .display_profiles import make_display_transform

from .data_model import (
    CoreImageRecord, DrillHole, GeotechRecord, IntervalRecord,
    TrajectoryPoint)


# Compass directions for 8-sector labeling
_COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


@dataclass
class SectionLine:
    """A section line defined by two points on the map (2D)."""
    x1: float
    y1: float
    x2: float
    y2: float
    name: str = ""        # e.g. "Section 001"
    section_id: int = 0   # auto-incremented

    @property
    def dx(self) -> float:
        return self.x2 - self.x1

    @property
    def dy(self) -> float:
        return self.y2 - self.y1

    @property
    def length(self) -> float:
        return math.hypot(self.dx, self.dy)

    @property
    def unit_x(self) -> float:
        l = self.length
        return self.dx / l if l > 0 else 0.0

    @property
    def unit_y(self) -> float:
        l = self.length
        return self.dy / l if l > 0 else 0.0

    @property
    def normal_x(self) -> float:
        """Unit normal x-component (perpendicular, pointing left of direction)."""
        return -self.unit_y

    @property
    def normal_y(self) -> float:
        """Unit normal y-component (perpendicular, pointing left of direction)."""
        return self.unit_x

    @property
    def azimuth(self) -> float:
        """
        Azimuth of the section line direction (degrees from North).
        0=N, 90=E, 180=S, 270=W.
        Uses map convention: X=East, Y=North.
        """
        if self.length < 1e-9:
            return 0.0
        # atan2(dx, dy) because az=0 is North (Y axis), az=90 is East (X axis)
        az = math.degrees(math.atan2(self.dx, self.dy))
        return az % 360

    def flip(self) -> None:
        """338 — inverse P1/P2 sur place (azimut +180°, même ligne).
        Comme les grands logiciels : « retourner la coupe » sans
        retracer.  azimuth/length/direction_label sont des propriétés
        dérivées : tout suit automatiquement."""
        self.x1, self.x2 = self.x2, self.x1
        self.y1, self.y2 = self.y2, self.y1

    @property
    def direction_label(self) -> str:
        """Ends of the section as read from P1 to P2, e.g. 'NE -> SW'.

        v2.7.6.3 (ORI-03) — correction d'une inversion : l'azimut est la
        direction **de P1 vers P2**. L'extrémité de départ est donc du côté
        opposé (azimut + 180). Une coupe d'azimut 234° se lit « NE -> SW » :
        elle part de son extrémité nord-est et se dirige vers le sud-ouest.
        L'ancienne formule affichait « SW -> NE », en contradiction avec
        l'azimut inscrit juste à côté et avec les repères P1/P2.
        """
        return (f"{compass16(self.azimuth + 180)} -> "
                f"{compass16(self.azimuth)}")

    @property
    def summary(self) -> str:
        """One-line summary for display."""
        return (f"Direction: {self.direction_label}  |  Azimut: {self.azimuth:.0f} deg  |  "
                f"Longueur: {self.length:.0f} m")


_COMPASS16 = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
              "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")


def compass16(az: float) -> str:
    """333/337 — rose 16 secteurs : 290° -> « WNW ».  Partagée par la
    bannière 2D, l'historique et tout affichage de direction (337 :
    UNE seule méthode de lecture, défendable et cohérente)."""
    return _COMPASS16[int((az % 360 + 11.25) / 22.5) % 16]


def _azimuth_to_compass(az: float) -> str:
    """Convert an azimuth angle to an 8-sector compass label."""
    az = az % 360
    sector = int((az + 22.5) / 45) % 8
    return _COMPASS[sector]


@dataclass
class ProjectedPoint:
    """A trajectory point projected onto the section plane."""
    along: float          # distance along the section line
    elevation: float      # REAL elevation (not exaggerated)
    offset: float         # REAL signed perpendicular distance at this point
    depth: float          # down-hole depth
    x_map: float          # original map X
    y_map: float          # original map Y


@dataclass
class ProjectedInterval:
    """An interval (litho/assay) projected onto the section."""
    along_top: float
    along_bottom: float
    elev_top: float       # REAL elevation
    elev_bottom: float    # REAL elevation
    offset: float         # signed lateral offset
    attributes: dict
    hole_id: str
    # v2.7.2 — components (multi-code lithologies, split alterations/
    # mineralizations) and source depths for inspection (V-05).
    components: list = field(default_factory=list)
    from_depth: float = 0.0
    to_depth: float = 0.0


@dataclass
class ProjectedStructure:
    """One point-wise structure measurement projected onto the section.

    v2.9.260 — step 2 of the ``structure`` rendering: the measurement is
    a point at its measured depth (same interpolation contract as the
    QGIS layer and the 3D view); the orientation values stay available
    for the drawing/3D steps without being interpreted here.
    """
    along: float
    elevation: float
    offset: float
    depth: float
    structure_type: str = ""
    dip: Optional[float] = None
    dip_direction: Optional[float] = None
    alpha: Optional[float] = None
    beta: Optional[float] = None
    confidence: Optional[str] = None
    comment: str = ""


@dataclass
class ProjectedHole:
    """A complete drillhole projected onto the section plane."""
    hole_id: str
    offset: float
    points: list[ProjectedPoint] = field(default_factory=list)
    litho: list[ProjectedInterval] = field(default_factory=list)
    assays: list[ProjectedInterval] = field(default_factory=list)
    alterations: list[ProjectedInterval] = field(default_factory=list)
    mineralizations: list[ProjectedInterval] = field(default_factory=list)
    # v2.9.260 — point-wise structure measurements (step 2 rendering).
    structure: list[ProjectedStructure] = field(default_factory=list)
    # v2.9.262 — imagerie de trou : les enregistrements source sont
    # transportés tels quels sur le trou projeté. La piste 2D les dessine
    # à la profondeur source via _band_poly (from/to), et le rendu résout
    # les chemins au moment du dessin (cache ≈ 512 px).
    imagery: list[CoreImageRecord] = field(default_factory=list)
    # v2.9.264 — géotechnique groupée : enregistrements source transportés
    # tels quels (intervalles RQD/CR, points ou intervalles densité).
    geotech: list[GeotechRecord] = field(default_factory=list)
    collar_along: float = 0.0
    collar_elev: float = 0.0
    total_depth: float = 0.0


@dataclass
class SectionResult:
    """Complete result of a section generation."""
    line: SectionLine
    holes: list[ProjectedHole] = field(default_factory=list)
    buffer: float = 50.0
    buffer_mode: str = "collar"  # collar | trajectory
    vertical_exaggeration: float = 1.0
    # Bounding box in REAL section coordinates
    min_along: float = 0.0
    max_along: float = 0.0
    min_elev: float = 0.0       # visual bound (includes small padding)
    max_elev: float = 0.0
    data_min_elev: float = 0.0  # exact trajectory extrema for grid ticks
    data_max_elev: float = 0.0
    # v2.9.0 — topographie : profil de sol (along, elev) le long de la
    # ligne de coupe, ancré aux collets, et sa source ("dem", "csv" ou
    # "collars") — la source pilote le style du trait (plein vs pointillé).
    surface: list = field(default_factory=list)
    surface_source: str = ""
    # v2.9.179 — forages EXCLUS de la coupe par l'utilisateur
    # (proposition validée : buffer sélectionne, l'exclusion retire ;
    # exclu = absent — échelles et ligne de sol recalculées sans lui).
    excluded_hole_ids: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# Core projection
# ---------------------------------------------------------------------------
def compute_isotropic_scales(available_width: float, horizontal_range: float,
                             vertical_exaggeration: float = 1.0) -> tuple[float, float]:
    """Return truthful pixels/unit scales: sy/sx equals vertical exaggeration."""
    sx = max(float(available_width), 1.0) / max(float(horizontal_range), 1e-9)
    return sx, sx * max(float(vertical_exaggeration), 0.01)


def grid_tick_values(minimum: float, maximum: float, step: float) -> list[float]:
    """Return rounded ticks strictly inside the real axis extent."""
    if step <= 0 or maximum < minimum:
        return []
    first = math.ceil(minimum / step) * step
    count = max(int(math.floor((maximum - first) / step + 1e-9)) + 1, 0)
    return [round(first + index * step, 10) for index in range(count)]


def _nice_step(raw: float) -> float:
    """Round a raw step to the nearest 1/2/5×10ⁿ."""
    if raw <= 0:
        return 1.0
    exponent = math.floor(math.log10(raw))
    base = 10 ** exponent
    fraction = raw / base
    if fraction < 1.5:
        return base
    if fraction < 3:
        return 2 * base
    if fraction < 7:
        return 5 * base
    return 10 * base


def depth_tick_steps(total_depth: float, step: float = 0.0,
                     label_every: int = 2) -> tuple[float, float]:
    """Depth backbone steps (v2.7.7).

    Returns ``(major_step, label_step)`` : graduation step and label step.
    ``step <= 0`` selects an automatic 1/2/5×10ⁿ step aiming at ~10-12
    graduations whatever the hole depth ; ``label_every`` is the number of
    graduations between two labels (>= 1).
    """
    every = max(1, int(label_every or 2))
    if not total_depth or total_depth <= 0:
        return (float(step) if step > 0 else 0.0), 0.0
    if step <= 0:
        step = _nice_step(total_depth / 12.0)
    else:
        step = float(step)
    if step <= 0:
        return 0.0, 0.0
    return step, step * every


def project_point_onto_section(
    x: float, y: float, line: SectionLine
) -> tuple[float, float]:
    """
    Project a map point onto the section line.
    Returns (along, offset) where:
      - along = distance along the line from P1
      - offset = signed perpendicular distance (positive = left of direction)
    """
    px = x - line.x1
    py = y - line.y1
    along = px * line.unit_x + py * line.unit_y
    offset = px * line.normal_x + py * line.normal_y
    return along, offset


def point_to_section_segment_distance(along: float, offset: float,
                                      line_length: float) -> float:
    """Euclidean plan distance to the finite P1-P2 segment."""
    if along < 0:
        return math.hypot(along, offset)
    if along > line_length:
        return math.hypot(along - line_length, offset)
    return abs(offset)


def drillhole_buffer_status(
    drillhole: DrillHole,
    line: SectionLine,
    buffer: float,
    buffer_mode: str = "collar",
) -> dict:
    """Return the auditable corridor distance/inclusion for one drillhole."""
    collar_along, collar_offset = project_point_onto_section(
        drillhole.collar.x, drillhole.collar.y, line)
    mode = buffer_mode if buffer_mode in ("collar", "trajectory") else "collar"
    collar_dist = point_to_section_segment_distance(
        collar_along, collar_offset, line.length)
    if mode == "trajectory":
        # v2.9.135 — trou trop loin pour atteindre le corridor : on ne
        # projette pas chaque station. Collet déjà dedans : inclus.
        reach = float(getattr(drillhole, "total_depth", 0.0) or 0.0)
        if math.isfinite(collar_dist) and collar_dist > (buffer + reach):
            return {
                "hole_id": drillhole.hole_id,
                "distance": collar_dist,
                "along": collar_along,
                "included": False,
                "mode": mode,
            }
        if math.isfinite(collar_dist) and collar_dist <= buffer:
            return {
                "hole_id": drillhole.hole_id,
                "distance": collar_dist,
                "along": collar_along,
                "included": True,
                "mode": mode,
            }
        candidates = []
        for point in drillhole.trajectory:
            along, offset = project_point_onto_section(point.x, point.y, line)
            distance = point_to_section_segment_distance(
                along, offset, line.length)
            candidates.append((distance, along))
        if candidates:
            distance, nearest_along = min(candidates, key=lambda value: value[0])
            included = distance <= buffer
        else:
            distance, nearest_along, included = float("inf"), collar_along, False
    else:
        distance = point_to_section_segment_distance(
            collar_along, collar_offset, line.length)
        nearest_along = collar_along
        included = distance <= buffer
    return {
        "hole_id": drillhole.hole_id,
        "distance": distance,
        "along": nearest_along,
        "included": included,
        "mode": mode,
    }


def group_shared_collars(
    drillholes: list[DrillHole], tolerance: float = 0.1
) -> list[list[DrillHole]]:
    """Group true XYZ collar coincidences, independent of section projection."""
    tolerance = max(float(tolerance), 0.0)
    groups: list[list[DrillHole]] = []
    for drillhole in sorted(drillholes, key=lambda value: value.hole_id):
        target = None
        for group in groups:
            reference = group[0].collar
            collar = drillhole.collar
            if (math.hypot(collar.x - reference.x,
                           collar.y - reference.y) <= tolerance
                    and abs(collar.z - reference.z) <= tolerance):
                target = group
                break
        if target is None:
            target = []
            groups.append(target)
        target.append(drillhole)
    return groups


def compute_buffer_diagnostics(
    drillholes: list[DrillHole], line: SectionLine, buffer: float,
    buffer_mode: str = "collar",
) -> list[dict]:
    """Return sorted inclusion diagnostics for display and testing."""
    statuses = [
        drillhole_buffer_status(dh, line, buffer, buffer_mode)
        for dh in drillholes if dh.trajectory
    ]
    return sorted(statuses, key=lambda status: (
        not status["included"], status["distance"], status["hole_id"]))


def generate_section(
    drillholes: list[DrillHole],
    line: SectionLine,
    buffer: float = 50.0,
    vertical_exaggeration: float = 1.0,
    buffer_mode: str = "collar",
    surface=None,
    surface_source: str = "",
    excluded_hole_ids=None,
    display_config=None,
) -> SectionResult:
    """Project drillholes onto a vertical section plane.

    ``buffer_mode='collar'`` is the predictable geological corridor rule: a
    hole is selected from the Euclidean map distance of its collar to the
    finite section segment (standard rounded buffer around P1/P2). ``trajectory`` is available for
    deviated holes whose trace
    enters the corridor even when their collar starts outside it.

    ``surface`` (v2.9.0) — optional ground-surface profile
    ``(along, elev)`` ALREADY sampled and anchored to the collars by the
    caller (core.topography): stored on the result and extending the
    vertical VISUAL extent so the ground line is never clipped.  The grid
    ticks keep the trajectory extrema — the surface is context, not data.
    ``surface_source`` is "dem" | "csv" | "collars" and drives the line
    style (solid for measured sources, dashed for the collar-only
    interpolation — lower visual confidence, same shape information).
    """
    buffer_mode = buffer_mode if buffer_mode in ("collar", "trajectory") else "collar"
    # v2.9.179 — exclusions utilisateur (proposition validée) : un
    # forage exclu est ABSENT du résultat — les échelles (Jenks) et la
    # ligne de sol se recalculent donc sans lui (l'appelant filtre
    # aussi ses collets pour le MNT).
    excluded = {str(h) for h in (excluded_hole_ids or []) if h}
    result = SectionResult(
        line=line,
        buffer=buffer,
        buffer_mode=buffer_mode,
        excluded_hole_ids=sorted(excluded),
        vertical_exaggeration=vertical_exaggeration,
    )
    if surface:
        result.surface = list(surface)
        result.surface_source = (
            surface_source if surface_source in ("dem", "csv", "collars") else "")

    if line.length < 1e-9:
        return result

    all_along = []
    all_elev = []

    for dh in drillholes:
        if not dh.trajectory:
            continue
        if dh.hole_id in excluded:
            continue
        # v2.9.289 — profil d'affichage par type d'ouvrage (RC/DD = None).
        T = make_display_transform(dh, display_config)

        collar_along, collar_offset = project_point_onto_section(
            dh.collar.x, dh.collar.y, line
        )
        status = drillhole_buffer_status(dh, line, buffer, buffer_mode)
        if not status["included"]:
            continue

        ph = ProjectedHole(
            hole_id=dh.hole_id,
            offset=collar_offset,
            collar_along=collar_along,
            collar_elev=dh.collar.z,
            total_depth=dh.total_depth,
        )

        # Project all trajectory points — each with its OWN offset
        for tp in dh.trajectory:
            along, offset = project_point_onto_section(tp.x, tp.y, line)
            # Store REAL elevation (no exaggeration here) — v2.9.289 :
            # l'AXE vertical d'affichage peut être transformé par profil.
            elev = T(tp.z) if T else tp.z
            ph.points.append(ProjectedPoint(
                along=along,
                elevation=elev,
                offset=offset,
                depth=tp.depth,
                x_map=tp.x,
                y_map=tp.y,
            ))
            all_along.append(along)
            all_elev.append(elev)

        # v2.9.316 — EOH ACTIF : si total_depth dépasse la trajectoire,
        # la trace est prolongée dans la dernière direction jusqu'à
        # l'EOH — le barreau EOH, les graduations et la piste profondeur
        # suivent la profondeur modifiée (« c'est la profondeur aussi »).
        td_eoh = float(getattr(dh, "total_depth", 0.0) or 0.0)
        if td_eoh > 0 and ph.points and \
                td_eoh > ph.points[-1].depth + 1e-9:
            lp = ph.points[-1]
            if len(ph.points) >= 2:
                pp = ph.points[-2]
                dd = lp.depth - pp.depth
                if dd > 1e-9:
                    ka = (lp.along - pp.along) / dd
                    ke = (lp.elevation - pp.elevation) / dd
                    ko = (lp.offset - pp.offset) / dd
                else:
                    ka = ke = ko = 0.0
            else:
                ka, ke, ko = 0.0, -1.0, 0.0
            ext = td_eoh - lp.depth
            ph.points.append(ProjectedPoint(
                along=lp.along + ka * ext,
                elevation=lp.elevation + ke * ext,
                offset=lp.offset + ko * ext,
                depth=td_eoh,
                x_map=lp.x_map, y_map=lp.y_map))
            all_along.append(ph.points[-1].along)
            all_elev.append(ph.points[-1].elevation)

        # Project litho
        if dh.litho:
            ph.litho = _project_intervals(dh, dh.litho, line)

        # Project assays
        if dh.assays:
            ph.assays = _project_intervals(dh, dh.assays, line)

        # v2.7.2 — project alterations and mineralizations as their own tracks
        if getattr(dh, "alterations", None):
            ph.alterations = _project_intervals(dh, dh.alterations, line)
        if getattr(dh, "mineralizations", None):
            ph.mineralizations = _project_intervals(
                dh, dh.mineralizations, line)

        # v2.9.260 — project point-wise structure measurements (step 2).
        if getattr(dh, "structure", None):
            ph.structure = _project_structures(dh, dh.structure, line)

        # v2.9.262 — imagerie : on transporte les enregistrements source.
        # Aucune découpe ni interpolation n'est nécessaire ici : le rendu
        # 2D place chaque bande à son from/to via _depth_tick_anchor.
        if getattr(dh, "imagery", None):
            ph.imagery = sorted(
                list(dh.imagery),
                key=lambda record: (float(record.from_m), float(record.to_m)))

        # v2.9.264 — géotechnique groupée : mêmes enregistrements source.
        if getattr(dh, "geotech", None):
            ph.geotech = list(dh.geotech)

        # v2.9.289 — intervalles/structures sur l'AXE transformé (jamais
        # par intervalle : from/to réels conservés, positions cohérentes).
        if T:
            for lst in (ph.litho, ph.assays, ph.alterations,
                        ph.mineralizations):
                for iv in lst:
                    iv.elev_top = T(iv.elev_top)
                    iv.elev_bottom = T(iv.elev_bottom)
            for st in ph.structure:
                st.elevation = T(st.elevation)

        result.holes.append(ph)

    # Bounding box in REAL coordinates
    if all_along:
        # The distance axis is defined from P1=0 to P2=line.length, not from
        # the first/last visible hole. Truly overhanging trajectories remain
        # visible beyond those endpoints.
        result.min_along = min(0.0, min(all_along))
        result.max_along = max(line.length, max(all_along))
        result.data_min_elev = min(all_elev)
        result.data_max_elev = max(all_elev)
        # Respiration verticale : ≥ 2 m (v2.9.68) / 2 % si plus grand
        # (v2.9.0 — ground line never clipped) ; ticks = data extrema.
        from .topography import merge_surface_into_range
        result.min_elev, result.max_elev = merge_surface_into_range(
            result.data_min_elev, result.data_max_elev, result.surface)
    else:
        result.min_along = 0.0
        result.max_along = line.length
        result.min_elev = 0.0
        result.max_elev = 100.0
        result.data_min_elev = 0.0
        result.data_max_elev = 100.0

    return result


def _project_structures(
    dh: DrillHole,
    records: list,
    line: SectionLine,
) -> list[ProjectedStructure]:
    """Project point-wise structure measurements at their measured depth.

    v2.9.260 (step 2).  Uses the same trajectory interpolation as the
    QGIS ``Structures`` layer (``geometry.depth_to_xyz``) so the section
    always agrees with the map layer.  A measurement outside the
    trajectory is skipped, never invented.
    """
    from .geometry import depth_to_xyz

    result = []
    for record in records:
        xyz = depth_to_xyz(dh.trajectory, float(record.depth))
        if xyz is None:
            continue
        along, offset = project_point_onto_section(xyz[0], xyz[1], line)
        result.append(ProjectedStructure(
            along=along,
            elevation=float(xyz[2]),
            offset=offset,
            depth=float(record.depth),
            structure_type=str(record.type or ""),
            dip=record.dip,
            dip_direction=record.dip_direction,
            alpha=record.alpha,
            beta=record.beta,
            confidence=record.confidence,
            comment=str(record.comment or ""),
        ))
    return result


def _project_intervals(
    dh: DrillHole,
    intervals: list[IntervalRecord],
    line: SectionLine,
) -> list[ProjectedInterval]:
    """Project intervals with per-point offset."""
    from .geometry import depth_to_xyz

    result = []
    for iv in intervals:
        top_xyz = depth_to_xyz(dh.trajectory, iv.from_depth)
        bot_xyz = depth_to_xyz(dh.trajectory, iv.to_depth)
        if top_xyz is None or bot_xyz is None:
            continue

        top_along, top_off = project_point_onto_section(top_xyz[0], top_xyz[1], line)
        bot_along, bot_off = project_point_onto_section(bot_xyz[0], bot_xyz[1], line)

        result.append(ProjectedInterval(
            along_top=top_along,
            along_bottom=bot_along,
            elev_top=top_xyz[2],       # REAL elevation
            elev_bottom=bot_xyz[2],    # REAL elevation
            offset=(top_off + bot_off) / 2,  # average offset
            attributes=iv.attributes,
            hole_id=dh.hole_id,
            components=list(iv.components or []),
            from_depth=iv.from_depth,
            to_depth=iv.to_depth,
        ))
    return result



# ---------------------------------------------------------------------------
# Assay value classification (used for assay bar colours on sections)
# ---------------------------------------------------------------------------
CLASSIFICATION_METHODS: dict[str, str] = {
    "linear":   "Continu — linéaire (min-max)",
    "log":      "Continu — logarithmique",
    "equal":    "Classes — intervalles égaux",
    "quantile": "Classes — quantiles",
    "jenks":    "Classes — Jenks (ruptures naturelles)",
    "manual":   "Classes — seuils manuels",
}

# 372 — retour écran (« vert sombre puis clair, c'est bizarre ») :
# TOUTES les palettes montent du CLAIR vers le SOMBRE quand la teneur
# augmente (règle séquentielle, luminance décroissante de bout en bout).
# v2.9.396 — palettes enrichies : vrais dégradés multi-points (9 stops
# pour Viridis/Plasma…), variantes inversées « _r », palettes
# personnalisées « custom:<nom> » (SCALE_OPTIONS["custom_ramps"]).
# Les stops sont écrits du ratio 0 (faible) vers 1 (fort).
_RAMP_BASE: dict[str, tuple] = {
    "grade": ("Vert - jaune - rouge (faible -> fort)",
              ("#00C800", "#FFDC00", "#FF0000")),
    # clé historique : jaune -> violet (Viridis inversé)
    "viridis": ("Viridis inversé (jaune -> vert -> violet, clair -> foncé)",
                ("#FDE725", "#AADC32", "#5DC863", "#27AD81", "#21908C",
                 "#2C728E", "#3B528B", "#472D7B", "#440154")),
    "blue_red": ("Bleus (clair -> foncé)",
                 ("#DEEBF7", "#4292C6", "#08306B")),
    "plasma": ("Plasma (bleu -> violet -> jaune)",
               ("#0D0887", "#46039F", "#7201A8", "#9C179E", "#BD3786",
                "#D8576B", "#ED7953", "#FB9F3A", "#F0F921")),
    "magma": ("Magma (noir -> magenta -> crème)",
              ("#000004", "#2B115F", "#721F81", "#B63679", "#F1605D",
               "#FEAF77", "#FCFDBF")),
    "cividis": ("Cividis (daltonien : bleu -> jaune)",
                ("#00204D", "#31446B", "#666970", "#958F78", "#CBBA69",
                 "#FFEA46")),
    "turbo": ("Turbo (arc-en-ciel perceptuel)",
              ("#30123B", "#4662D7", "#36AAF9", "#1AE4B6", "#72FE5E",
               "#C7EF34", "#FABA39", "#F66B19", "#CB2A04", "#7A0403")),
    "diverging": ("Divergent (bleu -> blanc -> rouge, avec pivot)",
                  ("#2166AC", "#67A9CF", "#D1E5F0", "#F7F7F7", "#FDDBC7",
                   "#EF8A62", "#B2182B")),
}
_RAMP_STOPS: dict[str, tuple] = {k: v[1] for k, v in _RAMP_BASE.items()}


def _build_assay_ramps() -> dict[str, str]:
    out: dict[str, str] = {}
    for key, (label, _stops) in _RAMP_BASE.items():
        out[key] = label
    for key, (label, _stops) in _RAMP_BASE.items():
        out[key + "_r"] = label.split(" (")[0] + " — INVERSÉ"
    return out


ASSAY_RAMPS: dict[str, str] = _build_assay_ramps()

LD_COLOR = "#B0B0B0"     # classe « ≤ LD » (gris neutre)
LD_RATIO = -1.0          # ratio sentinelle → assay_ramp_rgb → LD_COLOR

COLOR_MODES: dict[str, str] = {
    "rank": "Par rang de classe (couleurs réparties)",
    "value": "Par valeur (proportionnel à la teneur)",
}

_SCALE_OPTIONS_DEFAULT: dict = {
    "cap_percentile": 50.0,    # 50 = aucun plafond ; sinon P50..P99.9
    "cap_enabled": False,      # v2.9.397 - activation explicite du plafond
    "cap_percentile_ui": 98.0, # v2.9.397 - valeur UI conservee si desactive
    "color_mode": "rank",
    "pivots": {},              # {element: valeur pivot} (echelle divergente)
    "ld_enabled": True,
    "ld": {},                  # {element: limite de detection}
    "custom_ramps": {},        # {nom: [#RRGGBB, ...]}
}
_SCALE_OPTIONS: dict = {}


def _hex_ok(c) -> bool:
    c = str(c or "").strip()
    return (len(c) == 7 and c[0] == "#"
            and all(ch in "0123456789abcdefABCDEF" for ch in c[1:]))


def normalize_scale_options(opts) -> dict:
    """Options d'échelle propres (types/bornes garantis)."""
    base = dict(_SCALE_OPTIONS_DEFAULT)
    base["pivots"] = {}
    base["ld"] = {}
    base["custom_ramps"] = {}
    o = opts if isinstance(opts, dict) else {}
    try:
        cap = float(o.get("cap_percentile", 50.0) or 50.0)
    except (TypeError, ValueError):
        cap = 50.0
    cap_ui_raw = o.get("cap_percentile_ui", cap)
    try:
        cap_ui = float(cap_ui_raw if cap_ui_raw is not None else 98.0)
    except (TypeError, ValueError):
        cap_ui = 98.0
    cap_ui = cap_ui if 50.0 < cap_ui < 100.0 else 98.0
    cap_enabled = bool(o.get("cap_enabled", 50.0 < cap < 100.0))
    cap = cap if 50.0 < cap < 100.0 else 50.0
    base["cap_enabled"] = bool(cap_enabled and cap > 50.0)
    base["cap_percentile"] = cap if base["cap_enabled"] else 50.0
    base["cap_percentile_ui"] = cap if cap > 50.0 else cap_ui
    mode = str(o.get("color_mode") or "rank")
    base["color_mode"] = mode if mode in COLOR_MODES else "rank"
    base["ld_enabled"] = bool(o.get("ld_enabled", True))
    for key in ("pivots", "ld"):
        raw = o.get(key)
        if isinstance(raw, dict):
            for el, v in raw.items():
                try:
                    fv = float(v)
                except (TypeError, ValueError):
                    continue
                if math.isfinite(fv):
                    base[key][str(el)] = fv
    raw = o.get("custom_ramps")
    if isinstance(raw, dict):
        for name, stops in raw.items():
            clean = [str(c).strip().upper() for c in (stops or [])
                     if _hex_ok(c)]
            nm = str(name).strip()
            if nm and len(clean) >= 2:
                base["custom_ramps"][nm] = clean
    return base


def set_scale_options(opts) -> dict:
    """Enregistre les options d'échelle actives (registre global)."""
    global _SCALE_OPTIONS
    _SCALE_OPTIONS = normalize_scale_options(opts)
    return _SCALE_OPTIONS


def get_scale_options() -> dict:
    if not _SCALE_OPTIONS:
        set_scale_options({})
    return _SCALE_OPTIONS


def custom_ramp_keys() -> list[str]:
    return [f"custom:{n}" for n in sorted(get_scale_options()["custom_ramps"])]


def ramp_label(key: str) -> str:
    if key in ASSAY_RAMPS:
        return ASSAY_RAMPS[key]
    if str(key).startswith("custom:"):
        return "Perso — " + str(key)[7:]
    return str(key)


def _finite_numbers(values):
    return [
        float(v) for v in values
        if isinstance(v, (int, float)) and math.isfinite(float(v))
    ]


def jenks_breaks(values: list[float], n_classes: int = 7) -> list[float]:
    """Compute Fisher-Jenks natural breaks with bounded input size."""
    data = sorted(_finite_numbers(values))
    if not data:
        return []
    unique_count = len(set(data))
    classes = max(1, min(int(n_classes), unique_count))
    if classes == 1:
        return [data[0], data[-1]]
    # O(n²k) dynamic programming: deterministic quantile sampling prevents
    # large assay files from freezing the QGIS UI.
    if len(data) > 500:
        source = data
        data = [
            source[round(i * (len(source) - 1) / 499)]
            for i in range(500)
        ]
    n = len(data)
    lower = [[0] * (classes + 1) for _ in range(n + 1)]
    variance = [[float("inf")] * (classes + 1) for _ in range(n + 1)]
    for column in range(1, classes + 1):
        lower[0][column] = 1
        variance[0][column] = 0.0

    for length in range(1, n + 1):
        s1 = s2 = weight = 0.0
        current_variance = 0.0
        for offset in range(1, length + 1):
            lower_index = length - offset + 1
            value = data[lower_index - 1]
            weight += 1.0
            s1 += value
            s2 += value * value
            current_variance = s2 - (s1 * s1) / weight
            previous = lower_index - 1
            if previous:
                for column in range(2, classes + 1):
                    candidate = current_variance + variance[previous][column - 1]
                    if variance[length][column] >= candidate:
                        lower[length][column] = lower_index
                        variance[length][column] = candidate
        lower[length][1] = 1
        variance[length][1] = current_variance

    breaks = [data[0]] + [data[-1]] * classes
    position = n
    for column in range(classes, 1, -1):
        index = max(int(lower[position][column]) - 2, 0)
        breaks[column - 1] = data[index]
        position = max(int(lower[position][column]) - 1, 0)
    return breaks


def adaptive_break_step(vmin: float, vmax: float) -> float:
    """358 — pas d'arrondi 1/2/5×10ⁿ adapté à l'ÉTENDUE réelle des
    données (pas à leur magnitude) : « comprend vraiment les
    données ».  ~12 classes visées → bornes rondes ET nombreuses
    (Rb 6–1636 → pas 200 ; Li 100–12200 → pas 1000)."""
    span = max(float(vmax) - float(vmin), 1e-9)
    target = span / 12.0
    exp = 10.0 ** math.floor(math.log10(target))
    for m in (1.0, 2.0, 5.0, 10.0):
        if m * exp >= target:
            return float(m * exp)
    return 10.0 * exp


def round_jenks_breaks(boundaries: list[float]) -> tuple[list[float], float]:
    """367 — bornes = GRILLE complète de multiples du pas qui couvre
    les données (retour « les ruptures sont pas grandes ?? » : bornes
    206,3 / 2 100 et dernière classe 12 100–12 200 minuscule).  Plus
    aucune borne hors grille, plus aucune classe microscopique :
    first = floor(min/pas), last = ceil(max/pas).  Si trop de classes,
    le pas double (reste 1/2/5×10ⁿ)."""
    if len(boundaries) < 3:
        return list(boundaries), 0.0
    lo = float(boundaries[0])
    hi = float(boundaries[-1])
    step = adaptive_break_step(lo, hi)
    while math.ceil(hi / step) - math.floor(lo / step) > 10:
        step *= 2.0
    first = math.floor(lo / step) * step
    last = math.ceil(hi / step) * step
    count = int(round((last - first) / step))
    rounded = [round(first + i * step, 10) for i in range(count + 1)]
    return rounded, step


def assay_class_decimals(bounds: list[float]) -> int:
    """v2.9.395 — décimales d'affichage des bornes d'un jeu de classes.

    Deux bornes voisines ne doivent JAMAIS s'écrire pareil : c'est ce
    qui produisait les lignes absurdes « 0.01 – 0.01 » / « 0.02 – 0.02 »
    dans les légendes (bornes réelles distinctes, arrondies à la même
    chaîne).  On part du plus petit écart entre bornes, puis on augmente
    jusqu'à obtenir des libellés strictement différents ET fidèles à
    moins de 10 % de cet écart (au-delà, la borne affichée mentirait).
    """
    vals = [
        float(b) for b in (bounds or [])
        if isinstance(b, (int, float)) and math.isfinite(float(b))
    ]
    if len(vals) < 2:
        return 3
    gaps = [b - a for a, b in zip(vals, vals[1:]) if b > a]
    if not gaps:
        return 3
    gap = min(gaps)
    decimals = min(9, max(0, int(math.ceil(-math.log10(gap)))))
    while decimals < 9:
        labels = [f"{v:.{decimals}f}" for v in vals]
        max_error = max(abs(v - round(v, decimals)) for v in vals)
        if len(set(labels)) == len(labels) and max_error <= 0.1 * gap:
            break
        decimals += 1
    return decimals


def format_assay_bound(value: float, decimals: int) -> str:
    """Écrit une borne sans notation scientifique, zéros inutiles ôtés.

    ``decimals`` garantit la précision minimale (bornes voisines
    distinctes) ; le rognage des zéros finaux garde « 0.002 » plutôt que
    « 0.0020 », comme les légendes géologiques usuelles.
    """
    try:
        text = f"{float(value):.{max(0, int(decimals))}f}"
    except (TypeError, ValueError):
        return str(value)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("", "-0"):
        return "0"
    return text


def assay_class_boundaries(scale: dict) -> list[float]:
    """v2.9.395 — bornes de classes STRICTEMENT croissantes.

    SOURCE UNIQUE des classes : coupe 2D, légendes 2D/3D, export PNG et
    style QGIS lisent tous cette fonction.  Les bornes dupliquées
    (quantiles ou Jenks sur des valeurs répétées, seuils manuels hors
    plage) créaient des classes nulles « 0.01 – 0.01 » et décalaient les
    couleurs entre la bande dessinée et sa légende.
    """
    vmin = float(scale.get("vmin", 0.0) or 0.0)
    vmax = float(scale.get("vmax", 1.0) or 1.0)
    if not (vmax > vmin):
        return []
    method = str(scale.get("method", "linear") or "linear")
    n = max(2, int(scale.get("n_classes", 5) or 5))
    if method in ("equal", "quantile", "jenks"):
        raw = list(scale.get("boundaries") or [])
    elif method == "manual":
        raw_breaks = scale.get("manual_breaks") or []
        if isinstance(raw_breaks, dict):
            # Style per-element transmis brut : on ne retient que les
            # seuils sans code (le premier élément).
            raw_breaks = raw_breaks.get("") or []
        breaks = sorted({
            float(b) for b in raw_breaks
            if isinstance(b, (int, float)) and math.isfinite(float(b))
        })
        raw = [vmin] + [b for b in breaks if vmin < b < vmax] + [vmax]
    elif method == "log":
        lo = max(float(scale.get("vmin_log", 1e-9) or 1e-9), 1e-12)
        hi = max(vmax, lo * 10.0)
        raw = [lo * ((hi / lo) ** (i / n)) for i in range(n + 1)]
        if vmin < lo:
            raw[0] = vmin
    else:
        step = (vmax - vmin) / float(n)
        raw = [vmin + i * step for i in range(n + 1)]

    out: list[float] = []
    for value in raw:
        try:
            bound = float(value)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(bound):
            continue
        if not out or bound > out[-1]:
            out.append(bound)
    if len(out) < 2:
        return [vmin, vmax]
    return out


def _percentile(sorted_vals: list[float], pct: float) -> float:
    """Percentile par interpolation linéaire (valeurs triées)."""
    if not sorted_vals:
        return 0.0
    idx = (len(sorted_vals) - 1) * float(pct) / 100.0
    lo = int(math.floor(idx))
    hi = min(lo + 1, len(sorted_vals) - 1)
    t = idx - lo
    return sorted_vals[lo] * (1 - t) + sorted_vals[hi] * t


def _value_ratio(v: float, vmin: float, vmax: float,
                 pivot: Optional[float] = None, log: bool = False,
                 vmin_log: float = 1e-9) -> float:
    """Ratio couleur 0..1 d'une VALEUR (proportionnel), avec pivot
    optionnel : le pivot tombe toujours au milieu (0.5) de la rampe."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 0.0
    if log:
        lo = max(float(vmin_log), 1e-12)
        hi = max(float(vmax), lo * 10.0)
        if v <= lo:
            return 0.0
        a, b, x = math.log10(lo), math.log10(hi), math.log10(v)
        pv = (math.log10(pivot) if pivot and pivot > lo else None)
    else:
        a, b, x = float(vmin), float(vmax), v
        pv = pivot
    if b <= a:
        return 0.5
    if pv is not None and a < pv < b:
        if x <= pv:
            r = 0.5 * (x - a) / (pv - a)
        else:
            r = 0.5 + 0.5 * (x - pv) / (b - pv)
    else:
        r = (x - a) / (b - a)
    return min(max(r, 0.0), 1.0)


def _class_ratio(scale: dict, index: int, bounds: list[float]) -> float:
    """Ratio couleur de la classe ``index`` (source unique coupe +
    légendes + QGIS).  Mode « rank » : réparti par rang ; mode
    « value » (ou pivot actif) : proportionnel à la valeur centrale."""
    count = len(bounds) - 1
    if count <= 1:
        return 0.5
    pivot = scale.get("pivot")
    if scale.get("color_mode") == "value" or pivot is not None:
        vmin = float(scale.get("vmin", bounds[0]))
        vmax = float(scale.get("vmax", bounds[-1]))
        if scale.get("cap_active") and index == count - 1:
            return 1.0   # classe ouverte « ≥ plafond » = couleur maximale
        mid = (bounds[index] + bounds[index + 1]) / 2.0
        return _value_ratio(mid, vmin, vmax, pivot)
    return index / max(count - 1, 1)


def assay_ld_entry(scale: dict) -> Optional[dict]:
    """Entrée de légende « ≤ LD » (gris) ou None si inactive."""
    lod = scale.get("lod")
    if lod is None:
        return None
    decimals = assay_class_decimals([float(lod), float(lod) * 2 or 1.0])
    return {
        "lower": None,
        "upper": float(lod),
        "ratio": LD_RATIO,
        "lower_text": "<",
        "upper_text": format_assay_bound(float(lod), decimals),
        "label": "≤ LD (" + format_assay_bound(float(lod), decimals) + ")",
        "color": LD_COLOR,
    }


def assay_class_table(scale: dict) -> list[dict]:
    """v2.9.395 — classes prêtes à afficher (bornes + ratio + libellés).

    Le ratio de couleur est calculé sur le nombre RÉEL de classes : la
    bande de la coupe et la pastille de légende ont donc toujours la
    même couleur pour une même classe.

    v2.9.396 — ratio « par valeur » / pivot, et dernière classe ouverte
    quand un plafond percentile est actif (borne haute = vrai max).
    """
    vmin = float(scale.get("vmin", 0.0) or 0.0)
    vmax = float(scale.get("vmax", 1.0) or 1.0)
    bounds = assay_class_boundaries(scale)
    if len(bounds) < 2:
        decimals = assay_class_decimals([vmin, vmax])
        return [{
            "lower": vmin,
            "upper": vmax,
            "ratio": 0.5,
            "lower_text": format_assay_bound(vmin, decimals),
            "upper_text": format_assay_bound(vmax, decimals),
        }]
    decimals = assay_class_decimals(bounds)
    count = len(bounds) - 1
    rows = [
        {
            "lower": bounds[i],
            "upper": bounds[i + 1],
            "ratio": _class_ratio(scale, i, bounds),
            "lower_text": format_assay_bound(bounds[i], decimals),
            "upper_text": format_assay_bound(bounds[i + 1], decimals),
        }
        for i in range(count)
    ]
    true_max = scale.get("true_vmax")
    if (scale.get("cap_active") and true_max is not None
            and float(true_max) > bounds[-1]):
        last = rows[-1]
        last["upper"] = float(true_max)
        last["upper_text"] = format_assay_bound(float(true_max), decimals)
        last["open_ended"] = True
    return rows



def _hybrid_breaks(vals: list[float], n_classes: int = 7) -> list[float]:
    """v2.9.397 - proposition hybride: candidats auto + bornes lisibles."""
    data = sorted(_finite_numbers(vals))
    if len(data) < 2:
        return []
    n = max(2, int(n_classes))
    vmin, vmax = float(data[0]), float(data[-1])
    if not (vmax > vmin):
        return []

    def _nice_readable_break(x):
        if x == 0:
            return 0.0
        sign = 1.0 if x > 0 else -1.0
        ax = abs(float(x))
        exp = math.floor(math.log10(ax))
        base = 10 ** exp
        f = ax / base
        for nf in (1.0, 2.0, 2.5, 5.0, 10.0):
            if f <= nf + 1e-12:
                return sign * nf * base
        return sign * 10.0 * base

    def _dedupe_clean(raw):
        out = []
        for b in raw:
            try:
                b = float(b)
            except Exception:
                continue
            if not math.isfinite(b) or not (vmin < b < vmax):
                continue
            rb = float(_nice_readable_break(b))
            if not (vmin < rb < vmax):
                rb = b
            if not out or rb > out[-1] + 1e-12 * max(1.0, abs(out[-1])):
                out.append(rb)
        if len(out) > n - 1:
            idxs = [round(i * (len(out) - 1) / max(1, n - 2)) for i in range(n - 1)]
            out = [out[i] for i in sorted(set(idxs))]
        return out[:n - 1]

    candidates = []
    qbounds = []
    for i in range(n + 1):
        idxq = (len(data) - 1) * i / n
        lo = int(math.floor(idxq)); hi = min(lo + 1, len(data) - 1)
        t = idxq - lo
        qbounds.append(data[lo] * (1 - t) + data[hi] * t)
    candidates.append(_dedupe_clean(qbounds[1:-1]))
    try:
        jraw = jenks_breaks(data, n)
        jb, _ = round_jenks_breaks(jraw)
        candidates.append(_dedupe_clean(jb[1:-1]))
    except Exception:
        pass
    pos = [v for v in data if v > 0]
    if len(pos) >= max(5, n) and min(pos) > 0:
        lp = [math.log10(v) for v in pos]
        lbounds = []
        for i in range(n + 1):
            idxq = (len(lp) - 1) * i / n
            lo = int(math.floor(idxq)); hi = min(lo + 1, len(lp) - 1)
            t = idxq - lo
            lbounds.append(10 ** (lp[lo] * (1 - t) + lp[hi] * t))
        candidates.append(_dedupe_clean(lbounds[1:-1]))

    best, best_score = [], -1e18
    for br in candidates:
        br = sorted(set([b for b in br if vmin < b < vmax]))
        if len(br) != n - 1:
            br = _dedupe_clean(qbounds[1:-1])
        if len(br) != n - 1:
            continue
        bounds = [vmin] + br + [vmax]
        counts = [0] * (len(bounds) - 1)
        for v in data:
            for i in range(len(bounds) - 1):
                lo, hi = bounds[i], bounds[i + 1]
                last = i == len(bounds) - 2
                if (lo <= v < hi) or (last and lo <= v <= hi):
                    counts[i] += 1
                    break
        nz = sum(1 for c in counts if c > 0)
        minc = min(counts) if counts else 0
        spread = (max(counts) - min(counts)) / max(1, len(data))
        readable = 0
        for b in br:
            ax = abs(b)
            if ax <= 0:
                readable += 1; continue
            f = ax / (10 ** math.floor(math.log10(ax)))
            if any(abs(f - nf) < 1e-6 for nf in (1, 2, 2.5, 5, 10)):
                readable += 1
        score = nz * 10 + minc * 0.1 - spread * 2 + readable * 0.5
        if score > best_score:
            best_score, best = score, br
    return best or _dedupe_clean(qbounds[1:-1])

def compute_assay_scale(values: list[float], method: str = "linear",
                        n_classes: int = 5,
                        manual_breaks: list[float] = None,
                        round_breaks: bool = True,
                        element: Optional[str] = None) -> dict:
    """Build a reusable assay scale for both the map and section views.

    v2.9.396 — options d'échelle (registre ``SCALE_OPTIONS``) :
      * LD de l'élément : les valeurs ≤ LD sont exclues du calcul des
        classes et peintes en gris (classe « ≤ LD ») ;
      * plafond percentile : les classes/bornes sont calculées sur les
        valeurs ramenées au Pxx ; la dernière classe est ouverte ;
      * pivot (échelle divergente) et mode de couleur « par valeur ».
    """
    all_vals = _finite_numbers(values)
    opts = get_scale_options()
    code = str(element or "")
    selected_method = method if method in CLASSIFICATION_METHODS else "linear"
    clean_breaks = sorted(set(_finite_numbers(manual_breaks or [])))
    if selected_method == "manual" and not clean_breaks:
        selected_method = "linear"

    # --- LD : exclure les valeurs censurées du calcul des classes ---
    lod = None
    vals = all_vals
    if opts.get("ld_enabled", True) and code in opts["ld"]:
        cand = float(opts["ld"][code])
        above = [v for v in all_vals if v > cand]
        if cand > 0 and len(set(above)) >= 2 and len(above) < len(all_vals):
            lod, vals = cand, above

    # --- plafond percentile ---
    cap_active = False
    true_vmax = max(vals) if vals else 1.0
    cap_val = None
    cap_pct = float(opts.get("cap_percentile", 50.0))
    if vals and 50.0 < cap_pct < 100.0:
        sv = sorted(vals)
        cv = _percentile(sv, cap_pct)
        if sv[0] < cv < true_vmax:
            cap_active, cap_val = True, cv
    calc_vals = ([min(v, cap_val) for v in vals] if cap_active else vals)

    scale = {
        "method": selected_method,
        "n_classes": (len(clean_breaks) + 1 if selected_method == "manual"
                      else max(2, int(n_classes))),
        "vmin": min(calc_vals) if calc_vals else 0.0,
        "vmax": (cap_val if cap_active else
                 (max(calc_vals) if calc_vals else 1.0)),
        "boundaries": [],
        "raw_boundaries": [],
        "manual_breaks": clean_breaks,
        "round_breaks": bool(round_breaks),
        "rounding_step": 0.0,
        "color_mode": opts.get("color_mode", "rank"),
        "pivot": (opts["pivots"].get(code) if code else None),
        "lod": lod,
        "cap_active": cap_active,
        "cap_percentile": cap_pct if cap_active else None,
        "true_vmax": true_vmax if cap_active else None,
    }
    if not calc_vals:
        return scale
    vals = calc_vals

    vmin, vmax = scale["vmin"], scale["vmax"]
    n = scale["n_classes"]

    if selected_method == "equal":
        step = (vmax - vmin) / n if vmax > vmin else 1.0
        scale["boundaries"] = [vmin + i * step for i in range(n + 1)]
    elif selected_method == "quantile":
        svals = sorted(vals)
        bounds = []
        for i in range(n + 1):
            idx = (len(svals) - 1) * i / n
            lo = int(math.floor(idx))
            hi = min(lo + 1, len(svals) - 1)
            t = idx - lo
            bounds.append(svals[lo] * (1 - t) + svals[hi] * t)
        scale["boundaries"] = bounds
    elif selected_method == "hybrid":
        raw = [vmin] + _hybrid_breaks(vals, n) + [vmax]
        scale["raw_boundaries"] = list(raw)
        bounds = raw
        scale["boundaries"] = bounds
        scale["n_classes"] = max(len(bounds) - 1, 1)
    elif selected_method == "jenks":
        raw = jenks_breaks(vals, n)
        scale["raw_boundaries"] = list(raw)
        if round_breaks:
            bounds, rounding_step = round_jenks_breaks(raw)
            scale["rounding_step"] = rounding_step
        else:
            bounds = raw
        scale["boundaries"] = bounds
        scale["n_classes"] = max(len(bounds) - 1, 1)
    elif selected_method == "log":
        pos = [v for v in vals if v > 0]
        scale["vmin_log"] = min(pos) if pos else 1e-9
    elif selected_method == "manual":
        # Keep all user thresholds for stable project-wide classes, even when
        # a threshold falls outside the values visible in one section.
        scale["boundaries"] = [vmin] + clean_breaks + [vmax]

    # v2.9.395 — bornes compactées une bonne fois pour toutes : la coupe,
    # les légendes et le style QGIS partagent le MÊME jeu de classes
    # (plus de classes nulles ni de couleurs décalées).
    if selected_method in ("equal", "quantile", "jenks", "hybrid", "manual"):
        bounds = assay_class_boundaries(scale)
        if len(bounds) >= 2:
            scale["boundaries"] = bounds
            scale["n_classes"] = len(bounds) - 1
    return scale


def classify_assay(value, scale: dict) -> tuple[int, float]:
    """Return ``(class_index, colour_ratio)`` for an assay value.

    v2.9.396 — ``colour_ratio == LD_RATIO`` (-1) pour une valeur ≤ LD :
    ``assay_ramp_rgb`` la peint en gris.  Pivot / mode « par valeur »
    pris en compte.
    """
    if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        return 0, 0.0
    lod = scale.get("lod")
    if lod is not None and float(value) <= float(lod):
        return 0, LD_RATIO
    method = scale.get("method", "linear")
    vmin, vmax = scale.get("vmin", 0.0), scale.get("vmax", 1.0)
    n = max(2, scale.get("n_classes", 5))
    if float(vmax) <= float(vmin):
        # Données constantes : la légende n'a qu'une pastille (ratio 0.5),
        # la coupe doit peindre exactement la même couleur.
        return 0, 0.5

    if method in ("manual", "equal", "quantile", "jenks"):
        # v2.9.395 — mêmes bornes que la légende (source unique).
        bounds = assay_class_boundaries(scale)
        if len(bounds) < 2:
            # Données constantes : une seule classe → couleur médiane,
            # exactement comme la pastille unique de la légende.
            return 0, 0.5
        idx = 0
        for i in range(1, len(bounds)):
            if value >= bounds[i]:
                idx = i
        count = len(bounds) - 1
        idx = min(max(idx, 0), count - 1)
        return idx, _class_ratio(scale, idx, bounds)

    pivot = scale.get("pivot")
    if method == "log":
        lo = scale.get("vmin_log", 1e-9)
        hi = vmax if vmax > lo else lo * 10
        if value <= lo:
            return 0, 0.0
        r = _value_ratio(value, vmin, hi, pivot, log=True, vmin_log=lo)
        return min(max(int(r * n), 0), n - 1), r

    r = _value_ratio(value, vmin, vmax, pivot)
    return min(max(int(r * n), 0), n - 1), r


def assay_scale_classes(scale: dict) -> list[tuple[float, float, float]]:
    """Return ``(lower, upper, colour_ratio)`` classes for legends/QGIS.

    v2.9.395 — dérivé de :func:`assay_class_table` : une seule source
    pour la coupe, les légendes et le rendu QGIS.
    """
    return [
        (row["lower"], row["upper"], row["ratio"])
        for row in assay_class_table(scale)
    ]


def _interpolate_rgb(c1, c2, t):
    return tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))


def _hex_to_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def ramp_stops(palette: str) -> tuple:
    """Stops (hex) d'une palette — builtin, ``_r`` (inversée) ou perso."""
    key = str(palette or "grade")
    if key.startswith("custom:"):
        stops = get_scale_options()["custom_ramps"].get(key[7:])
        if stops:
            return tuple(stops)
        return _RAMP_STOPS["grade"]
    if key in _RAMP_STOPS:
        return _RAMP_STOPS[key]
    if key.endswith("_r") and key[:-2] in _RAMP_STOPS:
        return tuple(reversed(_RAMP_STOPS[key[:-2]]))
    return _RAMP_STOPS["grade"]


def assay_ramp_rgb(r: float, palette: str = "grade") -> str:
    """Return an unambiguous ``#RRGGBB`` colour for an assay ratio.

    v2.9.396 — ratio < 0 (``LD_RATIO``) → gris « ≤ LD » ; palettes
    multi-points, inversées (``_r``) et personnalisées (``custom:``).
    """
    r = float(r)
    if r < 0.0:
        return LD_COLOR
    r = min(max(r, 0.0), 1.0)
    stops = [_hex_to_rgb(h) for h in ramp_stops(palette)]
    n = len(stops) - 1
    x = r * n
    i = min(int(x), n - 1)
    c = _interpolate_rgb(stops[i], stops[i + 1], x - i)
    return f"#{c[0]:02X}{c[1]:02X}{c[2]:02X}"


def generated_litho_color(code: str) -> str:
    """Generate a stable, distinct fallback colour for an unknown code.

    Hash déterministe — dernier recours quand la bibliothèque ne
    reconnaît pas le code. Aucune table de codes projet.
    """
    digest = hashlib.sha1((code or "LITHO").encode("utf-8")).digest()
    # étaler les teintes (évite clusters voisins)
    hue = (int.from_bytes(digest[:2], "big") * 0.6180339887) % 1.0
    # v2.9.290 — aplats VIFS et distincts (retour écran « référentiel
    # pauvre en couleurs ») : saturation/valence relevées, litho ET
    # altérations (même générateur de repli).
    saturation = 0.75 + (digest[2] / 255.0) * 0.20  # 0.75–0.95
    value = 0.80 + (digest[3] / 255.0) * 0.18       # 0.80–0.98
    rgb = colorsys.hsv_to_rgb(hue, saturation, value)
    return "#{:02X}{:02X}{:02X}".format(*(round(v * 255) for v in rgb))


def suggested_litho_color(code: str) -> str:
    """Couleur d'aide pour un code litho — flux universel.

    1) famille bibliothèque si reconnue ;
    2) sinon hash stable (generated_litho_color).

    Le Référentiel projet reste toujours prioritaire côté appelant.
    Pas de table de codes spécifiques à un site.
    """
    try:
        from .lithology_taxonomy import suggest_lithology_family
        family = suggest_lithology_family(code)
    except ImportError:  # pragma: no cover
        family = None
    if family and family.get("color"):
        col = family["color"]
        # v2.9.304 — « couleurs vives, certaines manquent » : une couleur
        # de famille TERNE (peu saturée ou sombre) est remplacée par la
        # couleur générée vive ; les familles déjà vives restent telles
        # quelles (palettes verbatim préservées).
        try:
            import colorsys
            r = int(col[1:3], 16) / 255.0
            g = int(col[3:5], 16) / 255.0
            b = int(col[5:7], 16) / 255.0
            _h, sat, val = colorsys.rgb_to_hsv(r, g, b)
            if sat >= 0.45 and val >= 0.55:
                return col
        except (ValueError, IndexError):
            return col
        return generated_litho_color(code)
    return generated_litho_color(code)


def get_litho_style(code: str, custom_styles: dict = None) -> dict:
    # v2.9.79 — flux simple et universel (= altération) :
    #   1) Référentiel projet (custom_styles) — choix user, toujours roi ;
    #   2) bibliothèque famille (suggestion) ;
    #   3) hash stable.
    fallback = suggested_litho_color(code)
    style = custom_styles.get(code, {}) if custom_styles else {}
    if not isinstance(style, dict):
        style = {"color": style}
    # v2.9.320 — « visible » du Référentiel TRANSMIS : les légendes
    # filtrent avec .get("visible", True) ; sans cette clé, un code
    # désactivé au Référentiel restait listé en légende (retour écran :
    # « quand tu désactives dans référentiel il ne prend pas en compte
    # dans la légende »).
    return {
        "color": style.get("color") or fallback,
        "pattern": style.get("pattern", ""),
        "label": style.get("label") or code,
        "visible": style.get("visible", True),
    }


def get_litho_color(code: str, custom_styles: dict = None) -> str:
    return get_litho_style(code, custom_styles)["color"]


def get_all_litho_codes(drillholes: list[DrillHole]) -> list[str]:
    """Every drawable lithology code, including multi-code components.

    v2.7.3 : component raw codes count too — a vein appearing only inside
    composite intervals must still show up in legends and QGIS categories
    (the legend must decode everything the views can draw).
    """
    codes = set()
    for dh in drillholes:
        for iv in dh.litho:
            component_codes = [c.raw_code for c in (iv.components or [])
                               if c.raw_code]
            if component_codes:
                codes.update(component_codes)
                continue
            code = iv.attributes.get("lithology", "")
            if code:
                codes.add(code)
    return sorted(codes)
