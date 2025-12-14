import os
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QFileDialog, QLabel, QSlider, QMessageBox, 
                             QTabWidget, QListWidget, QListWidgetItem, QSpinBox,
                             QFrame, QAbstractItemView, QApplication)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QMovie, QPixmap, QIcon

from core.ffmpeg_handler import get_gif_info, extract_gif_frame, create_gif_from_images
from core.translations import tr


class GifFrameExtractorTab(QWidget):
    """Tab for extracting frames from GIF files."""
    
    def __init__(self):
        super().__init__()
        self.gif_path = None
        self.frame_count = 0
        self.current_frame = 0
        self.movie = None
        self.gif_original_size = None  # Store original GIF size
        self.preview_container = None  # Reference to preview container
        
        self.setAcceptDrops(True)
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # Header
        header_layout = QHBoxLayout()
        
        self.title_label = QLabel(tr("gif_frame_extractor"))
        self.title_label.setObjectName("HeaderLabel")
        header_layout.addWidget(self.title_label)
        
        header_layout.addStretch()
        
        self.open_btn = QPushButton(tr("select_gif"))
        self.open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_btn.clicked.connect(self.open_gif)
        header_layout.addWidget(self.open_btn)
        
        self.close_btn = QPushButton(tr("close_gif"))
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(self.close_gif)
        header_layout.addWidget(self.close_btn)
        
        layout.addLayout(header_layout)
        
        # GIF Preview Area
        self.preview_container = QFrame()
        self.preview_container.setStyleSheet("background-color: #f0f0f0; border-radius: 8px; border: 1px solid #ddd;")
        preview_layout = QVBoxLayout(self.preview_container)
        preview_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.gif_label = QLabel(tr("drag_drop_gif"))
        self.gif_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.gif_label.setMinimumHeight(300)
        self.gif_label.setStyleSheet("color: #888; font-size: 14px;")
        preview_layout.addWidget(self.gif_label)
        
        layout.addWidget(self.preview_container, stretch=1)
        
        # Frame controls
        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(15)
        
        self.frame_info_label = QLabel(f"{tr('current_frame')}: 0 / 0")
        self.frame_info_label.setMinimumWidth(150)
        controls_layout.addWidget(self.frame_info_label)
        
        self.frame_slider = QSlider(Qt.Orientation.Horizontal)
        self.frame_slider.setMinimum(0)
        self.frame_slider.setMaximum(0)
        self.frame_slider.valueChanged.connect(self.on_frame_changed)
        self.frame_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        controls_layout.addWidget(self.frame_slider)
        
        self.prev_btn = QPushButton("<")
        self.prev_btn.setFixedWidth(40)
        self.prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.prev_btn.clicked.connect(self.prev_frame)
        controls_layout.addWidget(self.prev_btn)
        
        self.next_btn = QPushButton(">")
        self.next_btn.setFixedWidth(40)
        self.next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_btn.clicked.connect(self.next_frame)
        controls_layout.addWidget(self.next_btn)
        
        layout.addLayout(controls_layout)
        
        # Extract button
        self.extract_btn = QPushButton(tr("extract_this_frame"))
        self.extract_btn.setObjectName("PrimaryBtn")
        self.extract_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.extract_btn.clicked.connect(self.extract_frame)
        layout.addWidget(self.extract_btn)
        
        # Status
        self.status_label = QLabel(tr("ready"))
        self.status_label.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(self.status_label)
        
    def open_gif(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, tr("select_gif"), "", "GIF Files (*.gif)"
        )
        if file_path:
            self.load_gif(file_path)
            
    def load_gif(self, file_path):
        self.gif_path = file_path
        
        # Get GIF info
        info = get_gif_info(file_path)
        if info:
            self.frame_count = info['frame_count']
        else:
            self.frame_count = 1
            
        self.current_frame = 0
        self.frame_slider.setMaximum(max(0, self.frame_count - 1))
        self.frame_slider.setValue(0)
        
        # Load and display GIF
        self.movie = QMovie(file_path)
        
        # Store original size and scale to fit preview
        self.gif_original_size = self.movie.currentImage().size()
        if self.gif_original_size.isEmpty():
            # If can't get size from first frame, use a default
            self.movie.jumpToFrame(0)
            self.gif_original_size = self.movie.currentImage().size()
        
        self._update_gif_scale()
        
        self.gif_label.setMovie(self.movie)
        self.movie.jumpToFrame(0)
        
        self.update_frame_info()
        self.status_label.setText(tr("gif_loaded"))
        
    def _update_gif_scale(self):
        """Update GIF scale to fit preview container."""
        if not self.movie or not self.preview_container:
            return
            
        # Get available size (with some margin)
        container_size = self.preview_container.size()
        available_width = container_size.width() - 40  # margin
        available_height = container_size.height() - 40
        
        if available_width <= 0 or available_height <= 0:
            available_width = 600
            available_height = 400
        
        # Calculate scaled size keeping aspect ratio
        if self.gif_original_size and not self.gif_original_size.isEmpty():
            orig_w = self.gif_original_size.width()
            orig_h = self.gif_original_size.height()
            
            # Scale to fit
            scale_w = available_width / orig_w
            scale_h = available_height / orig_h
            scale = min(scale_w, scale_h, 1.0)  # Don't upscale beyond original
            
            # Actually, let's allow upscaling for small GIFs
            scale = min(scale_w, scale_h)
            
            new_w = int(orig_w * scale)
            new_h = int(orig_h * scale)
            
            self.movie.setScaledSize(QSize(new_w, new_h))
        
    def on_frame_changed(self, value):
        """Update frame when slider changes. Handle backward jumps."""
        old_frame = self.current_frame
        self.current_frame = value
        
        if self.movie and self.gif_path:
            # QMovie.jumpToFrame() can only go forward, not backward
            # For backward jumps, we need to recreate the movie
            if value < old_frame:
                # Recreate movie and jump to target frame
                self.movie = QMovie(self.gif_path)
                self._update_gif_scale()
                self.gif_label.setMovie(self.movie)
                # Jump forward to target frame
                for i in range(value + 1):
                    self.movie.jumpToFrame(i)
            else:
                self.movie.jumpToFrame(value)
        
        self.update_frame_info()
        
    def prev_frame(self):
        if self.current_frame > 0:
            self.frame_slider.setValue(self.current_frame - 1)
            
    def next_frame(self):
        if self.current_frame < self.frame_count - 1:
            self.frame_slider.setValue(self.current_frame + 1)
            
    def update_frame_info(self):
        self.frame_info_label.setText(
            f"{tr('current_frame')}: {self.current_frame + 1} / {self.frame_count}"
        )
        
    def extract_frame(self):
        if not self.gif_path:
            QMessageBox.warning(self, tr("warning"), tr("select_gif"))
            return
            
        # Get save path
        dir_name = os.path.dirname(self.gif_path)
        base_name = os.path.splitext(os.path.basename(self.gif_path))[0]
        default_name = f"{base_name}_frame{self.current_frame + 1}.png"
        
        save_path, _ = QFileDialog.getSaveFileName(
            self, tr("extract_this_frame"), 
            os.path.join(dir_name, default_name),
            "PNG Files (*.png)"
        )
        
        if not save_path:
            return
            
        success, error = extract_gif_frame(self.gif_path, self.current_frame, save_path)
        
        if success:
            self.status_label.setText(f"{tr('frame_extracted')}: {os.path.basename(save_path)}")
            QMessageBox.information(self, tr("success"), tr("frame_extracted"))
        else:
            self.status_label.setText(tr("extraction_failed"))
            QMessageBox.warning(self, tr("error"), f"{tr('extraction_failed')}\n{error}")
            
    def close_gif(self):
        if self.movie:
            self.movie.stop()
            self.movie = None
        self.gif_path = None
        self.gif_original_size = None
        self.frame_count = 0
        self.current_frame = 0
        self.frame_slider.setMaximum(0)
        self.frame_slider.setValue(0)
        self.gif_label.clear()
        self.gif_label.setText(tr("drag_drop_gif"))
        self.update_frame_info()
        self.status_label.setText(tr("ready"))
        
    def resizeEvent(self, event):
        """Handle resize to rescale GIF."""
        super().resizeEvent(event)
        if self.movie and self.gif_original_size:
            current_frame = self.current_frame
            self._update_gif_scale()
            self.movie.jumpToFrame(current_frame)
            
    def showEvent(self, event):
        """Handle show event to scale GIF on first display."""
        super().showEvent(event)
        if self.movie and self.gif_original_size:
            current_frame = self.current_frame
            self._update_gif_scale()
            self.movie.jumpToFrame(current_frame)
        
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith('.gif'):
                    event.accept()
                    return
        event.ignore()
        
    def dropEvent(self, event):
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if file_path.lower().endswith('.gif'):
                self.load_gif(file_path)
                break
                
    def update_ui_text(self):
        self.title_label.setText(tr("gif_frame_extractor"))
        self.open_btn.setText(tr("select_gif"))
        self.close_btn.setText(tr("close_gif"))
        self.extract_btn.setText(tr("extract_this_frame"))
        self.status_label.setText(tr("ready"))
        self.update_frame_info()
        if not self.gif_path:
            self.gif_label.setText(tr("drag_drop_gif"))


