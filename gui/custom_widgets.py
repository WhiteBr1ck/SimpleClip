from PyQt6.QtWidgets import QSlider, QStyleOptionSlider, QStyle
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter

class MarkedSlider(QSlider):
    def __init__(self, orientation, parent=None):
        super().__init__(orientation, parent)
        self.start_mark = 0
        self.end_mark = 0
        self.duration = 0
        
    def set_marks(self, start, end, duration):
        self.start_mark = start
        self.end_mark = end
        self.duration = duration
        self.update()
        
    def paintEvent(self, event):
        super().paintEvent(event)
        
        if self.duration <= 0:
            return
            
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        groove = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderGroove, self)
        
        # Calculate positions
        # Available width for travel
        w = groove.width()
        x = groove.x()
        
        start_ratio = self.start_mark / self.duration
        end_ratio = self.end_mark / self.duration
        
        start_x = x + int(start_ratio * w)
        end_x = x + int(end_ratio * w)
        
        # Draw markers
        # Start marker (Green) - Only if not at 0
        if self.start_mark > 0:
            painter.setBrush(Qt.GlobalColor.green)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRect(start_x - 2, groove.y() - 5, 4, groove.height() + 10)
        
        # End marker (Red) - Only if not at end
        if self.end_mark < self.duration:
            painter.setBrush(Qt.GlobalColor.red)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRect(end_x - 2, groove.y() - 5, 4, groove.height() + 10)
