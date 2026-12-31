# PLUGIN-DRILLING

Plugin QGIS + chaîne de QA autonome (environnement QGIS réel sur GitHub Actions,
piloté depuis un bac à sable headless).

## État actuel

- **Audit d'environnement :** `docs/QGIS_QA_AUDIT.md` — diagnostic, preuves, architecture, limites.
- **PoC QGIS réel validé :** QGIS 3.44.7 installé et exécuté sur runner Ubuntu,
  rendu carte + capture GUI 1440×1000 (preuves : branche `qa-artifacts`, dossier `poc/`).
- **Stack géospatiale locale :** `scripts/setup_env.sh` recrée le venv (geopandas,
  rasterio, pyogrio, GDAL bundlé) + fonds Natural Earth.
- Le code du plugin n'est pas encore dans ce dépôt.

## Reproduire

```bash
bash scripts/setup_env.sh          # venv + données Natural Earth
.venv/bin/python scripts/demo_map.py          # carte de démo -> outputs/
.venv/bin/python scripts/check_render.py outputs/demo_africa.png   # vérif pixel + ASCII
```

Preuves CI : `git fetch origin qa-artifacts && git checkout origin/qa-artifacts -- poc`.
