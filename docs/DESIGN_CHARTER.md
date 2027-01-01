# Charte de design — DrillMaster

**Fondée sur des lois de conception reconnues, appliquées à l'objectif du produit :
un logiciel de travail géologique professionnel — simple, puissant, cohérent,
fiable, intelligent — sans la complexité inutile d'un Leapfrog/Micromine.**

Sources : Laws of UX (Jon Yablonski) [1][2][3] · Dieter Rams, *10 principes* [4][5]
· Calm Technology (Mark Weiser / Amber Case) [6][7] · 10 heuristiques de Nielsen [8][9].

## 1. Le problème de fond, nommé par les lois

Un outil d'expert a une densité d'information élevée (Tesler : la complexité
est *conservée*, la seule question est qui l'absorbe — le concepteur ou
l'utilisateur) [1]. Pour un géologue, la densité est légitime : une coupe, une
colonne litho, un assay se lisent *en un coup d'œil* par un initié. Le piège
n'est pas la densité, c'est le **bruit** : les options jamais utilisées, les
répétitions, les écrans qui réapprennent les mêmes données. Nielsen le formule
directement : *« chaque élément supplémentaire entre en compétition avec les
éléments pertinents »* (heuristique 8, design esthétique et minimaliste) [8].

**Décision de principe :** on ne supprime pas la densité géologique, on
supprime le bruit autour. La complexité irréductible est absorbée par le
concepteur (Tesler), pas déplacée vers l'utilisateur.

## 2. Les lois qui gouvernent DrillMaster (et leur traduction concrète)

| Loi | Source | Traduction DrillMaster |
|---|---|---|
| **Loi de Tesler** (conservation de la complexité) | [1] | La complexité du forage (trajectoires, coupes, 3D) reste, mais le *logiciel* la porte : un seul modèle de données, des calculs automatiques, pas de re-saisie. |
| **Divulgation progressive** (calm UI : « une promesse, pas une astuce ») | [6][7] | La scène d'abord ; les réglages n'apparaissent qu'à la demande (feuille/inspecteur). La palette de commandes (⌘K) expose toute la puissance sans chrome permanent — le patron Raycast/Linear cité comme l'expression la plus pure [7]. |
| **Loi de Hick** | [1] | Moins de choix visibles simultanément = décision plus rapide. Un rail de 4 vues + palette, pas 15 boutons. |
| **Loi de Fitts** | [1] | Les actions d'un objet sélectionné apparaissent *près* de lui (contextuel), grosses et proches — pas dans un panneau distant. |
| **Effet Von Restorff** | [1] | **Un seul accent cyan par vue** : ce qui compte *maintenant* (la sélection, l'action principale, le plan de coupe). Le reste est neutre. |
| **Effet esthétique-utilisabilité** | [1] | Espacements sur échelle (4/8/12/16/24), palette restreinte, typo nette → le produit * inspire confiance* avant même d'être utilisé. |
| **Seuil de Doherty** (<400 ms) | [1] | Feedback immédiat : redessin instantané, pas de délai artificiel (le plugin l'a déjà écrit : « jamais de délai artificiel »). |
| **Reconnaissance plutôt que rappel** (Nielsen 6) | [8] | Glyphes toujours visibles (libellé au survol), unités et vocabulaire géologique explicites ; la palette est découverte (raccourci affiché), pas cachée. |
| **Prévention des erreurs** (Nielsen 5) | [8] | Inclusion des forages + points de validation *avant* l'export ; confirmation seulement pour l'irréversible. |
| **Correspondance au monde réel** (Nielsen 2) | [8] | Vocabulaire du métier : collet, survey, litho, assay, toit/mur, m NGF, A–A'. |
| **Liberté de contrôle** (Nielsen 3) | [8] | Undo/redo partout, annuler aussi facile qu'ouvrir, jamais de cul-de-sac. |
| **Rams — discret, neutre, outil** | [4][5] | Le chrome s'efface, le contenu mène. Pas de couleur décorative ; l'interface est un outil, pas une vitrine. |
| **Rams — compréhensible / « le produit parle »** | [4][5] | Un glyphe = une fonction, sans manuel ; l'état se lit par la position (Rams : l'interrupteur dit son état par sa position). |
| **Calm tech — périphérie & silence par défaut** | [6][7] | La barre de statut est une info *ambiante* (lisible d'un coup d'œil, ignorable le reste du temps) ; la validation est un point discret, pas une alerte. |

## 3. Système de design (tokens)

- **Couleur** : fond de marque `#171D22` (chrome/rail), signal `#00E5FF` (un usage par vue), encre `#2C3E50`, fonds `#F4F5F6`/`#FFFFFF`, filets `#E2E4E7`. **La couleur est réservée aux données et au signal** — jamais décorative (règle déjà écrite dans `ui/glyphs.py`).
- **Typo** : Inter. Échelle : 17/600 (titre), 15/600 (feuille), 13 (corps), 11.5 (micro), 10.5 capitales espacées (kickers). Interligne généreux.
- **Espace** : échelle 4/8/12/16/24 ; le blanc est le seul signal gratuit (calm UI) [7].
- **Glyphes** : monolinéaires 16×16, trait 1.3, couleur = texte (jeu existant `ui/glyphs.py` : section, holes, tracks, display, topo, geology, legend, data, exag, undo, redo).
- **Mouvement** : seulement s'il communique (d'où vient un panneau, qu'un calcul tourne) ; jamais décoratif [7].

## 4. Direction proposée pour la maquette v3 (à valider)

Par rapport à la v2 (déjà minimaliste), la v3 pousse trois choix issus des lois :

1. **Palette de commandes ⌘K** (divulgation progressive, Hick) : le rail se réduit
   aux 4 vues ; Données/Forages/Couches/TrackStyle/Légende/Exporter s'ouvrent
   depuis la palette ou le contexte — plus de 5 glyphes de feuilles permanents.
2. **Actions contextuelles** (Fitts) : cliquer un forage ou une piste fait
   apparaître ses actions *à côté* de lui, pas dans un panneau lointain.
3. **Discipline d'accent renforcée** (Von Restorff, Rams) : un seul cyan par vue ;
   le chrome est tonale­ment silencieux pour que le signal se remarque.

Deux arbitrages vous reviennent :
- **A.** fond de la scène : clair (lisibilité géologique, Rams neutre) **ou** sombre
  par défaut (fond de marque `#171D22`, ambiance « outil de travail ») ?
- **B.** navigation : **palette ⌘K** (calme, expert) **ou** rail de glyphes étendu
  (reconnaissance immédiate, plus visible pour le terrain) ?

## 5. Ce que la charte interdit

- Ajouter une fonctionnalité avant d'avoir réduit le bruit (Tesler/Nielsen 8).
- Une couleur qui n'est ni une donnée ni un signal (Rams honnête/discret).
- Un écran qui réapprend les données (déjà interdit par le plan de restructuration).
- Une animation qui ne dit rien (calm UI).
- Un délai artificiel (Doherty).
