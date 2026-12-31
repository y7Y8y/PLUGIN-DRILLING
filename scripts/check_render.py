#!/usr/bin/env python
"""Vérification "à l'aveugle" d'un rendu PNG.

L'agent ne peut pas voir les images directement : ce script
1) vérifie par assertions pixel que chaque couche attendue a bien été dessinée,
2) produit une prévisualisation ASCII (classes de couleurs) lisible en texte.

Usage : python scripts/check_render.py outputs/demo_africa.png
"""
import sys

import numpy as np
from PIL import Image

# Palette -> caractère ASCII (ordre : couleur exacte attendue dans le rendu)
PALETTE = [
    ((207, 232, 245), "~", "océan"),
    ((232, 224, 208), ".", "terre"),
    ((242, 184, 162), "C", "Côte d'Ivoire"),
    ((74, 144, 196), "w", "rivière/lac"),
    ((214, 39, 40), "*", "Abidjan"),
    ((51, 51, 51), "o", "ville"),
    ((138, 127, 106), ":", "lisière"),
    ((255, 255, 255), "#", "texte/fond"),
]
COLORS = np.array([p[0] for p in PALETTE])
CHARS = [p[1] for p in PALETTE]

# Couleurs dont on exige la présence (tolérance en distance euclidienne RGB)
REQUIRED = {
    "océan": (207, 232, 245),
    "terre": (232, 224, 208),
    "Côte d'Ivoire": (242, 184, 162),
    "Abidjan": (214, 39, 40),
}


def main(path: str) -> int:
    img = np.asarray(Image.open(path).convert("RGB")).astype(int)
    h, w, _ = img.shape
    print(f"Image : {path}  ({w}x{h})")

    # 1. Assertions de présence par couche
    ok = True
    for name, rgb in REQUIRED.items():
        dist = np.abs(img - np.array(rgb)).sum(axis=2)
        n = int((dist < 30).sum())
        status = "OK " if n > 50 else "ABSENT"
        if n <= 50:
            ok = False
        print(f"  [{status}] {name:<16} {n:>8} px")
    if not ok:
        print("ÉCHEC : au moins une couche attendue manque.")
        return 1

    # 2. Prévisualisation ASCII (blocs 12x12 px -> 1 caractère)
    bs = 12
    gh, gw = h // bs, w // bs
    small = img[: gh * bs, : gw * bs].reshape(gh, bs, gw, bs, 3)
    # réordonne en (bloc_y, bloc_x, pixels_du_bloc, canal)
    blocks = small.transpose(0, 2, 1, 3, 4).reshape(gh, gw, bs * bs, 3)
    # couleur dominante par bloc : médiane plutôt que moyenne, pour qu'une
    # ligne fine (côte, fleuve) reste visible dans la grille
    med = np.median(blocks, axis=2)  # (gh, gw, 3)
    d = np.linalg.norm(med[:, :, None, :] - COLORS[None, None], axis=3)
    idx = d.argmin(axis=2)
    grid = np.array(CHARS)[idx]

    print("\nPrévisualisation ASCII (~ = océan, . = terre, C = Côte d'Ivoire,")
    print("w = eau, * = Abidjan, o = ville, # = texte) :\n")
    for row in grid:
        print("".join(row))
    print("\nSUCCÈS : toutes les couches sont présentes.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "outputs/demo_africa.png"))
