from string import Template

from PySide6.QtGui import QColor, QPalette

THEMES = {
    "siam": dict(name="Таиланд", bg="#0e1c2c", panel="#15293a", field="#1e3747",
                 line="#305061", hover="#274858", text="#fff2dc", muted="#b3cccf",
                 selected="#403743", accent="#ffcf78", button="#ffbe61", ink="#291e27",
                 warn="#ff9377", danger="#ff8297", blue="#61dfc5", bar="#167564",
                 colors="#ffca73 #55d8bd #ff8996 #8cbffa #c2a0f6 #ff9e69 #9bbac7"),
    "graphite": dict(name="Графит", bg="#0d1117", panel="#161b22", field="#212830",
                     line="#343d48", hover="#2a333f", text="#f0f6fc", muted="#abb8c7",
                     selected="#183328", accent="#65dc91", button="#238636", ink="#ffffff",
                     warn="#efb85c", danger="#ff8581", blue="#79baff", bar="#298149",
                     colors="#65dc91 #79baff #bc9cff #efb85c #ff8581 #57cacc #a1adbc"),
    "amber": dict(name="Янтарь", bg="#242321", panel="#302e2b", field="#3c3935",
                  line="#534e47", hover="#48433c", text="#fffaf1", muted="#c8c1b6",
                  selected="#504328", accent="#ffdc38", button="#ffdc38", ink="#262013",
                  warn="#ffab60", danger="#ff8e83", blue="#91caff", bar="#94601c",
                  colors="#ffdc38 #71d9ab #ff9871 #91caff #cfacf7 #ef95bd #c4bbae"),
    "light": dict(name="Светлая", bg="#f4f6fa", panel="#ffffff", field="#edf1f7",
                  line="#cdd6e3", hover="#e3eaf4", text="#18263b", muted="#50637b",
                  selected="#dbe9ff", accent="#1559ba", button="#205fc3", ink="#ffffff",
                  warn="#a75608", danger="#b5283c", blue="#6847b2", bar="#205fc3",
                  colors="#1559ba #087963 #7548b5 #a75608 #b52853 #12728e #556379"),
}


def palette(theme):
    result = QPalette()
    for role, key in {
        "Window": "bg", "WindowText": "text", "Base": "panel", "Text": "text",
        "Button": "field", "ButtonText": "text", "Highlight": "selected",
        "HighlightedText": "text", "PlaceholderText": "muted", "ToolTipBase": "panel",
        "ToolTipText": "text", "Link": "accent",
    }.items():
        result.setColor(getattr(QPalette.ColorRole, role), QColor(theme[key]))
    return result


STYLE = Template("""
QWidget {background:$bg; color:$text; font:14px 'Segoe UI'; selection-background-color:$selected; selection-color:$text}
QLabel {background:transparent}
QLabel#muted {color:$muted; font-size:13px}
QListWidget, QTreeWidget {background:$panel; border:1px solid $line; border-radius:10px; outline:none}
QListWidget {padding:6px}
QListWidget::item {padding:11px 13px; border-radius:7px; margin:2px 0}
QListWidget::item:hover, QTreeWidget::item:hover {background:$hover}
QListWidget::item:selected {background:$selected; color:$accent; font-weight:600}
QPushButton, QComboBox, QLineEdit, QSpinBox {background:$field; border:1px solid $line;
    border-radius:8px; padding:9px 13px}
QComboBox QLineEdit {padding:0; border:none}
QComboBox QAbstractItemView, QMenu, QToolTip {background:$panel; color:$text; border:1px solid $line; padding:5px}
QMenu::item {padding:7px 14px}
QMenu::item:selected {background:$selected}
QPushButton:hover {background:$hover}
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QSpinBox:focus {border-color:$accent}
QPushButton#primary {background:$button; color:$ink; font-weight:600; border-color:$button}
QPushButton#primary:hover {border-color:$text}
QPushButton:disabled, QComboBox:disabled {color:$muted; background:$panel}
QTabWidget::pane {border:none}
QHeaderView::section {background:$field; color:$muted; border:none; padding:11px}
QTreeWidget::indicator {width:15px; height:15px; border:1px solid $muted; border-radius:4px; background:$panel}
QTreeWidget::indicator:checked {background:$accent; border:2px solid $line}
QTreeWidget::item {height:38px; padding-left:7px; border-bottom:1px solid $line}
QTreeWidget::item:selected {background:$selected}
QProgressBar {margin:9px 15px; background:$field; border:none; border-radius:4px; text-align:center; color:$text}
QProgressBar::chunk {background:$bar; border-radius:4px}
QPushButton#drive {background:$panel; padding:0; border-radius:10px}
QPushButton#drive:hover, QPushButton#drive:focus {background:$hover; border-color:$accent}
QPushButton#drive:pressed {background:$selected}
QPushButton#drive QLabel {color:$muted; font-size:13px}
QPushButton#drive QLabel#letter {font-size:17px; font-weight:700; color:$text}
QPushButton#drive QProgressBar {background:$line; border-radius:3px; margin:0}
QPushButton#drive QProgressBar::chunk {border-radius:3px}
""")
