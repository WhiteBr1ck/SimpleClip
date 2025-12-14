import sys
import os

# Set Qt environment variables BEFORE importing PyQt6
os.environ['QT_MEDIA_BACKEND'] = 'ffmpeg'

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon, QFontDatabase
from PyQt6.QtCore import Qt

def main():
    app = QApplication(sys.argv)
    
    # Set application icon
    icon_path = os.path.join(os.path.dirname(__file__), "assets", "logo.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))
    
    # Load bundled font first
    font_path = os.path.join(os.path.dirname(__file__), "assets", "fonts", "Alibaba-PuHuiTi-Regular.ttf")
    if os.path.exists(font_path):
        font_id = QFontDatabase.addApplicationFont(font_path)
        if font_id != -1:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                family = families[0]
                print(f"Loaded font family: {family}")
                
                # Import QFont
                from PyQt6.QtGui import QFont
                
                # Create font with better rendering settings
                app_font = QFont(family, 12)  # Increased from 10pt to 12pt
                app_font.setStyleHint(QFont.StyleHint.SansSerif)
                
                # Enable antialiasing and smooth rendering
                app_font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
                app_font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
                
                # Set on app level
                app.setFont(app_font)
        else:
            print("Failed to load font from:", font_path)
    else:
        print("Font file not found:", font_path)
    
    # Import MainWindow AFTER QApplication and theme setup
    from gui.main_window import MainWindow
    window = MainWindow()
    
    # Also try setting font on window explicitly
    if 'app_font' in locals():
        window.setFont(app_font)
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
