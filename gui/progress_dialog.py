from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QProgressBar, QPushButton
from PyQt6.QtCore import Qt, pyqtSignal
from core.translations import tr
from core.settings import settings

class ProgressDialog(QDialog):
    cancelled = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("exporting"))
        self.setModal(False)  # Non-modal: can run in background
        self.setMinimumWidth(400)
        
        # Apply theme-appropriate styling
        self.apply_theme()
        
        self.init_ui()
        
    def apply_theme(self):
        """Apply theme-specific styling"""
        theme = settings.get("theme")
        if theme == "Dark":
            self.setStyleSheet("""
                QDialog {
                    background-color: #111111;
                    color: #e0e0e0;
                }
                QLabel {
                    color: #e0e0e0;
                }
                QPushButton {
                    background-color: #333333;
                    border: 1px solid #444444;
                    border-radius: 6px;
                    padding: 8px 16px;
                    color: #ffffff;
                }
                QPushButton:hover {
                    background-color: #444444;
                }
                QProgressBar {
                    border: 1px solid #333333;
                    border-radius: 4px;
                    background-color: #222222;
                    text-align: center;
                    color: #ffffff;
                }
                QProgressBar::chunk {
                    background-color: #7c4dff;
                }
            """)
        else:  # Light theme
            self.setStyleSheet("""
                QDialog {
                    background-color: #ffffff;
                    color: #333333;
                }
                QLabel {
                    color: #333333;
                }
                QPushButton {
                    background-color: #ffffff;
                    border: 1px solid #dddddd;
                    border-radius: 6px;
                    padding: 8px 16px;
                    color: #333333;
                }
                QPushButton:hover {
                    background-color: #f0f0f0;
                }
                QProgressBar {
                    border: 1px solid #dddddd;
                    border-radius: 4px;
                    background-color: #f5f5f5;
                    text-align: center;
                    color: #333333;
                }
                QProgressBar::chunk {
                    background-color: #6200ea;
                }
            """)
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # Status label
        self.status_label = QLabel(tr("processing"))
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        layout.addWidget(self.progress_bar)
        
        # Cancel button
        self.cancel_btn = QPushButton(tr("cancel_export"))
        self.cancel_btn.clicked.connect(self.on_cancel)
        layout.addWidget(self.cancel_btn)
        
    def set_progress(self, value):
        """Update progress bar value (0-100)"""
        self.progress_bar.setValue(int(value))
        self.status_label.setText(tr("exporting_progress").format(progress=int(value)))
        
    def on_cancel(self):
        """Handle cancel button click"""
        self.cancelled.emit()
        self.cancel_btn.setEnabled(False)
        self.status_label.setText(tr("export_cancelled"))
