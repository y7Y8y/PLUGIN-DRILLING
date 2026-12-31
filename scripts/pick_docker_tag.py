#!/usr/bin/env python
"""Choisit un tag d'image qgis/qgis depuis la réponse JSON de Docker Hub.

Usage : python3 scripts/pick_docker_tag.py tags.json
Préférence : 'release'/'latest', sinon le premier tag 'final-*', sinon le premier.
"""
import json
import sys

tags = [t["name"] for t in json.load(open(sys.argv[1]))["results"]]
pref = [t for t in tags if t in ("release", "latest")] or [
    t for t in tags if t.startswith("final-")
]
print(pref[0] if pref else (tags[0] if tags else ""))
