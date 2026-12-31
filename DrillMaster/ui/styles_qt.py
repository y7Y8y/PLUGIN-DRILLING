"""
DrillMaster — Shared UI Styles
===============================
Centralised, sober, professional colour palette and stylesheet helpers.
Geological aesthetic: earth tones, muted greys, clean lines.
v2.9.100 — densite UI fine (assistant steps + boutons + titres).
v2.9.101 — plus de carre bleu de focus Qt au milieu des boutons.
"""

import os

# ---------------------------------------------------------------------------
# Colour palette — sober, geological
# ---------------------------------------------------------------------------
COLORS = {
    # DA « carothèque » : encre et papier ; la couleur reste aux données.
    "primary": "#1C2024", "primary_lt": "#626A73",
    "accent": "#202428", "accent_hover": "#3A4149",
    "rail": "#202428", "rail_text": "#A9B0B8",
    "success": "#196F3D", "warning": "#B9770E", "danger": "#922B21",
    "bg_main": "#F4F5F6", "bg_card": "#FFFFFF", "bg_header": "#202428",
    "bg_input": "#FFFFFF", "bg_soft": "#ECEEF0",
    "text_dark": "#1C2024", "text_medium": "#626A73",
    "text_light": "#969DA5", "text_white": "#FFFFFF",
    "border": "#E2E4E7", "border_dark": "#C4C8CE",
}

_HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
_ICONS = _HERE + "/icons"
_fonts_loaded = []


def load_fonts():
    """Charge Inter (embarquée) ; Segoe UI reste le repli."""
    if _fonts_loaded:
        return
    try:
        from qgis.PyQt.QtGui import QFontDatabase
        for name in ("Inter_400Regular", "Inter_600SemiBold"):
            QFontDatabase.addApplicationFont(f"{_HERE}/fonts/{name}.ttf")
        _fonts_loaded.append(True)
    except Exception as _exc:
        from ..core.diagnostics import log_swallowed
        log_swallowed("styles_qt : load_fonts", _exc)


FONT = "'Inter', 'Segoe UI', sans-serif"

CHECK_QSS = f"""
    QCheckBox::indicator, QGroupBox::indicator, QListView::indicator {{
        width: 13px; height: 13px; border-radius: 3px;
        border: 1px solid {COLORS['border_dark']}; background: #FFFFFF;
    }}
    QCheckBox::indicator:checked, QGroupBox::indicator:checked,
    QListView::indicator:checked {{
        background: {COLORS['accent']}; border-color: {COLORS['accent']};
        image: url("{_ICONS}/check.png");
    }}
    QCheckBox::indicator:disabled, QListView::indicator:disabled {{
        background: {COLORS['bg_soft']}; border-color: {COLORS['border']};
    }}
"""

FIELD_QSS = f"""
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background: #FFFFFF; color: {COLORS['text_dark']};
        border: 1px solid {COLORS['border_dark']}; border-radius: 5px;
        padding: 2px 7px; min-height: 22px;
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border: 1px solid {COLORS['accent']};
    }}
    QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled,
    QComboBox:disabled {{
        background: {COLORS['bg_soft']}; color: {COLORS['text_light']};
    }}
    QComboBox::drop-down {{ border: none; width: 20px; }}
    QComboBox::down-arrow {{ image: url("{_ICONS}/down.png"); width: 12px; height: 12px; }}
    QSpinBox::up-button, QDoubleSpinBox::up-button,
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        border: none; background: transparent; width: 18px;
    }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        image: url("{_ICONS}/up.png"); width: 10px; height: 10px;
    }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        image: url("{_ICONS}/down.png"); width: 10px; height: 10px;
    }}
    QComboBox QAbstractItemView {{
        background: #FFFFFF; color: {COLORS['text_dark']}; outline: 0;
        border: 1px solid {COLORS['border_dark']};
        selection-background-color: {COLORS['accent']};
        selection-color: #FFFFFF;
    }}
"""

