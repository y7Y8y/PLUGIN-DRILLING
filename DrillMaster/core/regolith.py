"""
DrillMaster — Profil d'altération (régolithe) automatique
=========================================================
Déduit, forage par forage, les limites du profil d'altération à partir des
intervalles de lithologie (ou d'altération) : toit/base de chaque zone
(cuirasse, saprolite, saprock, roche saine).

Pur Python, sans QGIS — testable seul.

Principes (simplicité) :
  * AUCUN code n'est écrit en dur pour un site : les zones, leur ordre et
    leurs mots-clés sont une configuration (`RegolithConfig`), avec des
    valeurs par défaut multilingues ; `overrides` corrige un code précis.
  * Un code sans mot-clé n'est jamais deviné au hasard : sous le dernier
    intervalle d'altération reconnu = roche saine ; au milieu du profil =
    hérite de la zone juste au-dessus. La source de chaque décision est
    conservée (`keyword` / `override` / `position`).
  * Le moteur ne propose que des faits observables dans les forages ;
    chaque anomalie devient une alerte, jamais une correction silencieuse.
"""
from __future__ import annotations

import re
import statistics
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable, Optional

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
# Mot-clé = jeton exact ; avec « * » final = préfixe.  Comparaison sans
# accents, insensible à la casse, sur les jetons du code (séparés par tout
# caractère non alphanumérique).
DEFAULT_ZONES: list[dict] = [
    {"key": "cover", "label": "Cuirasse / couverture",
     "keywords": ["lat*", "ferricret*", "duricrust*", "cuirass*", "mtz",
                  "mottled*", "lpis", "pisol*", "ldc", "regol*", "soil",
                  "sol", "colluv*", "alluv*", "eluv*", "overburden",
                  "cover", "mort"]},
    {"key": "saprolite", "label": "Saprolite",
     "keywords": ["sap", "saprolit*", "saprolith*", "sapl", "spl"]},
    {"key": "saprock", "label": "Saprock",
     "keywords": ["saprock*", "sprk", "spk", "sapk", "transition*"]},
    {"key": "fresh", "label": "Roche saine",
     "keywords": ["fresh*", "frais", "fraiche", "fr", "bedrock",
                  "unweathered", "sain*", "saine", "sound"]},
]


@dataclass
class RegolithConfig:
    zones: list[dict] = field(
        default_factory=lambda: [dict(z) for z in DEFAULT_ZONES])
    overrides: dict = field(default_factory=dict)   # {code: zone_key}
    source: str = "litho"           # "litho" | "alteration"
    min_thickness: float = 2.0      # m — ignore les intervalles « frais » parasites
    inherit_max: float = 10.0       # m — tronçon sans mot-clé hérité s'il est plus mince
    outlier_min_m: float = 5.0      # m — seuil minimal d'écart atypique

    def to_dict(self) -> dict:
        return {"zones": self.zones, "overrides": self.overrides,
                "source": self.source, "min_thickness": self.min_thickness,
                "inherit_max": self.inherit_max,
                "outlier_min_m": self.outlier_min_m}

    @classmethod
    def from_dict(cls, d: Optional[dict]) -> "RegolithConfig":
        d = d or {}
        cfg = cls()
        if d.get("zones"):
            cfg.zones = [dict(z) for z in d["zones"]]
        cfg.overrides = dict(d.get("overrides") or {})
        cfg.source = d.get("source", cfg.source)
        cfg.min_thickness = float(d.get("min_thickness", cfg.min_thickness))
        cfg.inherit_max = float(d.get("inherit_max", cfg.inherit_max))
        cfg.outlier_min_m = float(d.get("outlier_min_m", cfg.outlier_min_m))
        return cfg

    @property
    def keys(self) -> list[str]:
        return [z["key"] for z in self.zones]

    @property
    def fresh_key(self) -> str:
        """La dernière zone du profil est la roche saine."""
        return self.zones[-1]["key"]

    def label(self, key: str) -> str:
        for z in self.zones:
            if z["key"] == key:
                return z.get("label", key)
        return key


# ---------------------------------------------------------------------------
# Résultats
# ---------------------------------------------------------------------------
@dataclass
class Span:
    zone: str
    top: float
    base: float

    @property
    def thickness(self) -> float:
        return self.base - self.top


@dataclass
class Alert:
    level: str            # "info" | "warning"
    hole_id: str          # "" = global
    key: str
    message: str


@dataclass
class HoleProfile:
    hole_id: str
    spans: list[Span]
    surfaces: dict        # {"top_saprolite": 12.0, "base_saprolite": 31.0, ...}
    total_depth: float
    fresh_reached: bool


