"""Étapes de l'assistant, en rail vertical (libère la hauteur du panneau)."""
from qgis.PyQt.QtCore import QCoreApplication, pyqtSignal

from .rail import Rail


def _tr(text):
    return QCoreApplication.translate("StepperWidget", text)


class StepperWidget(Rail):
    def __init__(self, parent=None):
        super().__init__([
            ("section", _tr("Projet"), _tr("1 · Nom, dossier, SCR, unités")),
            ("data", _tr("Données"),
             _tr("2 · Données : import CSV, vérification & QC")),
            ("topo", _tr("Coupes"),
             _tr("3 · Tracer / générer coupes (les trajectoires 3D se "
                 "calculent seules)")),
        ], parent)
        self.clicked.connect(
            lambda index: self.stepRequested.emit(self.STEP_OF[index]))

    stepRequested = pyqtSignal(int)
    # Étapes internes 0..3 ; l'étape 2 (calcul 3D) est automatique.
    STEP_OF = (0, 1, 3)
    RAIL_OF = (0, 1, 1, 2)

    def set_step(self, step):
        rail = self.RAIL_OF[step]
        self.set_current(rail, done=rail)
