"""
DrillMaster — Éditeur de palette personnalisée (teneurs)
=======================================================

v2.9.396.  Permet de :
  * éditer chaque couleur d'une palette (une pastille par stop) ;
  * choisir le nombre de stops (2–12).  Avec « Par rang de classe »,
    un nombre de stops = nombre de classes donne EXACTEMENT une couleur
    par classe (couleur de classe éditable) ;
  * exporter / importer une palette (JSON, ou liste de #RRGGBB en
    texte) pour la partager entre projets et collègues.
"""
from __future__ import annotations

import json
import os
import re

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QPixmap, QPainter, QLinearGradient
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QComboBox, QColorDialog, QFileDialog,
    QMessageBox, QDialogButtonBox, QWidget,
)

_HEX = re.compile(r"#?[0-9a-fA-F]{6}")


def _norm_hex(value) -> str:
    text = str(value or "").strip()
    if not text.startswith("#"):
        text = "#" + text
    return text.upper()


def _resample(stops: list[str], n: int) -> list[str]:
    """Rééchantillonne une liste de couleurs sur ``n`` stops."""
    if n <= 0 or not stops:
        return list(stops)
    if len(stops) == n:
        return list(stops)
    if n == 1:
        return [stops[len(stops) // 2]]
    rgb = [QColor(c) for c in stops]
    out = []
    for i in range(n):
        x = i * (len(rgb) - 1) / (n - 1)
        lo = int(x)
        hi = min(lo + 1, len(rgb) - 1)
        t = x - lo
        a, b = rgb[lo], rgb[hi]
        out.append(QColor(
            round(a.red() + (b.red() - a.red()) * t),
            round(a.green() + (b.green() - a.green()) * t),
            round(a.blue() + (b.blue() - a.blue()) * t)).name().upper())
    return out


def parse_ramp_file(path: str) -> tuple[str, list[str]]:
    """Lit un fichier palette → ``(nom, [#RRGGBB…])`` ou lève ValueError.

    Formats : JSON ``{"name": "...", "stops": ["#...", ...]}`` (ou liste
    JSON de couleurs) ; texte : couleurs #RRGGBB séparées par espaces,
    virgules ou retours à la ligne.
    """
    with open(path, "r", encoding="utf-8") as fh:
        raw = fh.read()
    name = os.path.splitext(os.path.basename(path))[0]
    stops: list[str] = []
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            name = str(data.get("name") or name)
            cand = (data.get("stops") or data.get("colors")
                    or data.get("colours") or [])
        else:
            cand = data
        stops = [_norm_hex(c) for c in cand if _HEX.fullmatch(
            str(c).strip())]
    except (ValueError, TypeError):
        stops = [_norm_hex(m) for m in _HEX.findall(raw)]
    if len(stops) < 2:
        raise ValueError("Au moins 2 couleurs #RRGGBB sont nécessaires.")
    return name, stops[:12]


class RampEditorDialog(QDialog):
    """Édition d'une palette personnalisée."""

    def __init__(self, parent, name: str, stops: list[str],
                 targets: list[str], target_index: int = 0):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Palette personnalisée"))
        self.setMinimumWidth(460)
        self._stops = [_norm_hex(c) for c in stops] or ["#00C800", "#FF0000"]
        self._buttons: list[QPushButton] = []

        outer = QVBoxLayout(self)
        form = QFormLayout()
        self.name_edit = QLineEdit(name)
        self.name_edit.setPlaceholderText(self.tr("ex. Cu_porphyre"))
        form.addRow(self.tr("Nom"), self.name_edit)

        self.target_combo = QComboBox()
        for i, label in enumerate(targets):
            self.target_combo.addItem(label, i)
        self.target_combo.setCurrentIndex(max(0, min(target_index,
                                                     len(targets) - 1)))
        form.addRow(self.tr("Appliquer à"), self.target_combo)

        self.count_spin = QSpinBox()
        self.count_spin.setRange(2, 12)
        self.count_spin.setValue(len(self._stops))
        self.count_spin.setToolTip(self.tr(
            "Nombre de couleurs. Égal au nombre de classes (mode « par "
            "rang ») = une couleur éditable par classe."))
        self.count_spin.valueChanged.connect(self._on_count)
        form.addRow(self.tr("Nombre de couleurs"), self.count_spin)
        outer.addLayout(form)

        self.swatch_row = QHBoxLayout()
        holder = QWidget()
        holder.setLayout(self.swatch_row)
        outer.addWidget(holder)

        self.preview = QLabel()
        self.preview.setMinimumHeight(18)
        outer.addWidget(self.preview)

        tools = QHBoxLayout()
        btn_imp = QPushButton(self.tr("Importer…"))
        btn_imp.clicked.connect(self._import)
        btn_exp = QPushButton(self.tr("Exporter…"))
        btn_exp.clicked.connect(self._export)
        btn_rev = QPushButton(self.tr("Inverser"))
        btn_rev.clicked.connect(self._reverse)
        for b in (btn_imp, btn_exp, btn_rev):
            tools.addWidget(b)
        tools.addStretch(1)
        outer.addLayout(tools)

        box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self._accept)
        box.rejected.connect(self.reject)
        outer.addWidget(box)
        self._rebuild()

    # -- état ---------------------------------------------------------
    def _rebuild(self):
        while self.swatch_row.count():
            item = self.swatch_row.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._buttons = []
        for i, col in enumerate(self._stops):
            b = QPushButton()
            b.setFixedSize(30, 26)
            b.setToolTip(f"{i + 1} · {col}")
            b.clicked.connect(lambda _c=False, k=i: self._pick(k))
            self.swatch_row.addWidget(b)
            self._buttons.append(b)
        self.swatch_row.addStretch(1)
        self._refresh()

    def _refresh(self):
        for b, col in zip(self._buttons, self._stops):
            b.setStyleSheet(
                f"background:{col}; border:1px solid #555;")
        pm = QPixmap(420, 18)
        painter = QPainter(pm)
        grad = QLinearGradient(0, 0, 420, 0)
        n = len(self._stops)
        for i, col in enumerate(self._stops):
            grad.setColorAt(i / max(n - 1, 1), QColor(col))
        painter.fillRect(0, 0, 420, 18, grad)
        painter.end()
        self.preview.setPixmap(pm)

    def _pick(self, k: int):
        col = QColorDialog.getColor(QColor(self._stops[k]), self,
                                    self.tr("Couleur"))
        if col.isValid():
            self._stops[k] = col.name().upper()
            self._refresh()

    def _on_count(self, n: int):
        self._stops = _resample(self._stops, int(n))
        self._rebuild()

    def _reverse(self):
        self._stops.reverse()
        self._refresh()

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(
            self, self.tr("Importer une palette"), "",
            self.tr("Palettes (*.json *.txt *.csv);;Tous (*)"))
        if not path:
            return
        try:
            name, stops = parse_ramp_file(path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, self.tr("Import impossible"), str(exc))
            return
        self._stops = stops
        if not self.name_edit.text().strip():
            self.name_edit.setText(name)
        else:
            self.name_edit.setText(name)
        self.count_spin.blockSignals(True)
        self.count_spin.setValue(len(stops))
        self.count_spin.blockSignals(False)
        self._rebuild()

    def _export(self):
        name = self.name_edit.text().strip() or "palette"
        path, _ = QFileDialog.getSaveFileName(
            self, self.tr("Exporter la palette"), f"{name}.json",
            self.tr("Palette JSON (*.json)"))
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"type": "drillmaster-ramp", "name": name,
                           "stops": self._stops}, fh, indent=2,
                          ensure_ascii=False)
        except OSError as exc:
            QMessageBox.warning(self, self.tr("Export impossible"), str(exc))

    def _accept(self):
        if not self.name_edit.text().strip():
            QMessageBox.information(
                self, self.tr("Palette"), self.tr("Donnez un nom à la palette."))
            return
        self.accept()

    # -- résultat -------------------------------------------------------
    def result_ramp(self) -> tuple[str, list[str], int]:
        name = re.sub(r"[:\s]+", "_", self.name_edit.text().strip())
        return name, list(self._stops), int(self.target_combo.currentData() or 0)
