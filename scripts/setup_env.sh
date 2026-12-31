#!/usr/bin/env bash
# Reproduit l'environnement géospatial headless (équivalent QGIS Processing)
# dans un venv local + télécharge les fonds de carte Natural Earth.
#
# Usage : bash scripts/setup_env.sh
set -euo pipefail
cd "$(dirname "$0")/.."

# 1. Environnement Python
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -q -U pip
# Stack géospatiale (wheels bundlant GDAL/PROJ/GEOS — pas besoin d'apt)
.venv/bin/pip install -q \
  geopandas \
  pyogrio \
  rasterio \
  shapely \
  pyproj \
  matplotlib \
  mapclassify \
  rtree \
  contextily \
  Pillow

# 2. Données Natural Earth (fonds de carte hors-ligne)
NE_DIR=data/naturalearth
if [ ! -f "$NE_DIR/ne_50m_admin_0_countries.geojson" ]; then
  echo "Téléchargement Natural Earth (~1.5 Go, une seule fois)..."
  mkdir -p "$NE_DIR"
  curl -sL "https://codeload.github.com/nvkelso/natural-earth-vector/tar.gz/refs/heads/master" \
    -o /tmp/ne.tar.gz
  tar -xzf /tmp/ne.tar.gz -C "$NE_DIR" --wildcards '*/geojson/*.geojson'
  mv "$NE_DIR"/natural-earth-vector-master/geojson/* "$NE_DIR"/
  rm -rf "$NE_DIR/natural-earth-vector-master" /tmp/ne.tar.gz
fi

echo "Environnement prêt. Activer avec : source .venv/bin/activate"
.venv/bin/python -c "import geopandas, rasterio, matplotlib; print('OK : geopandas', geopandas.__version__, '| rasterio', rasterio.__version__)"
