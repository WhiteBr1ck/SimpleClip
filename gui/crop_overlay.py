from PyQt6.QtWidgets import QWidget, QMenu
from PyQt6.QtCore import Qt, QRectF, pyqtSignal, QPointF, QLineF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QAction

class CropOverlay(QWidget):
    """
    Transparent overlay for drawing multiple crop boxes on top of a video.
    Stores boxes in normalized coordinates (0.0-1.0).
    """
    boxesChanged = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor) # Visual feedback
        
        # List of normalized rects (QRectF(x, y, w, h) where values are 0.0-1.0)
        self.boxes = []
        
        # Interaction state
        self.current_box = None # QRectF (normalized) being drawn
        self.start_pos = None # QPointF (screen coords)
        self.is_drawing = False
        self.is_dragging = False
        self.is_resizing = False
        self.resize_handle = None
        self.drag_offset = QPointF(0, 0)
        self.selected_index = -1
        self.hover_index = -1
        
        # Snapping
        self.snap_threshold = 0.02 # Normalized threshold (e.g. 2%)
        self.snapping_enabled = True
        self.snap_lines = [] # List of (start_point, end_point) tuples for visual feedback
        
        # Styling
        self.border_color = QColor("#3B82F6") # Primary blue
        self.fill_color = QColor(59, 130, 246, 50) # Blue with alpha
        self.handle_size = 8
        self.snap_line_color = QColor("#FF0000") # Red for snap lines
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Draw all boxes
        for i, box in enumerate(self.boxes):
            self.draw_box(painter, box, i == self.selected_index)
            
        # Draw current drawing box
        if self.current_box:
            rect = QRectF(
                self.current_box.x() * self.width(),
                self.current_box.y() * self.height(),
                self.current_box.width() * self.width(),
                self.current_box.height() * self.height()
            )
            painter.setPen(QPen(Qt.GlobalColor.green, 2, Qt.PenStyle.SolidLine))
            painter.setBrush(QColor(0, 255, 0, 30))
            painter.drawRect(rect)
            
        # Draw snap lines
        if self.snap_lines:
            pen = QPen(self.snap_line_color, 1, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            for line in self.snap_lines:
                painter.drawLine(line)
                
    def draw_box(self, painter, box, is_selected):
        rect = QRectF(
            box.x() * self.width(),
            box.y() * self.height(),
            box.width() * self.width(),
            box.height() * self.height()
        )
        
        # Draw box
        pen = QPen(self.border_color, 2, Qt.PenStyle.SolidLine)
        if is_selected:
            pen.setColor(Qt.GlobalColor.green)
            pen.setWidth(3)
        
        painter.setPen(pen)
        painter.setBrush(self.fill_color)
        painter.drawRect(rect)
        
        # Draw handles if selected
        if is_selected:
            self.draw_handles(painter, rect)
            
    def draw_handles(self, painter, rect):
        handle_size = 8
        half = handle_size / 2
        
        # Corners
        handles = [
            rect.topLeft(), rect.topRight(),
            rect.bottomLeft(), rect.bottomRight(),
            # Edges
            QPointF(rect.center().x(), rect.top()),
            QPointF(rect.center().x(), rect.bottom()),
            QPointF(rect.left(), rect.center().y()),
            QPointF(rect.right(), rect.center().y())
        ]
        
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(Qt.GlobalColor.white)
        
        for p in handles:
            painter.drawRect(QRectF(p.x() - half, p.y() - half, handle_size, handle_size))

    def mousePressEvent(self, event):
        pos = QPointF(event.pos())
        self.drag_start_pos = pos
        self.is_dragging = False
        self.resize_handle = None
        
        # Check for resize handles first if a box is selected
        if self.selected_index >= 0:
            box = self.boxes[self.selected_index]
            rect = QRectF(
                box.x() * self.width(),
                box.y() * self.height(),
                box.width() * self.width(),
                box.height() * self.height()
            )
            handle = self.get_resize_handle(pos, rect)
            if handle:
                self.resize_handle = handle
                self.is_resizing = True
                return

        # Check if clicked inside an existing box
        clicked_index = -1
        for i, box in enumerate(self.boxes):
            rect = QRectF(
                box.x() * self.width(),
                box.y() * self.height(),
                box.width() * self.width(),
                box.height() * self.height()
            )
            if rect.contains(QPointF(pos)):
                clicked_index = i
                break
        
        if event.button() == Qt.MouseButton.LeftButton:
            if clicked_index >= 0:
                self.selected_index = clicked_index
                self.is_dragging = True
                self.drag_offset = QPointF(
                    self.boxes[clicked_index].x() - pos.x() / self.width(),
                    self.boxes[clicked_index].y() - pos.y() / self.height()
                )
                self.update()
            else:
                # Start drawing new box
                self.selected_index = -1
                self.is_drawing = True
                self.start_pos = pos
                self.current_box = QRectF()
                self.update()
        elif event.button() == Qt.MouseButton.RightButton:
            if clicked_index >= 0:
                self.selected_index = clicked_index
                self.show_context_menu(pos)
                
    def get_resize_handle(self, pos, rect):
        handle_size = 10
        half = handle_size / 2
        
        handles = {
            "tl": rect.topLeft(), "tr": rect.topRight(),
            "bl": rect.bottomLeft(), "br": rect.bottomRight(),
            "t": QPointF(rect.center().x(), rect.top()),
            "b": QPointF(rect.center().x(), rect.bottom()),
            "l": QPointF(rect.left(), rect.center().y()),
            "r": QPointF(rect.right(), rect.center().y())
        }
        
        for name, p in handles.items():
            r = QRectF(p.x() - half, p.y() - half, handle_size, handle_size)
            if r.contains(QPointF(pos)):
                return name
        return None

    def mouseMoveEvent(self, event):
        pos = QPointF(event.pos())
        
        # Update cursor
        if not self.is_drawing and not self.is_dragging and not self.is_resizing:
            if self.selected_index >= 0:
                box = self.boxes[self.selected_index]
                rect = QRectF(
                    box.x() * self.width(),
                    box.y() * self.height(),
                    box.width() * self.width(),
                    box.height() * self.height()
                )
                handle = self.get_resize_handle(pos, rect)
                if handle in ["tl", "br"]:
                    self.setCursor(Qt.CursorShape.SizeFDiagCursor)
                elif handle in ["tr", "bl"]:
                    self.setCursor(Qt.CursorShape.SizeBDiagCursor)
                elif handle in ["t", "b"]:
                    self.setCursor(Qt.CursorShape.SizeVerCursor)
                elif handle in ["l", "r"]:
                    self.setCursor(Qt.CursorShape.SizeHorCursor)
                elif rect.contains(QPointF(pos)):
                    self.setCursor(Qt.CursorShape.SizeAllCursor)
                else:
                    self.setCursor(Qt.CursorShape.ArrowCursor)
            else:
                self.setCursor(Qt.CursorShape.CrossCursor)
                
        if self.is_drawing:
            # Update current box
            rect = QRectF(self.start_pos, pos).normalized()
            # Constrain to widget bounds
            rect = rect.intersected(QRectF(0, 0, self.width(), self.height()))
            
            self.current_box = QRectF(
                rect.x() / self.width(),
                rect.y() / self.height(),
                rect.width() / self.width(),
                rect.height() / self.height()
            )
            self.update()
            
        elif self.is_dragging and self.selected_index >= 0:
            # Move box
            box = self.boxes[self.selected_index]
            new_x = pos.x() / self.width() + self.drag_offset.x()
            new_y = pos.y() / self.height() + self.drag_offset.y()
            
            # Snap logic
            self.snap_lines = []
            if self.snapping_enabled:
                # Snap X (Left, Center, Right)
                snap_x_targets = [0.0, 0.5, 1.0]
                box_x_points = [new_x, new_x + box.width() / 2, new_x + box.width()]
                
                for i, bx in enumerate(box_x_points):
                    for tx in snap_x_targets:
                        if abs(bx - tx) < 0.01: # Snap threshold
                            offset = tx - bx
                            new_x += offset
                            # Add visual guide
                            x_px = tx * self.width()
                            self.snap_lines.append(QLineF(x_px, 0, x_px, self.height()))
                            break
                            
                # Snap Y (Top, Center, Bottom)
                snap_y_targets = [0.0, 0.5, 1.0]
                box_y_points = [new_y, new_y + box.height() / 2, new_y + box.height()]
                
                for i, by in enumerate(box_y_points):
                    for ty in snap_y_targets:
                        if abs(by - ty) < 0.01:
                            offset = ty - by
                            new_y += offset
                            # Add visual guide
                            y_px = ty * self.height()
                            self.snap_lines.append(QLineF(0, y_px, self.width(), y_px))
                            break
            
            # Constrain to bounds
            new_x = max(0, min(1 - box.width(), new_x))
            new_y = max(0, min(1 - box.height(), new_y))
            
            self.boxes[self.selected_index] = QRectF(new_x, new_y, box.width(), box.height())
            self.update()
            
        elif self.is_resizing and self.selected_index >= 0:
            box = self.boxes[self.selected_index]
            rect = QRectF(
                box.x() * self.width(),
                box.y() * self.height(),
                box.width() * self.width(),
                box.height() * self.height()
            )
            
            if "l" in self.resize_handle:
                rect.setLeft(pos.x())
            if "r" in self.resize_handle:
                rect.setRight(pos.x())
            if "t" in self.resize_handle:
                rect.setTop(pos.y())
            if "b" in self.resize_handle:
                rect.setBottom(pos.y())
                
            # Normalize and constrain
            rect = rect.normalized()
            # Min size
            if rect.width() < 10: rect.setWidth(10)
            if rect.height() < 10: rect.setHeight(10)
            
            self.boxes[self.selected_index] = QRectF(
                rect.x() / self.width(),
                rect.y() / self.height(),
                rect.width() / self.width(),
                rect.height() / self.height()
            )
            self.update()

    def mouseReleaseEvent(self, event):
        if self.is_drawing and self.current_box:
            if self.current_box.width() > 0.01 and self.current_box.height() > 0.01:
                self.boxes.append(self.current_box)
                self.selected_index = len(self.boxes) - 1
            self.current_box = None
            self.is_drawing = False
            self.update()
            
        self.is_dragging = False
        self.is_resizing = False
        self.snap_lines = []
        self.update()
        
    def show_context_menu(self, pos):
        menu = QMenu(self)
        duplicate_action = QAction("Duplicate", self)
        duplicate_action.triggered.connect(self.duplicate_selected)
        menu.addAction(duplicate_action)
        
        delete_action = QAction("Delete", self)
        delete_action.triggered.connect(self.remove_selected)
        menu.addAction(delete_action)
        
        # Convert QPointF to QPoint for mapToGlobal
        menu.exec(self.mapToGlobal(pos.toPoint()))
    def duplicate_selected(self):
        if self.selected_index != -1:
            box = self.boxes[self.selected_index]
            # Offset slightly
            new_box = QRectF(box.x() + 0.02, box.y() + 0.02, box.width(), box.height())
            
            # Ensure inside
            if new_box.right() > 1: new_box.moveRight(1)
            if new_box.bottom() > 1: new_box.moveBottom(1)
            
            self.boxes.append(new_box)
            self.selected_index = len(self.boxes) - 1
            self.update()
            self.boxesChanged.emit()
            
    def remove_selected(self):
        if self.selected_index != -1:
            self.boxes.pop(self.selected_index)
            self.selected_index = -1
            self.update()
            self.boxesChanged.emit()
            
    def clear_all(self):
        self.boxes = []
        self.selected_index = -1
        self.update()
        self.boxesChanged.emit()

    def get_boxes(self):
        return self.boxes
        
    def apply_aspect_ratio(self, ratio):
        """
        Apply aspect ratio to selected box.
        If no box selected, create a new centered box with that ratio.
        ratio: float (width/height), e.g. 16/9.
        """
        if self.selected_index == -1:
            self.create_default_box(ratio)
            return
            
        box = self.boxes[self.selected_index]
        
        # Current dimensions in screen pixels
        w_px = box.width() * self.width()
        h_px = box.height() * self.height()
        
        # Calculate new height to match ratio (keeping width constant)
        # w / h = ratio  =>  h = w / ratio
        new_h_px = w_px / ratio
        
        # If new height is too big, adjust width instead
        if new_h_px > self.height():
            new_h_px = self.height()
            w_px = new_h_px * ratio
            
        # Convert back to normalized
        new_w = w_px / self.width()
        new_h = new_h_px / self.height()
        
        # Center the new box on the old center
        center = box.center()
        new_box = QRectF(0, 0, new_w, new_h)
        new_box.moveCenter(center)
        
        # Ensure inside bounds (0-1)
        if new_box.left() < 0: new_box.moveLeft(0)
        if new_box.top() < 0: new_box.moveTop(0)
        if new_box.right() > 1: new_box.moveRight(1)
        if new_box.bottom() > 1: new_box.moveBottom(1)
        
        self.boxes[self.selected_index] = new_box
        self.update()
        self.boxesChanged.emit()
        
    def create_default_box(self, ratio):
        """Create a centered box with the given aspect ratio"""
        # Default to 50% width
        w = 0.5
        h = (w * self.width() / ratio) / self.height()
        
        # If height is too big, scale down
        if h > 0.8:
            h = 0.8
            w = (h * self.height() * ratio) / self.width()
            
        x = (1.0 - w) / 2
        y = (1.0 - h) / 2
        
        self.boxes.append(QRectF(x, y, w, h))
        self.selected_index = len(self.boxes) - 1
        self.update()
        self.boxesChanged.emit()

    def set_snapping_enabled(self, enabled):
        self.snapping_enabled = enabled
        
    def set_full_screen_box(self):
        """Create a box covering the entire video"""
        self.boxes = [QRectF(0.0, 0.0, 1.0, 1.0)]
        self.selected_index = 0
        self.update()
        self.boxesChanged.emit()
