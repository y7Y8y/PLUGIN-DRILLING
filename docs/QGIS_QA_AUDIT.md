# Audit technique — environnement de test QGIS autonome

**Date :** 2026-12-31 · **Branche :** `arena/c352d498-plugin-drilling` · **Statut :** PoC validé par exécution réelle

## 1. Diagnostic de l'environnement Linux (bac à sable)

| Constat | Preuve |
|---|---|
| Debian 12, Python 3.11, **2 CPU / 3,8 Go RAM / 18 Go disque** | `cat /etc/os-release`, `nproc`, `free -h` |
| **Aucun affichage** (headless) | `DISPLAY` vide ; Xvfb/Xorg absents |
| **Aucune librairie Qt/GDAL/PROJ/GEOS** sur le système | `ldconfig -p \| grep -ciE "libQt\|libgdal\|libproj\|libgeos"` → 0 |
| **APT impossible** : seuls 6 hôtes sont routables (pypi, github, api.github, codeload, npm, files.pythonhosted) | `apt-get update` → `Connection failed [IP: 151.101.2.132 80]` sur deb.debian.org ; qgis.org, download.osgeo.org, conda.anaconda.org, docker hub, ghcr.io tous injoignables |
| **QGIS n'existe pas sur PyPI** (aucun wheel, même non officiel) | `https://pypi.org/pypi/qgis/json` → 404 (idem pyqgis, qgis-python, qgis-core) |
| **Les releases GitHub de QGIS ne contiennent que des DMG macOS** | API GitHub : `QGIS-final-4_4_1-Installer.dmg`, `QGIS-final-4_4_1.dmg` — aucun binaire Linux |
| **Le CDN des binaires GitHub est bloqué** | téléchargement d'un asset de release → 302 vers `release-assets.githubusercontent.com` → connexion échouée (0 octet) |
| Compilation depuis les sources **irréaliste** | il faudrait Qt6/GDAL/PROJ/GEOS/SIP en headers (inaccessibles sans APT), ~1 Go de dépendances, plusieurs heures de build sur 2 CPU / 3,8 Go RAM |

**Conclusion : aucun canal ne livre un QGIS Linux dans ce bac à sable.** Toute affirmation
contraire serait fausse. En revanche, l'API GitHub et `gh` sont pleinement opérationnels,
et le dépôt est **public** (minutes GitHub Actions illimitées).

## 2. Solution retenue : QGIS réel sur GitHub Actions, piloté depuis le sas

Les runners `ubuntu-24.04` ont un réseau complet : ils installent un **vrai QGIS** depuis
le dépôt APT officiel `qgis.org/debian`, l'exécutent, et renvoient les preuves.

### Preuves d'exécution (run `53052112877`, branche `qa-artifacts`)

| Preuve | Résultat réel |
|---|---|
| Version QGIS | `QGIS 3.44.7-Solothurn 'Solothurn' (ea262bc5ed8)` |
| PyQGIS | `PyQGIS import OK: 3.44.7-Solothurn` |
| Rendu carte (moteur QGIS, offscreen) | `poc_render.png` 900×700 produit par `QgsMapRendererParallelJob` |
| **Capture de la vraie fenêtre GUI** | `poc_gui.png` **1440×1000**, `CAPTURE OK`, exit 0 — QGIS lancé sous Xvfb + session D-Bus, couche mémoire chargée, capture `grabWindow(0)` de l'écran X virtuel |
| Vérification pixel (agent sans vision) | GUI : 14 706 couleurs, 39 % canvas, 4 471 couleurs dans la zone menus → interface réelle, non blanche |

Les PNG sont visibles par l'humain ; l'agent les contrôle par statistiques pixel
(`scripts/check_render.py` + assertions), faute de capacité de vision dans cette session.

### Canal de remontée des preuves

Les logs et artefacts Actions standards passent par des CDN **bloqués** depuis le sas
(`results-receiver.actions.githubusercontent.com`, `productionresultssa…blob.core.windows.net`).
Le workflow pousse donc lui-même logs + PNG dans la branche **`qa-artifacts`**, récupérable
par `git fetch` (github.com est autorisé). C'est le canal principal, vérifié en conditions réelles.

## 3. Architecture cible pour la QA du plugin

```
┌─ Sas local (itération rapide) ────────────────┐   ┌─ GitHub Actions (QGIS RÉEL) ─────────────┐
│ • Stack géospatiale headless (geopandas,      │   │ • Matrice de versions QGIS (LTR + latest)│
│   rasterio, pyogrio, GDAL bundlé dans wheels) │   │ • Install du plugin dans un profil QGIS  │
│ • Lint + tests unitaires de la logique pure   │──▶│ • Chargement comme utilisateur normal    │
│ • Prototypage cartographique (matplotlib)     │   │ • Tests fonctionnels PyQGIS (pytest)     │
│ • Assertions pixel / préviews ASCII des PNG  │   │ • E2E GUI sous Xvfb : dialogues, boutons,│
│ • Pilotage via gh (runs, logs, artefacts)     │◀──│   champs, redimensionnement, captures    │
└───────────────────────────────────────────────┘   │ • Cycle install → reload → uninstall     │
        git fetch qa-artifacts (preuves)            │ • Captures multi-résolutions + rapports  │
                                                    └───────────────────────────────────────────┘
```

**Cycle de correction autonome :** détection → cause → correctif → push → run CI →
récupération des preuves → assertions → itération jusqu'au vert, puis livraison
(ZIP + captures réelles + rapport + anomalies corrigées).

## 4. Limites assumées

1. **L'agent ne voit pas les images** dans cette session : le jugement esthétique final
   (ergonomie fine) passe par l'humain ou par heuristiques pixel (chevauchements, zones
   vides, contrastes). Les captures sont réelles et fournies à l'humain.
2. **Version de QGIS** : la CI installe la version du dépôt qgis.org (ici 3.44.7).
   Une matrice épinglée (ex. LTR 3.40 + latest) couvrira la version de l'utilisateur.
3. **Automatisation GUI** : interactions scriptées via Qt (signaux, `QTest`, injection
   PyQGIS), pas de souris humaine simulée pixel par pixel — suffisant pour parcours,
   dialogues et captures, moins pour certains gestes métier très visuels.
4. **Réinitialisation du sas entre les tours** : `.venv/` et `data/` sont recréés par
   `scripts/setup_env.sh` (le dépôt Git, lui, persiste et fait foi).
5. Aucun résultat simulé n'est présenté comme réel : les tests « mock » éventuels
   (logique pure sans QGIS) sont étiquetés comme tels et ne comptent jamais comme
   validation QGIS.

## 5. Prochaines étapes

1. Déposer le code du plugin dans ce dépôt (il n'y est pas encore).
2. Transformer le PoC en workflow `qa-plugin.yml` : install/reload/uninstall du plugin,
   tests fonctionnels, E2E GUI, captures multi-résolutions, rapport.
3. Livrer : ZIP du plugin + captures réelles + rapport de tests + liste des anomalies.
