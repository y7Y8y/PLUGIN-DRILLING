"""Rail vertical graphite : un glyphe et un mot par destination."""
from qgis.PyQt.QtCore import QSize, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import QFrame, QToolButton, QVBoxLayout

from .glyphs import icon
from .styles_qt import COLORS, TOOLTIP_STYLE


class Rail(QFrame):
    clicked = pyqtSignal(int)

    def __init__(self, entries, parent=None):
        """``entries`` : liste de (glyphe, libellé, infobulle)."""
        super().__init__(parent)
        self.setObjectName("dm_rail")
        self.setFixedWidth(62)
        self.setStyleSheet(
            f"QFrame#dm_rail {{ background:{COLORS['rail']}; }}"
            f"QToolButton {{ background:transparent; border:none; "
            f"border-radius:6px; color:{COLORS['rail_text']}; "
            f"font-size:8.5pt; padding:6px 0; }}"
            f"QToolButton:hover {{ background:{COLORS['accent_hover']}; }}"
            f"QToolButton:checked {{ background:#FFFFFF; "
            f"color:{COLORS['text_dark']}; font-weight:600; }}"
            + TOOLTIP_STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 8, 4, 8)
        layout.setSpacing(4)
        self.buttons = []
        self._glyphs = []
        for index, (glyph, label, tip) in enumerate(entries):
            button = QToolButton(self)
            button.setText(label)
            button.setToolTip(tip)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.NoFocus)
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setIconSize(QSize(20, 20))
            button.setFixedSize(54, 50)
            button.clicked.connect(
                lambda _checked=False, i=index: self.clicked.emit(i))
            layout.addWidget(button)
            self.buttons.append(button)
            self._glyphs.append(glyph)
        layout.addStretch(1)
        self.set_current(0)

    def set_current(self, current, done=0):
        """``current`` actif (-1 : aucun) ; les ``done`` premiers cochés."""
        for i, button in enumerate(self.buttons):
            active = i == current
            name = "done" if i < done and not active else self._glyphs[i]
            button.setIcon(icon(
                name, COLORS['text_dark'] if active else COLORS['rail_text']))
            button.setChecked(active)
