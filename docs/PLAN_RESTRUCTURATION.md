# Plan de restructuration — DrillMaster

**Rôle :** orchestrateur technique. **Méthode :** preuves d'abord, puis
refonte progressive (« strangler fig ») sous filet de QA automatisé
(QGIS réel sur GitHub Actions, cf. `docs/QGIS_QA_AUDIT.md`).

## 1. Diagnostic (mesuré, `scripts/audit_architecture.py`)

| Constat | Preuve |
|---|---|
| 112 fichiers, **60 057 lignes** | inventaire AST |
| **Dieux-objets** : `SectionWidget` 6 063 L, `SectionCanvas` 5 136 L (dans un seul fichier de 12 487 L), `View3DCanvas` 1 448 L, `MainDock` 1 410 L, `ImportTab`/`Step2Import` ~1 100 L | top classes AST |
| **Cimetière 3D** : 11 modules `view_3d*` (7 619 L) dont `view_3d.py` **jamais importé** (mort) et `view_3d_v2` encore vivant via `visualization_dock` | graphe d'imports |
| **Aucune colonne vertébrale** : `set_drillholes()` réimplémentée **4 fois** (`spatial_model`, `main_dock`, `section_dock`, `view_3d_canvas`) — chaque vue ingère les données à sa manière | duplication de fonctions |
| **Sérialisation éparpillée** : `to_dict()` ×6, `from_dict()` ×5 (`data_model`, `data_registry`, `reference`, `regolith`, `selection_model`, `validation`) | duplication |
| **Helpers copiés** : `_tr()` ×15 modules ; événements souris ×5 ; `resizeEvent` ×4 | duplication |
| **État dispersé** : `QSettings` lu/écrit dans 8 fichiers (dont 5 dans l'UI) | comptage |
| **Cartouche exportée en 3 endroits** : `section_export`, `section_export_scaled`, `section_dock` | grep |
| Familles parallèles : `section_*` ×9, `step*` ×5, `view_3d*` ×11 | inventaire |
| Point positif : **0 cycle d'import** ; `core/` contient déjà les graines (`data_model`, `project`, `spatial_model`, `selection_model`, `layers`, `data_registry`) | graphe |

**Lecture géologue / datamanager :** le logiciel ne manque pas de fonctionnalités,
il manque d'**un seul endroit où vivent les données et la scène**. Chaque écran
réapprend à connaître les forages ; chaque export réinvente sa mise en page ;
chaque itération 3D a laissé son squelette. D'où la dérive ressentie.

## 2. Cible : la colonne vertébrale (4 modèles + 1 système de design)

```
                ┌─────────────────────────────────────────────┐
                │  DMProject  (le DOCUMENT : une étude)        │
                │  collar · survey · litho · assay · altér.   │
                │  régolithe · images · référentiels          │
                │  + état de validation + workspace           │
                │  UNE sérialisation versionnée               │
                └──────────────┬──────────────────────────────┘
                               │ signaux (données changées)
                ┌──────────────▼──────────────────────────────┐
                │  DMScene  (la SCÈNE : ce qu'on voit)         │
                │  couches ordonnées : pistes · surfaces ·     │
                │  MNT/raster · points · forages · structures  │
                │  + inclusion globale des forages             │
                │  + plan de coupe / caméra 3D                 │
                │  chaque couche = donnée + Style partagé      │
                └───────┬───────────────────┬─────────────────┘
                        │                   │
              ┌─────────▼───────┐   ┌───────▼──────────────────┐
              │ Vues 2D/3D      │   │ Services (pur, testable) │
              │ (consomment la  │   │ trajectoires · coupes ·  │
              │ scène, aucun    │   │ interpolation · exports  │
              │ état propre)    │   │ (cartouche UNIQUE)       │
              └─────────────────┘   └──────────────────────────┘

  DMStyle / design system : tokens (couleurs, typo, espacements — ceux du
  démarreur à trois barres), composants partagés (TrackStyle côté/largeur/
  opacité, LayerRow, Cartouche, dialogues). Une seule source visuelle.
```

**Contrat d'architecture (règles non négociables) :**
1. L'UI ne détient **aucun état métier** — tout passe par `DMProject`/`DMScene`.
2. Aucun appel widget→widget : communication par signaux du modèle.
3. `core/` et `services/` **sans Qt** (testables headless, comme aujourd'hui).
4. Un module = une capacité ; un doublon est supprimé, pas commenté.
5. `QSettings` uniquement via un service `WorkspaceState` (chemins, layout,
   préférences) — plus de clés éparpillées dans l'UI.
6. Toute phase = PR + filet QA vert (93 imports, 15/15 GUI ×3 résolutions,
   E2E données, baselines pixel) avant merge ; drapeau de fonctionnalité
   tant que l'ancien chemin existe.

## 3. Feuille de route (chaque phase est livrable et vérifiable)

| Phase | Contenu | Points utilisateur traités | Grille de sortie (QA) |
|---|---|---|---|
| **P0 — Filet** | E2E sur jeu de données synthétique (collar/survey/litho/assay), baselines visuelles, tests des services purs | — | pipeline CI existant + E2E vert |
| **P1 — Colonne vertébrale données** | compléter `data_model` (litho/assay/altération/régolithe), UNE sérialisation versionnée dans `DMProject`, migration du wizard `step1-4` dessus, suppression des `to_dict` doublons | cohérence données | imports + E2E + round-trip projet |
| **P2 — Modèle de scène** | `DMScene` : couches ordonnées (pistes, surfaces, **MNT/raster**, points, forages), **panneau Couches global**, **liste globale d'inclusion des forages** ; 2D et 3D consomment la même scène | MNT/couches globales (2), inclusion (4) | GUI + captures + tests scène |
| **P3 — Système de style** | `TrackStyle` commun (côté/largeur/opacité), tokens du démarreur repris dans l'UI, **cartouche unique** déplacée dans la fenêtre d'export | pistes (3), signature démarreur (5), cartouche (6) | baselines pixel exports |
| **P4 — Consolidation 3D** | fusion des 11 `view_3d*` en un module (renderer/camera/interaction/overlays en sous-parties), suppression de `view_3d.py` mort ; extension : **rasters/points QGIS en 3D, plan de coupe libre** | 3D rasters/points/plan (1) | GUI 3D + captures |
| **P5 — Exports unifiés** | famille `section_export*` → un service d'export + gabarits ; qualité professionnelle (échelles, cartouche, légendes) | exports pro | baselines + E2E export |
| **P6 — Découpage des dieux-objets** | `SectionWidget`/`SectionCanvas` → composition (panneaux, outils, rendu) ; dialogues homogènes ; docs d'architecture | maintenabilité | filet complet vert |

**Ordre justifié :** on ne consolide pas la 3D (P4) avant d'avoir une scène
commune (P2), sinon on fusionne des doublons qui redeviendront des doublons.
On ne touche pas aux exports (P5) avant le système de style (P3), sinon la
cartouche resterait dupliquée.

## 4. Ce que je ne ferais pas

- **Pas de big-bang** : le plugin reste chargeable et vendable à chaque fin de
  phase (le filet QA le prouve à chaque push).
- **Pas de nouvelles fonctionnalités avant P2** : la puissance viendra de
  l'intégration, pas de l'ajout.
- **Pas de suppression sans remplacement testé** : chaque module mort est
  supprimé *après* que sa capacité est portée par la cible et couverte par QA.
- **Pas de copie Leapfrog/Micromine** : le parcours géologue (importer →
  valider → explorer → couper → interpréter → visualiser → produire) reste
  le seul critère de priorisation.

## 5. Prochaine action immédiate

P0 : synthétiser un jeu de forages réaliste (plusieurs trous, surveys
dévités, colonnes litho/assay cohérentes) et écrire l'E2E données qui
parcourt le wizard réel dans QGIS — cela donne le filet nécessaire avant
de toucher à `DMProject` (P1). En parallèle : correctif proposé pour la
géométrie de dock non bridée (`_restore_layout`, cf. rapport QA).
