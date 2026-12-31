#!/usr/bin/env python
"""Démo : carte de l'Afrique rendue hors-ligne (équivalent rendu QGIS).

Produit outputs/demo_africa.png — l'agent peut ensuite lire ce PNG pour
se "voir" et itérer sur le rendu, comme il le ferait dans QGIS Desktop.
"""
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from pyproj import Transformer

ROOT = Path(__file__).resolve().parent.parent
NE = ROOT / "data" / "naturalearth"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

# Projection centrée sur l'Afrique (Lambert azimuthal equal-area)
CRS_MAP = "+proj=laea +lat_0=7 +lon_0=18 +datum=WGS84 +units=m"
TRANS = Transformer.from_crs("EPSG:4326", CRS_MAP, always_xy=True)

countries = gpd.read_file(NE / "ne_50m_admin_0_countries.geojson").to_crs(CRS_MAP)
lakes = gpd.read_file(NE / "ne_50m_lakes.geojson").to_crs(CRS_MAP)
rivers = gpd.read_file(NE / "ne_50m_rivers_lake_centerlines.geojson").to_crs(CRS_MAP)
places = gpd.read_file(NE / "ne_50m_populated_places.geojson").to_crs(CRS_MAP)

# Emprise Afrique (lon/lat -> projeté)
lon0, lat0, lon1, lat1 = -20, -36, 55, 40
xs, ys = TRANS.transform([lon0, lon1, lon0, lon1], [lat0, lat0, lat1, lat1])

fig, ax = plt.subplots(figsize=(9, 11), dpi=150)
ax.set_facecolor("#cfe8f5")

# Graticule (méridiens / parallèles tous les 10°)
for lon in range(-20, 56, 10):
    lats = [v / 2 for v in range(-72, 81)]
    gx, gy = TRANS.transform([lon] * len(lats), lats)
    ax.plot(gx, gy, color="white", lw=0.5, alpha=0.6, zorder=1)
for lat in range(-30, 41, 10):
    lons = [v / 2 for v in range(-40, 111)]
    gx, gy = TRANS.transform(lons, [lat] * len(lons))
    ax.plot(gx, gy, color="white", lw=0.5, alpha=0.6, zorder=1)

# Couches
rivers.plot(ax=ax, color="#4a90c4", lw=0.5, zorder=2)
lakes.plot(ax=ax, color="#4a90c4", edgecolor="#3a7ca5", lw=0.3, zorder=2)
countries.plot(ax=ax, color="#e8e0d0", edgecolor="#8a7f6a", lw=0.4, zorder=3)

# Mise en avant : Côte d'Ivoire (ADMIN est en anglais dans Natural Earth)
ci = countries[countries["ISO_A3"] == "CIV"]
ci.plot(ax=ax, color="#f2b8a2", edgecolor="#b5543a", lw=1.0, zorder=4)

# Villes > 1M hab.
big = places[places["POP_MAX"].fillna(0) > 1_000_000]
big.plot(ax=ax, color="#333333", markersize=8, zorder=5)
for _, r in big.iterrows():
    ax.annotate(
        r["NAME"], (r.geometry.x, r.geometry.y),
        xytext=(4, 3), textcoords="offset points", fontsize=6, color="#222222",
        path_effects=[pe.withStroke(linewidth=2, foreground="white")], zorder=6,
    )

# Abidjan (point focal du projet)
ax_x, ay_ = TRANS.transform(-4.0083, 5.3599)
ax.plot(ax_x, ay_, marker="*", markersize=18, color="#d62728", zorder=7)
ax.annotate(
    "Abidjan", (ax_x, ay_), xytext=(8, -10), textcoords="offset points",
    fontsize=11, fontweight="bold", color="#d62728",
    path_effects=[pe.withStroke(linewidth=2.5, foreground="white")], zorder=7,
)

# Barre d'échelle : longueur projetée -> distance géodésique réelle
from pyproj import Geod

sb_len = 2_000_000
x0, y0 = min(xs) + 0.08 * (max(xs) - min(xs)), min(ys) + 0.06 * (max(ys) - min(ys))
lon_a, lat_a = TRANS.transform(x0, y0, direction="INVERSE")
lon_b, lat_b = TRANS.transform(x0 + sb_len, y0, direction="INVERSE")
_, _, dist_m = Geod(ellps="WGS84").inv(lon_a, lat_a, lon_b, lat_b)
ax.plot([x0, x0 + sb_len], [y0, y0], color="black", lw=3, solid_capstyle="butt", zorder=8)
ax.text(x0 + sb_len / 2, y0 + 0.015 * (max(ys) - min(ys)), f"{dist_m / 1000:.0f} km",
        ha="center", fontsize=8, zorder=8)

ax.set_xlim(min(xs), max(xs))
ax.set_ylim(min(ys), max(ys))
ax.set_aspect("equal")
ax.set_xticks([])
ax.set_yticks([])
for s in ax.spines.values():
    s.set_visible(False)
ax.set_title("Afrique — démo de rendu headless\n"
             "Natural Earth 1:50m · projection LAEA centrée Afrique",
             fontsize=13, pad=12)

fig.tight_layout()
png = OUT / "demo_africa.png"
fig.savefig(png, bbox_inches="tight")
print("Carte écrite :", png)
