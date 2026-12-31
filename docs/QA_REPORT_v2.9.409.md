# Rapport de QA — DrillMaster v2.9.409

**Méthode :** QGIS réel 3.44.7-Solothurn (dépôt APT officiel qgis.org) sur
Ubuntu 24.04, plugin installé dans le profil utilisateur, parcours GUI sous
Xvfb + D-Bus. Preuves : branche `qa-artifacts`, dossier `qa/` (captures PNG,
rapports JSON, logs, ZIP). Runs : `53053673650`, `53054069528`, `53054608176`.

## 1. Résultats automatisés

| Contrôle | Résultat |
|---|---|
| Syntaxe (compileall, 128 fichiers) | 0 erreur |
| Import PyQGIS de tous les modules (93) | **93/93 OK**, 0 échec |
| Tests outils embarqués (6, dont `test_window_room` sous vrai PyQt5) | **6/6 OK** |
| Audit statique Qt (`core/ui_audit.py`) | 1 alerte → **faux positif vérifié** (`Rail.clicked = pyqtSignal(int)` dans `ui/rail.py`, pas un booléen) |
| Parcours GUI × 3 résolutions (1440×1000, 1024×768, 1920×1080) | **15/15 étapes OK × 3** |

Parcours GUI couvert : chargement du plugin (action + icône + menu « À propos »),
premier clic → création des docks (splash inclus), bascule masquer/rouvrir,
dialogue « À propos » (ouverture + fermeture), redimensionnement fenêtre à 80 %,
`unload()` propre, rechargement complet (nouvelle instance + docks), `unload()`
final. Vérifications pixel locales des captures (dock visible/absent, dialogue
présent, rechargement effectif).

## 2. Anomalies détectées

### Corrigées
1. **Chemins absolus codés en dur** `/home/claude/dm/...` dans 5 tests
   `tools/` (`test_common_scale`, `test_default_scale`, `test_elev_window`,
   `test_regolith`, `test_window_room`) : tests inutilisables hors de la
   machine de l'auteur. Corrigé : chemins calculés depuis `__file__`.
2. Bugs du pilote QA lui-même (import de `DrillMaster` hors portée ; captures
   limitées à une résolution) — corrigés, sans impact sur le plugin.

### Détectée, non corrigée (décision requise)
3. **Géométrie de dock restaurée sans bridage à l'écran** —
   `DrillMasterPlugin._restore_layout()` restaure la géométrie QSettings
   telle quelle. Preuve : dock sauvegardé à 1440×1000 en
   `[962, 98, 478, 873]`, restitué identique sur un écran 1024×768 →
   débordement horizontal (1440 > 1024) et vertical (971 > 768) : le dock
   est partiellement hors écran (capture `qa/res_1024x768/qa_02_dock_open.png`).
   Correctif proposé : clamper la géométrie restaurée au rectangle de la
   fenêtre principale (et/ou ignorer une géométrie invisible) avant
   `restoreGeometry`.

## 3. Livrables

- `qa/DrillMaster-2.9.409.zip` — ZIP construit depuis la source QA'ée.
- `qa/res_*/qa_0*.png` — captures réelles (dock ouvert/masqué/rouvert,
  À propos, redimensionnement, après unload, après reload) × 3 résolutions.
- `qa/res_*/qa_gui_report.json` — rapports d'étapes (géométries, durées).
- `qa/qa_headless.log` — imports, tests outils, audit statique.

## 4. Limites

- Parcours « données » non couverts : import de forages, génération de
  coupes, vue 3D exigent un jeu de données exemple (à fournir ou à
  synthétiser) — prochaine étape proposée.
- L'agent ne voit pas les images : contrôle par statistiques pixel +
  rapports géométriques ; validation esthétique finale par l'humain.
