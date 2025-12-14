import qdarktheme
from core.settings import settings

# Custom styles to augment the base theme
CUSTOM_STYLES = """
/* Sidebar specific styling */
QFrame#Sidebar {
    border-right: 1px solid palette(mid);
}

QLabel#SidebarTitle {
    font-size: 20px;
    font-weight: bold;
    padding-left: 10px;
    margin-bottom: 20px;
}

QPushButton#SidebarBtn {
    background-color: transparent;
    border: none;
    border-radius: 10px;
    padding: 14px 18px;
    text-align: left;
    font-size: 14px;
    font-weight: 600;
    margin: 2px 8px;
}

QPushButton#SidebarBtn:hover {
    background-color: rgba(128, 128, 128, 0.1);
}

QPushButton#SidebarBtn:checked {
    background-color: #3B82F6;
    color: white;
}

/* Header Labels */
QLabel#HeaderLabel {
    font-size: 28px;
    font-weight: 700;
}

QLabel#SubHeaderLabel {
    font-size: 14px;
    font-weight: 500;
    color: #888;
}

/* Settings Group */
QFrame#SettingsGroup {
    border: 1px solid palette(mid);
    border-radius: 8px;
    padding: 15px;
}

/* Primary Button override if needed, but theme usually handles it well. 
   We can force a specific color for primary actions if we want. */
QPushButton#PrimaryBtn {
    font-weight: bold;
    background-color: #3B82F6;
    color: white;
    border: none;
}
QPushButton#PrimaryBtn:hover {
    background-color: #2563EB;
}
QPushButton#PrimaryBtn:pressed {
    background-color: #1D4ED8;
}
"""

def get_current_theme():
    """Get the current theme stylesheet based on settings"""
    theme_name = settings.get("theme").lower()
    if theme_name not in ["light", "dark"]:
        theme_name = "light"
        
    # Load pyqtdarktheme
    # We can use 'auto' to follow system, but we have a setting.
    stylesheet = qdarktheme.load_stylesheet(theme_name)
    
    return stylesheet + CUSTOM_STYLES