@dataclass
class RegolithResult:
    config: RegolithConfig
    profiles: dict                       # {hole_id: HoleProfile}
    code_map: dict                       # {code: {"zone","source","length"}}
    alerts: list

    def surface_depths(self, key: str) -> dict:
        """{hole_id: profondeur le long du forage} pour une surface."""
        return {h: p.surfaces[key] for h, p in self.profiles.items()
                if key in p.surfaces}


# ---------------------------------------------------------------------------
# Classement des codes
# ---------------------------------------------------------------------------
def _tokens(code) -> list[str]:
    s = unicodedata.normalize("NFKD", str(code or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return [t for t in re.split(r"[^a-z0-9]+", s) if t]


def _norm(code) -> str:
    return "_".join(_tokens(code))


def keyword_zone(code, cfg: RegolithConfig) -> Optional[str]:
    """Zone reconnue par mot-clé, ou None."""
    toks = _tokens(code)
    if not toks:
        return None
    keys = cfg.keys
    # « sap rock » / « sap_rock » = saprock (pas saprolite)
    if "saprock" in keys and "rock" in toks and any(
            t.startswith("sap") for t in toks):
        return "saprock"
    for zone in cfg.zones:
        for kw in zone.get("keywords", []):
            kw = kw.lower()
            for t in toks:
                if (kw.endswith("*") and t.startswith(kw[:-1])) or t == kw:
                    return zone["key"]
    return None


def _interval_code(iv, source: str) -> str:
    attrs = getattr(iv, "attributes", {}) or {}
    key = "alteration" if source == "alteration" else "lithology"
    code = attrs.get(key)
    if not code and source != "alteration":
        comps = getattr(iv, "components", None) or []
        if comps:
            code = getattr(comps[0], "raw_code", "")
    return str(code or "").strip()


def _intervals(hole, source: str) -> list:
    ivs = (hole.alterations if source == "alteration" else hole.litho) or []
    return sorted(ivs, key=lambda i: (float(i.from_depth), float(i.to_depth)))


def _classify_hole(ivs: list, cfg: RegolithConfig):
    """Zone de chaque intervalle → liste de (iv, code, zone, source)."""
    fresh = cfg.fresh_key
    over = {_norm(k): v for k, v in cfg.overrides.items()}
    rows = []
    for iv in ivs:
        code = _interval_code(iv, cfg.source)
        n = _norm(code)
        if n in over:
            rows.append([iv, code, over[n], "override"])
        else:
            z = keyword_zone(code, cfg)
            rows.append([iv, code, z, "keyword" if z else None])
    # Codes sans mot-clé : un tronçon MINCE coincé entre deux intervalles
    # d'altération reconnus (ex. dyke de PEG dans la saprolite) hérite de la
    # zone au-dessus ; tout le reste est de la roche saine (position).
    i = 0
    while i < len(rows):
        if rows[i][2]:
            i += 1
            continue
        j = i
        while j < len(rows) and not rows[j][2]:
            j += 1
        top = float(rows[i][0].from_depth)
        base = float(rows[j - 1][0].to_depth)
        above = next((r[2] for r in reversed(rows[:i]) if r[2]), None)
        below = rows[j][2] if j < len(rows) else None
        weathered_below = below is not None and below != fresh
        if weathered_below and (base - top) <= cfg.inherit_max:
            zone = above if (above and above != fresh) else below
        else:
            zone = fresh
        for k in range(i, j):
            rows[k][2], rows[k][3] = zone, "position"
        i = j
    return rows


def _spans(rows: list) -> list[Span]:
    spans: list[Span] = []
    for iv, _c, zone, _s in rows:
        a, b = float(iv.from_depth), float(iv.to_depth)
        if spans and spans[-1].zone == zone and a - spans[-1].base <= 0.5:
            spans[-1].base = max(spans[-1].base, b)
        else:
            spans.append(Span(zone, a, b))
    return spans


# ---------------------------------------------------------------------------
# Analyse
# ---------------------------------------------------------------------------
def analyze(holes: Iterable, config: Optional[RegolithConfig] = None
            ) -> RegolithResult:
    cfg = config or RegolithConfig()
    fresh = cfg.fresh_key
    profiles: dict = {}
    code_stats: dict = {}
    alerts: list[Alert] = []

    for hole in holes:
        hid = str(hole.hole_id)
        rows = _classify_hole(_intervals(hole, cfg.source), cfg)
        if not rows:
            continue
        for iv, code, zone, src in rows:
            st = code_stats.setdefault(code, {"len": {}, "src": set()})
            ln = max(float(iv.to_depth) - float(iv.from_depth), 0.0)
            st["len"][zone] = st["len"].get(zone, 0.0) + ln
            st["src"].add(src)
        spans = _spans(rows)
        end = max(s.base for s in spans)
        total = float(getattr(hole, "total_depth", 0) or 0) or end

        surfaces: dict = {}
        fresh_top = None
        for s in spans:
            if s.zone == fresh and (s.thickness >= cfg.min_thickness
                                    or s.base >= end - 1e-6):
                fresh_top = s.top
                break
        for key in cfg.keys:
            first = next((s for s in spans if s.zone == key
                          and (key != fresh or s.top == fresh_top)), None)
            if first is None:
                continue
            surfaces[f"top_{key}"] = first.top
            if key != fresh:
                surfaces[f"base_{key}"] = first.base

        # alertes de forage
        if fresh_top is None:
            alerts.append(Alert(
                "warning", hid, "fresh_not_reached",
                f"{hid} : roche saine non atteinte (fin à {end:g} m) — "
                f"le toit de la roche saine est plus profond."))
        else:
            for s in spans:
                if (s.zone != fresh and s.top > fresh_top
                        and s.thickness >= cfg.min_thickness):
                    alerts.append(Alert(
                        "warning", hid, "weathering_reappears",
                        f"{hid} : {cfg.label(s.zone)} réapparaît sous la "
                        f"roche saine ({s.top:g}–{s.base:g} m) — faille ou "
                        f"dyke altéré ? Non lissé."))
                    break
        profiles[hid] = HoleProfile(hid, spans, surfaces, total,
                                    fresh_top is not None)

    # alertes globales : zones jamais codées
    present = {s.zone for p in profiles.values() for s in p.spans}
    for key in cfg.keys:
        if key not in present:
            alerts.append(Alert(
                "info", "", f"zone_missing:{key}",
                f"Aucun intervalle « {cfg.label(key)} » dans les données : "
                f"ses limites ne peuvent pas être calculées."))

    # épaisseurs atypiques (toit de la roche saine), robuste (MAD)
    tops = {h: p.surfaces["top_" + fresh] for h, p in profiles.items()
            if "top_" + fresh in p.surfaces}
    if len(tops) >= 4:
        vals = list(tops.values())
        med = statistics.median(vals)
        mad = statistics.median(abs(v - med) for v in vals) * 1.4826
        lim = max(3 * mad, cfg.outlier_min_m)
        for h, v in tops.items():
            if abs(v - med) > lim:
                alerts.append(Alert(
                    "warning", h, "thickness_outlier",
                    f"{h} : toit de la roche saine à {v:g} m, très "
                    f"différent de la médiane ({med:g} m)."))

    code_map = {}
    for code, st in code_stats.items():
        zone = max(st["len"], key=st["len"].get)
        src = ("keyword" if "keyword" in st["src"] else
               "override" if "override" in st["src"] else "position")
        code_map[code] = {"zone": zone, "source": src,
                          "length": round(sum(st["len"].values()), 2)}
    return RegolithResult(cfg, profiles, code_map, alerts)


# ---------------------------------------------------------------------------
# Position 3D d'une profondeur le long du forage
# ---------------------------------------------------------------------------
def point_at_depth(hole, depth: float) -> tuple[float, float, float]:
    """(x, y, z) à une profondeur mesurée, par interpolation de la trajectoire."""
    traj = sorted(getattr(hole, "trajectory", None) or [],
                  key=lambda p: p.depth)
    if not traj:
        c = hole.collar
        return (c.x, c.y, c.z - depth)
    if depth <= traj[0].depth:
        p = traj[0]
        return (p.x, p.y, p.z)
    for a, b in zip(traj, traj[1:]):
        if a.depth <= depth <= b.depth:
            t = (depth - a.depth) / max(b.depth - a.depth, 1e-9)
            return (a.x + t * (b.x - a.x), a.y + t * (b.y - a.y),
                    a.z + t * (b.z - a.z))
    p = traj[-1]
    return (p.x, p.y, p.z)


def surface_points(result: RegolithResult, holes: Iterable, key: str
                   ) -> dict:
    """{hole_id: (x, y, z)} d'une surface (« top_fresh », « base_saprolite »…)."""
    out = {}
    for hole in holes:
        p = result.profiles.get(str(hole.hole_id))
        if p and key in p.surfaces:
            out[str(hole.hole_id)] = point_at_depth(hole, p.surfaces[key])
    return out
