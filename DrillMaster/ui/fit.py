"""Ajustement d'un panneau étroit : aucun contrôle ne doit imposer sa largeur.

Qt calcule la largeur minimale d'une liste, d'une case ou d'un bouton sur
son texte le plus long : le panneau débordait et le texte était coupé.
"""
import textwrap

from qgis.PyQt.QtWidgets import (
    QAbstractSpinBox, QCheckBox, QComboBox, QFormLayout, QLabel, QLineEdit,
    QPushButton, QToolButton)

_WRAP = 19  # caractères avant retour à la ligne (cases et boutons)


def _wrap(widget):
    text = widget.text()
    if len(text) > _WRAP and "\n" not in text:
        widget.setText(textwrap.fill(text, _WRAP))


def fit_panel(root):
    """Applique les règles à tous les enfants de ``root`` (répétable)."""
    for combo in root.findChildren(QComboBox):
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(6)
        combo.setMinimumWidth(60)
        # La liste ouverte reste lisible en entier.
        view = combo.view()
        view.setMinimumWidth(view.sizeHintForColumn(0) + 24)
    for field in root.findChildren(QLineEdit) + root.findChildren(QAbstractSpinBox):
        field.setMinimumWidth(40)
    for widget in root.findChildren(QCheckBox):
        _wrap(widget)
        widget.setMinimumWidth(1)  # texte modifié plus tard
    for widget in root.findChildren(QPushButton):
        widget.setMinimumWidth(1)  # le texte s'adapte, jamais le panneau
    for button in root.findChildren(QToolButton):
        if button.minimumSizeHint().width() > 130:
            button.setMinimumWidth(130)
    for label in root.findChildren(QLabel):
        label.setWordWrap(True)  # certains sont remplis plus tard
    for form in root.findChildren(QFormLayout):
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
