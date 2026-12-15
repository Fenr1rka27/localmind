ACCENT = "#6d5dfc"

STYLESHEET = f"""
* {{ font-size: 14px; }}
QWidget#sidebar {{ background: palette(alternate-base); border-right: 1px solid palette(mid); }}
QListWidget#nav {{ background: transparent; border: none; outline: none; }}
QListWidget#nav::item {{ padding: 10px 14px; border-radius: 8px; margin: 2px 8px; }}
QListWidget#nav::item:selected {{ background: {ACCENT}; color: white; }}
QLabel#h1 {{ font-size: 26px; font-weight: 700; }}
QLabel#h2 {{ font-size: 18px; font-weight: 600; }}
QLabel#muted {{ color: palette(placeholder-text); }}
QFrame#card {{ border: 1px solid palette(mid); border-radius: 12px; background: palette(base); }}
QPushButton {{ padding: 7px 16px; border-radius: 8px; border: 1px solid palette(mid); background: palette(button); }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: none; font-weight: 600; }}
QPushButton#primary:disabled {{ background: palette(mid); color: palette(placeholder-text); }}
QPushButton#danger {{ color: #d33; }}
QProgressBar {{ border: none; border-radius: 6px; background: palette(mid); height: 12px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 6px; }}
QPlainTextEdit, QLineEdit, QTextBrowser, QComboBox, QSpinBox, QDoubleSpinBox {{
    border: 1px solid palette(mid); border-radius: 8px; padding: 6px; background: palette(base); }}
QLabel#banner {{ background: #fff4d6; color: #6b4e00; border-radius: 8px; padding: 10px; }}
QLabel#ok {{ color: #2a9d55; font-weight: 600; }}
QLabel#bad {{ color: #d33; font-weight: 600; }}
"""