SCROLL_QSS = f"""
    QScrollBar:vertical {{ background: transparent; width: 9px; margin: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 0; }}
    QScrollBar::handle {{
        background: {COLORS['border_dark']}; border-radius: 3px;
        min-height: 28px; min-width: 28px; margin: 1px;
    }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""

# v2.7.12.8 — REVUE ÉCRAN (« infobulle noir sur noir ») : sans règle
# explicite, l'infobulle hérite de la palette de QGIS — sous thème
# sombre, fond sombre et encre NOIRE (illisible). Le contexte de
# style d'une infobulle est le widget STYLÉ le PLUS PROCHE de l'élément
# survolé (lui-même ou un ancêtre) : chaque « contexte » du plugin
# porte donc cette règle — définie UNE SEULE FOIS ici et référencée :
#   • BASE_STYLE (racines des docks) ; les constantes de boutons,
#     champs et tables (widgets stylés en propre) ; les cadres de
#     scroll transparent (ancêtres stylés des groupes/lignes) ;
#   • TOOLTIP_STYLE à la racine de chaque dialogue ; les pastilles et
#     listes stylées en propre (step2, section dock).
TOOLTIP_STYLE = (
    "QToolTip { color: #FDFEFE; background-color: #1B2631;"
    " border: 1px solid #5D6D7E; padding: 3px;"" }")

BASE_STYLE = f"""
    QWidget {{
        background-color: {COLORS['bg_main']}; color: {COLORS['text_dark']};
        font-family: {FONT}; font-size: 9.5pt;
    }}
    QGroupBox {{
        background: #FFFFFF; border: 1px solid {COLORS['border']};
        border-radius: 8px; margin-top: 20px; padding-top: 6px;
        font-weight: 600;
    }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 2px; top: 1px; }}
    QGroupBox QWidget {{ background-color: #FFFFFF; }}
    QCheckBox, QLabel {{ background: transparent; }}
    QPushButton {{
        background: #FFFFFF; border: 1px solid {COLORS['border_dark']};
        border-radius: 5px; padding: 3px 10px; outline: none;
    }}
    QPushButton:hover {{ background: {COLORS['bg_soft']}; }}
    QPushButton:disabled {{ color: {COLORS['text_light']}; }}
    QToolButton {{ outline: none; }}
    QScrollArea {{ background: transparent; border: none; }}
    QLabel#label_hint {{ color: {COLORS['text_light']}; font-size: 8.5pt; }}
    QLabel#label_title {{ font-size: 11pt; font-weight: 600; }}
    QLabel#label_subtitle {{ color: {COLORS['text_medium']}; font-size: 8.5pt; }}
    QLabel#label_section {{ font-weight: 600; }}
""" + CHECK_QSS + FIELD_QSS + SCROLL_QSS + TOOLTIP_STYLE

BUTTON_PRIMARY = f"""
    QPushButton {{
        background-color: {COLORS['accent']}; color: white; border: 1px solid {COLORS['accent']};
        border-radius: 5px; padding: 4px 12px; min-height: 22px;
        outline: none;
        font-weight: 600;
    }}
    QPushButton:hover {{ background-color: {COLORS['accent_hover']}; }}
    QPushButton:disabled {{
        background-color: {COLORS['bg_soft']}; color: {COLORS['text_light']};
        border-color: {COLORS['bg_soft']};
    }}
""" + TOOLTIP_STYLE

BUTTON_SECONDARY = f"""
    QPushButton {{
        background-color: #FFFFFF; color: {COLORS['text_dark']}; border: 1px solid {COLORS['border_dark']};
        border-radius: 5px; padding: 4px 12px; min-height: 22px;
        outline: none;
    }}
    QPushButton:hover {{ background-color: {COLORS['bg_soft']}; }}
    QPushButton:disabled {{
        background-color: {COLORS['bg_soft']}; color: {COLORS['text_light']};
        border-color: {COLORS['bg_soft']};
    }}
""" + TOOLTIP_STYLE

BUTTON_COMPACT = f"""
    QPushButton {{
        background-color: #FFFFFF; color: {COLORS['text_dark']}; border: 1px solid {COLORS['border_dark']};
        border-radius: 5px; padding: 4px 12px; min-height: 22px;
        outline: none;
        padding: 1px 8px; min-height: 16px; font-size: 8.5pt;
    }}
    QPushButton:hover {{ background-color: {COLORS['bg_soft']}; }}
    QPushButton:disabled {{
        background-color: {COLORS['bg_soft']}; color: {COLORS['text_light']};
        border-color: {COLORS['bg_soft']};
    }}
""" + TOOLTIP_STYLE

BUTTON_SUCCESS = f"""
    QPushButton {{
        background-color: {COLORS['accent']}; color: white; border: 1px solid {COLORS['accent']};
        border-radius: 5px; padding: 4px 12px; min-height: 22px;
        outline: none;
        font-weight: 600;
    }}
    QPushButton:hover {{ background-color: {COLORS['accent_hover']}; }}
    QPushButton:disabled {{
        background-color: {COLORS['bg_soft']}; color: {COLORS['text_light']};
        border-color: {COLORS['bg_soft']};
    }}
""" + TOOLTIP_STYLE

INPUT_STYLE = FIELD_QSS + TOOLTIP_STYLE


def apply_combo_popup_style(combo):
    """Force readable combo colours independently of the QGIS/OS palette.

    Some Windows themes ignore inherited QSS selection colours for the private
    QComboBox list view. Applying both a direct view stylesheet and palette
    prevents a selected label from becoming white on white.
    """
    if combo is None:
        return
    from qgis.PyQt.QtGui import QColor, QPalette
    from qgis.PyQt.QtWidgets import (
        QStyle, QStyledItemDelegate, QStyleOptionViewItem)

    class _ReadableComboDelegate(QStyledItemDelegate):
        def paint(self, painter, option, index):
            styled = QStyleOptionViewItem(option)
            selected = bool(styled.state & QStyle.State_Selected)
            hovered = bool(styled.state & QStyle.State_MouseOver)
            painter.save()
            if selected:
                painter.fillRect(styled.rect, QColor(COLORS["accent"]))
                text_colour = QColor(COLORS["text_white"])
            elif hovered:
                painter.fillRect(styled.rect, QColor("#D6EAF8"))
                text_colour = QColor(COLORS["text_dark"])
            else:
                text_colour = QColor(COLORS["text_dark"])
            # Background is painted explicitly. Removing native state flags
            # prevents Windows/QGIS themes from repainting it white-on-white.
            styled.state &= ~QStyle.State_Selected
            styled.state &= ~QStyle.State_MouseOver
            styled.palette.setColor(QPalette.Text, text_colour)
            styled.palette.setColor(QPalette.WindowText, text_colour)
            super().paint(painter, styled, index)
            painter.restore()

    combo_palette = combo.palette()
    combo_palette.setColor(QPalette.Text, QColor(COLORS["text_dark"]))
    combo_palette.setColor(QPalette.ButtonText, QColor(COLORS["text_dark"]))
    combo_palette.setColor(QPalette.Highlight, QColor(COLORS["accent"]))
    combo_palette.setColor(
        QPalette.HighlightedText, QColor(COLORS["text_white"]))
    combo.setPalette(combo_palette)

    view = combo.view()
    view_palette = view.palette()
    view_palette.setColor(QPalette.Base, QColor(COLORS["bg_card"]))
    view_palette.setColor(QPalette.Window, QColor(COLORS["bg_card"]))
    view_palette.setColor(QPalette.Text, QColor(COLORS["text_dark"]))
    view_palette.setColor(QPalette.WindowText, QColor(COLORS["text_dark"]))
    view_palette.setColor(QPalette.Highlight, QColor(COLORS["accent"]))
    view_palette.setColor(
        QPalette.HighlightedText, QColor(COLORS["text_white"]))
    view.setPalette(view_palette)
    view.setStyleSheet(f"""
        QListView {{
            background: {COLORS['bg_card']};
            color: {COLORS['text_dark']};
            outline: 0;
            selection-background-color: {COLORS['accent']};
            selection-color: {COLORS['text_white']};
        }}
        QListView::item {{
            min-height: 20px;
            padding: 2px 6px;
            color: {COLORS['text_dark']};
        }}
        QListView::item:selected {{
            background: {COLORS['accent']};
            color: {COLORS['text_white']};
        }}
        QListView::item:hover:!selected {{
            background: #D6EAF8;
            color: {COLORS['text_dark']};
        }}
    """)
    delegate = _ReadableComboDelegate(combo)
    combo.setItemDelegate(delegate)
    # Keep a Python reference because Qt otherwise owns only the C++ wrapper.
    combo._drillmaster_combo_delegate = delegate

TABLE_STYLE = f"""
    QWidget {{ background-color: #FFFFFF; }}
    QTableWidget {{
        border: 1px solid {COLORS['border']}; border-radius: 5px;
        gridline-color: {COLORS['border']}; font-size: 8.5pt;
    }}
    QHeaderView, QHeaderView::section {{
        background-color: #FFFFFF; color: {COLORS['text_medium']};
    }}
    QHeaderView::section {{
        font-weight: 600; border: none; padding: 4px 6px;
        border-bottom: 1px solid {COLORS['border_dark']};
    }}
    QTableWidget::item:selected {{
        background: {COLORS['accent']}; color: #FFFFFF;
    }}
""" + FIELD_QSS + SCROLL_QSS + TOOLTIP_STYLE

TAB_STYLE = f"""
    QTabWidget::pane {{ border: none; border-top: 1px solid {COLORS['border']}; }}
    QTabBar::tab {{
        background: transparent; color: {COLORS['text_medium']};
        border: none; border-bottom: 2px solid transparent;
        padding: 6px 12px; font-size: 9.5pt;
    }}
    QTabBar::tab:selected {{
        color: {COLORS['text_dark']}; font-weight: 600;
        border-bottom: 2px solid {COLORS['accent']};
    }}
    QTabBar::tab:disabled {{ color: {COLORS['text_light']}; }}
"""

LOG_STYLE = f"""
    QTextEdit {{
        background-color: #1E1E1E;
        color: #CCCCCC;
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 9.5pt;
        border: 1px solid {COLORS['primary']};
        border-radius: 3px;
    }}
"""

PROGRESS_STYLE = f"""
    QProgressBar {{
        border: 1px solid {COLORS['border_dark']};
        border-radius: 3px;
        text-align: center;
        height: 16px;
        font-size: 8.5pt;
    }}
    QProgressBar::chunk {{
        background-color: {COLORS['accent']};
        border-radius: 2px;
    }}
"""

CHECKBOX_STYLE = f"""
    QCheckBox {{
        font-size: 8.5pt;
        color: {COLORS['text_dark']};
        spacing: 5px;
    }}
"""


def suppress_button_focus_rects(root_widget) -> None:
    """v2.9.101 — retire le rectangle de focus natif (carre bleu) des boutons.

    Le QSS ``outline: none`` ne suffit pas toujours sous les themes QGIS /
    Windows : le style natif dessine encore un focus rect.  On coupe le
    focus clavier des boutons d'action (pas des champs de saisie).
    """
    try:
        from qgis.PyQt.QtCore import QCoreApplication, Qt
        from qgis.PyQt.QtWidgets import QPushButton, QToolButton, QWidget
    except Exception as _exc:
        from ..core.diagnostics import log_swallowed
        log_swallowed("styles_qt : suppress_button_focus_rects", _exc)
        return
    if root_widget is None:
        return
    for cls in (QPushButton, QToolButton):
        for btn in root_widget.findChildren(cls):
            try:
                btn.setFocusPolicy(Qt.NoFocus)
                # macOS / certains styles
                btn.setAttribute(Qt.WA_MacShowFocusRect, False)
            except Exception as _exc:
                from ..core.diagnostics import log_swallowed
                log_swallowed("styles_qt : suppress_button_focus_rects", _exc)
                # style natif sans WA_MacShowFocusRect
                pass


def make_collapsible_help(text: str, parent=None):
    """ⓘ Aide repliée par défaut — pattern unique (v2.9.124).

    Tous les longs textes d'aide du plugin passent par ici : pas de
    surcharge permanente, dépliable au clic. Retourne le widget
    conteneur ; ``._help_body`` = QLabel (texte encore mutable).
    """
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtCore import QCoreApplication
    from qgis.PyQt.QtWidgets import (
        QWidget, QVBoxLayout, QLabel, QToolButton)

    wrap = QWidget(parent)
    lay = QVBoxLayout(wrap)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(2)
    hint_btn = QToolButton(wrap)
    hint_btn.setText(QCoreApplication.translate("StylesQt", "ⓘ Aide"))
    hint_btn.setCheckable(True)
    hint_btn.setChecked(False)
    hint_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
    hint_btn.setCursor(Qt.PointingHandCursor)
    hint_btn.setToolTip(QCoreApplication.translate("StylesQt", "Afficher l'aide"))
    hint_btn.setStyleSheet(
        f"QToolButton {{ color:{COLORS['text_medium']}; border:none; "
        f"padding:2px 0; font-size:8.5pt; text-align:left; }}"
        f"QToolButton:checked {{ font-weight:600; }}")
    hint_lab = QLabel(str(text or ""), wrap)
    hint_lab.setObjectName("label_hint")
    hint_lab.setWordWrap(True)
    hint_lab.setVisible(False)
    hint_btn.toggled.connect(hint_lab.setVisible)
    # CHK-35 — rallumeur : même setter, argument non-const
    hint_lab.setVisible(hint_btn.isChecked())
    lay.addWidget(hint_btn, 0, Qt.AlignLeft)
    lay.addWidget(hint_lab)
    wrap._help_btn = hint_btn
    wrap._help_body = hint_lab
    return wrap


# ---------------------------------------------------------------------------
# Typographie unique : Inter 9,5 pt (titre 11 pt semi-gras, aide 8,5 pt).
# Appliquée à chaque fenêtre DrillMaster (docks, dialogues, menus) — et à
# elles seules : la police globale de QGIS n'est jamais modifiée.
# ---------------------------------------------------------------------------
from qgis.PyQt.QtCore import QEvent, QObject


def base_font():
    from qgis.PyQt.QtGui import QFont
    load_fonts()
    font = QFont("Inter")
    font.setPointSizeF(9.5)
    font.setStyleStrategy(QFont.PreferAntialias)
    return font


def _is_plugin_window(widget):
    root = __name__.split(".")[0]
    while widget is not None:
        if type(widget).__module__.split(".")[0] == root:
            return True
        widget = widget.parentWidget()
    return False


class TypographyFilter(QObject):
    """Donne la police commune aux fenêtres du plugin à leur ouverture."""

    def eventFilter(self, obj, event):
        try:
            if (event.type() == QEvent.Show and obj.isWidgetType()
                    and obj.isWindow() and not obj.property("dm_font")
                    and _is_plugin_window(obj)):
                obj.setProperty("dm_font", True)
                obj.setFont(base_font())
        except Exception as _exc:
            from ..core.diagnostics import log_swallowed
            log_swallowed("TypographyFilter", _exc)
        return False


_filter = []


def install_typography():
    from qgis.PyQt.QtWidgets import QApplication
    if not _filter:
        _filter.append(TypographyFilter())
        QApplication.instance().installEventFilter(_filter[0])


def remove_typography():
    from qgis.PyQt.QtWidgets import QApplication
    if _filter:
        QApplication.instance().removeEventFilter(_filter.pop())
