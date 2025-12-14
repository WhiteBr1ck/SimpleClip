from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTabWidget

from core.translations import tr
from gui.image_split_widget import ImageSplitWidget
from gui.image_compressor_widget import ImageCompressorWidget


class ImageToolsWidget(QWidget):
    """Combined image tools widget with tabs for split and compress."""
    
    def __init__(self):
        super().__init__()
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.tab_widget = QTabWidget()
        
        self.split_tab = ImageSplitWidget()
        self.compress_tab = ImageCompressorWidget()
        
        self.tab_widget.addTab(self.split_tab, tr("image_split"))
        self.tab_widget.addTab(self.compress_tab, tr("image_compressor"))
        
        layout.addWidget(self.tab_widget)
        
    def update_ui_text(self):
        self.tab_widget.setTabText(0, tr("image_split"))
        self.tab_widget.setTabText(1, tr("image_compressor"))
        self.split_tab.update_ui_text()
        self.compress_tab.update_ui_text()