class GifMakerTab(QWidget):
    """Tab for creating GIF from images."""
    
    def __init__(self):
        super().__init__()
        self.image_paths = []
        
        self.setAcceptDrops(True)
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # Header
        header_layout = QHBoxLayout()
        
        self.title_label = QLabel(tr("gif_maker"))
        self.title_label.setObjectName("HeaderLabel")
        header_layout.addWidget(self.title_label)
        
        header_layout.addStretch()
        
        self.add_btn = QPushButton(tr("add_images"))
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self.add_images)
        header_layout.addWidget(self.add_btn)
        
        self.sort_btn = QPushButton(tr("sort_by_name"))
        self.sort_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sort_btn.clicked.connect(self.sort_by_name)
        header_layout.addWidget(self.sort_btn)
        
        self.clear_btn = QPushButton(tr("clear_list"))
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.clicked.connect(self.clear_list)
        header_layout.addWidget(self.clear_btn)
        
        layout.addLayout(header_layout)
        
        # Image List
        self.image_list = QListWidget()
        self.image_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.image_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.image_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.image_list.setIconSize(QSize(64, 64))
        self.image_list.setSpacing(5)
        self.image_list.model().rowsMoved.connect(self.on_rows_moved)
        layout.addWidget(self.image_list, stretch=1)
        
        # Image controls
        img_controls = QHBoxLayout()
        
        self.move_up_btn = QPushButton(tr("move_up"))
        self.move_up_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.move_up_btn.clicked.connect(self.move_up)
        img_controls.addWidget(self.move_up_btn)
        
        self.move_down_btn = QPushButton(tr("move_down"))
        self.move_down_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.move_down_btn.clicked.connect(self.move_down)
        img_controls.addWidget(self.move_down_btn)
        
        self.remove_btn = QPushButton(tr("remove_selected"))
        self.remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_btn.clicked.connect(self.remove_selected)
        img_controls.addWidget(self.remove_btn)
        
        img_controls.addStretch()
        
        self.count_label = QLabel("0 " + tr("images"))
        img_controls.addWidget(self.count_label)
        
        layout.addLayout(img_controls)
        
        # GIF Settings
        settings_layout = QHBoxLayout()
        settings_layout.setSpacing(20)
        
        # FPS
        fps_layout = QHBoxLayout()
        self.fps_label = QLabel(tr("fps") + ":")
        fps_layout.addWidget(self.fps_label)
        
        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(1, 30)
        self.fps_spin.setValue(10)
        self.fps_spin.setFixedWidth(80)
        fps_layout.addWidget(self.fps_spin)
        
        settings_layout.addLayout(fps_layout)
        
        # Loop count
        loop_layout = QHBoxLayout()
        self.loop_label = QLabel(tr("loop_count") + ":")
        loop_layout.addWidget(self.loop_label)
        
        self.loop_spin = QSpinBox()
        self.loop_spin.setRange(0, 999)
        self.loop_spin.setValue(0)
        self.loop_spin.setFixedWidth(120)  # Wider to fit "无限循环 (0)"
        self.loop_spin.setSpecialValueText(tr("loop_infinite"))
        loop_layout.addWidget(self.loop_spin)
        
        settings_layout.addLayout(loop_layout)
        settings_layout.addStretch()
        
        layout.addLayout(settings_layout)
        
        # Create button
        self.create_btn = QPushButton(tr("create_gif"))
        self.create_btn.setObjectName("PrimaryBtn")
        self.create_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.create_btn.clicked.connect(self.create_gif)
        layout.addWidget(self.create_btn)
        
        # Status
        self.status_label = QLabel(tr("ready"))
        self.status_label.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(self.status_label)
        
    def add_images(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, tr("add_images"), "",
            "Image Files (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if file_paths:
            for path in file_paths:
                self.add_image_to_list(path)
            self.update_count()
            
    def add_image_to_list(self, path):
        if path not in self.image_paths:
            self.image_paths.append(path)
            
            item = QListWidgetItem()
            item.setText(os.path.basename(path))
            item.setData(Qt.ItemDataRole.UserRole, path)
            
            # Load thumbnail
            pixmap = QPixmap(path)
            if not pixmap.isNull():
                pixmap = pixmap.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio, 
                                       Qt.TransformationMode.SmoothTransformation)
                item.setIcon(QIcon(pixmap))
                
            self.image_list.addItem(item)
            
    def sort_by_name(self):
        # Get all paths
        paths = []
        for i in range(self.image_list.count()):
            item = self.image_list.item(i)
            paths.append(item.data(Qt.ItemDataRole.UserRole))
        
        # Sort by filename
        paths.sort(key=lambda x: os.path.basename(x).lower())
        
        # Rebuild list
        self.image_list.clear()
        self.image_paths.clear()
        
        for path in paths:
            self.add_image_to_list(path)
            
    def clear_list(self):
        self.image_list.clear()
        self.image_paths.clear()
        self.update_count()
        
    def move_up(self):
        current_row = self.image_list.currentRow()
        if current_row > 0:
            item = self.image_list.takeItem(current_row)
            self.image_list.insertItem(current_row - 1, item)
            self.image_list.setCurrentRow(current_row - 1)
            self.sync_paths_from_list()
            
    def move_down(self):
        current_row = self.image_list.currentRow()
        if current_row < self.image_list.count() - 1:
            item = self.image_list.takeItem(current_row)
            self.image_list.insertItem(current_row + 1, item)
            self.image_list.setCurrentRow(current_row + 1)
            self.sync_paths_from_list()
            
    def remove_selected(self):
        for item in self.image_list.selectedItems():
            path = item.data(Qt.ItemDataRole.UserRole)
            if path in self.image_paths:
                self.image_paths.remove(path)
            self.image_list.takeItem(self.image_list.row(item))
        self.update_count()
        
    def on_rows_moved(self):
        self.sync_paths_from_list()
        
    def sync_paths_from_list(self):
        self.image_paths.clear()
        for i in range(self.image_list.count()):
            item = self.image_list.item(i)
            self.image_paths.append(item.data(Qt.ItemDataRole.UserRole))
            
    def update_count(self):
        count = self.image_list.count()
        self.count_label.setText(f"{count} " + tr("images"))
        
    def create_gif(self):
        # Sync paths from list
        self.sync_paths_from_list()
        
        if len(self.image_paths) < 2:
            QMessageBox.warning(self, tr("warning"), tr("no_images"))
            return
            
        # Get save path
        save_path, _ = QFileDialog.getSaveFileName(
            self, tr("create_gif"), "", "GIF Files (*.gif)"
        )
        
        if not save_path:
            return
            
        if not save_path.lower().endswith('.gif'):
            save_path += '.gif'
            
        self.status_label.setText(tr("processing"))
        QApplication.processEvents()
        
        fps = self.fps_spin.value()
        loop = self.loop_spin.value()
        
        success, error = create_gif_from_images(self.image_paths, save_path, fps, loop)
        
        if success:
            self.status_label.setText(tr("gif_created"))
            QMessageBox.information(self, tr("success"), tr("gif_created"))
        else:
            self.status_label.setText(tr("error"))
            QMessageBox.warning(self, tr("error"), f"{tr('operation_failed')}\n{error}")
            
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                ext = os.path.splitext(url.toLocalFile())[1].lower()
                if ext in ['.png', '.jpg', '.jpeg', '.bmp', '.webp']:
                    event.accept()
                    return
        event.ignore()
        
    def dropEvent(self, event):
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            ext = os.path.splitext(file_path)[1].lower()
            if ext in ['.png', '.jpg', '.jpeg', '.bmp', '.webp']:
                self.add_image_to_list(file_path)
        self.update_count()
        
    def update_ui_text(self):
        self.title_label.setText(tr("gif_maker"))
        self.add_btn.setText(tr("add_images"))
        self.sort_btn.setText(tr("sort_by_name"))
        self.clear_btn.setText(tr("clear_list"))
        self.move_up_btn.setText(tr("move_up"))
        self.move_down_btn.setText(tr("move_down"))
        self.remove_btn.setText(tr("remove_selected"))
        self.fps_label.setText(tr("fps") + ":")
        self.loop_label.setText(tr("loop_count") + ":")
        self.loop_spin.setSpecialValueText(tr("loop_infinite"))
        self.create_btn.setText(tr("create_gif"))
        self.status_label.setText(tr("ready"))
        self.update_count()


class GifWidget(QWidget):
    """Main GIF tools widget with tabs."""
    
    def __init__(self):
        super().__init__()
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.tab_widget = QTabWidget()
        
        self.extractor_tab = GifFrameExtractorTab()
        self.maker_tab = GifMakerTab()
        
        self.tab_widget.addTab(self.extractor_tab, tr("gif_frame_extractor"))
        self.tab_widget.addTab(self.maker_tab, tr("gif_maker"))
        
        layout.addWidget(self.tab_widget)
        
    def update_ui_text(self):
        self.tab_widget.setTabText(0, tr("gif_frame_extractor"))
        self.tab_widget.setTabText(1, tr("gif_maker"))
        self.extractor_tab.update_ui_text()
        self.maker_tab.update_ui_text()
