import os
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QLabel, QListWidget, QFileDialog, QProgressBar,
                             QMessageBox, QListWidgetItem, QSpinBox, QGroupBox,
                             QFormLayout, QComboBox)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen
from typing import List

from core.translations import tr
from core.video_merger import VideoMerger


class MergeWorker(QThread):
    """Worker thread for merging videos."""
    
    progress = pyqtSignal(int)  # progress percentage
    finished = pyqtSignal(bool, str)  # success, error_message
    
    def __init__(self, merger: VideoMerger, video_paths: List[str], output_path: str):
        super().__init__()
        self.merger = merger
        self.video_paths = video_paths
        self.output_path = output_path
    
    def run(self):
        success, error = self.merger.merge_videos(
            self.video_paths,
            self.output_path,
            progress_callback=self.progress.emit
        )
        self.finished.emit(success, error)


class GridPreviewWidget(QLabel):
    """Widget to preview grid layout."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = 2
        self.cols = 2
        self.cell_width = 320
        self.cell_height = 180
        self.spacing = 10
        self.video_count = 0
        self.setMinimumSize(400, 300)
        self.setStyleSheet("background-color: #1a1a1a; border: 1px solid #444;")
    
    def update_grid(self, rows, cols, cell_width, cell_height, spacing, video_count):
        self.rows = rows
        self.cols = cols
        self.cell_width = cell_width
        self.cell_height = cell_height
        self.spacing = spacing
        self.video_count = video_count
        self.update()
    
    def paintEvent(self, event):
        super().paintEvent(event)
        
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Calculate scale to fit preview
        output_w = self.cols * self.cell_width + (self.cols + 1) * self.spacing
        output_h = self.rows * self.cell_height + (self.rows + 1) * self.spacing
        
        scale = min(self.width() / output_w, self.height() / output_h) * 0.9
        
        # Center the preview
        offset_x = (self.width() - output_w * scale) / 2
        offset_y = (self.height() - output_h * scale) / 2
        
        # Draw cells
        video_idx = 0
        for row in range(self.rows):
            for col in range(self.cols):
                x = offset_x + (self.spacing + col * (self.cell_width + self.spacing)) * scale
                y = offset_y + (self.spacing + row * (self.cell_height + self.spacing)) * scale
                w = self.cell_width * scale
                h = self.cell_height * scale
                
                # Draw cell background
                if video_idx < self.video_count:
                    painter.fillRect(int(x), int(y), int(w), int(h), QColor(60, 60, 60))
                    painter.setPen(QPen(QColor(0, 200, 0), 2))
                else:
                    painter.fillRect(int(x), int(y), int(w), int(h), QColor(30, 30, 30))
                    painter.setPen(QPen(QColor(100, 100, 100), 1))
                
                painter.drawRect(int(x), int(y), int(w), int(h))
                
                # Draw index
                painter.setPen(QColor(200, 200, 200))
                painter.drawText(int(x), int(y), int(w), int(h), 
                                Qt.AlignmentFlag.AlignCenter, str(video_idx + 1))
                
                video_idx += 1


class VideoMergerDialog(QDialog):
    """Dialog for merging multiple videos into grid layout."""
    
    def __init__(self, video_paths: List[str] = None, parent=None):
        super().__init__(parent)
        self.video_paths = video_paths if video_paths else []
        self.output_dir = ""  # Output directory
        self.worker = None
        self.merger = None
        
        # Enable drag and drop
        self.setAcceptDrops(True)
        
        self.setWindowTitle(tr("video_merger"))
        self.setMinimumSize(800, 700)
        self.init_ui()
        
        # Populate initial videos if provided
        if self.video_paths:
            for path in self.video_paths:
                item = QListWidgetItem(os.path.basename(path))
                item.setToolTip(path)
                self.video_list.addItem(item)
            # Set default output directory to first video's directory
            self.output_dir = os.path.dirname(self.video_paths[0])
            self.output_label.setText(self.output_dir)
            self.output_label.setStyleSheet("color: #ddd;")
            self.update_preview()
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        # Header
        header_label = QLabel(tr("video_merger_header"))
        header_label.setObjectName("HeaderLabel")
        layout.addWidget(header_label)
        
        # Main content in horizontal layout
        content_layout = QHBoxLayout()
        
        # Left side: Video list
        left_layout = QVBoxLayout()
        
        list_label = QLabel(tr("video_list"))
        left_layout.addWidget(list_label)
        
        self.video_list = QListWidget()
        self.video_list.setMinimumHeight(200)
        self.video_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.video_list.model().rowsMoved.connect(self.on_list_reordered)
        left_layout.addWidget(self.video_list)
        
        # Video list buttons
        list_btn_layout = QHBoxLayout()
        
        self.add_videos_btn = QPushButton(tr("add_videos"))
        self.add_videos_btn.clicked.connect(self.add_videos)
        list_btn_layout.addWidget(self.add_videos_btn)
        
        self.remove_btn = QPushButton(tr("remove"))
        self.remove_btn.clicked.connect(self.remove_selected_video)
        list_btn_layout.addWidget(self.remove_btn)
        
        self.clear_btn = QPushButton(tr("clear_all"))
        self.clear_btn.clicked.connect(self.clear_videos)
        list_btn_layout.addWidget(self.clear_btn)
        
        left_layout.addLayout(list_btn_layout)
        
        content_layout.addLayout(left_layout, stretch=1)
        
        # Right side: Grid settings and preview
        right_layout = QVBoxLayout()
        
        # Grid settings
        settings_group = QGroupBox(tr("grid_settings"))
        settings_layout = QFormLayout()
        
        grid_layout = QHBoxLayout()
        self.rows_spin = QSpinBox()
        self.rows_spin.setRange(1, 10)
        self.rows_spin.setValue(2)
        self.rows_spin.valueChanged.connect(self.update_preview)
        grid_layout.addWidget(QLabel(tr("grid_rows")))
        grid_layout.addWidget(self.rows_spin)
        
        grid_layout.addSpacing(10)
        
        self.cols_spin = QSpinBox()
        self.cols_spin.setRange(1, 10)
        self.cols_spin.setValue(2)
        self.cols_spin.valueChanged.connect(self.update_preview)
        grid_layout.addWidget(QLabel(tr("grid_cols")))
        grid_layout.addWidget(self.cols_spin)
        
        settings_layout.addRow(tr("grid_layout") + ":", grid_layout)
        
        cell_size_layout = QHBoxLayout()
        self.cell_width_spin = QSpinBox()
        self.cell_width_spin.setRange(100, 3840)
        self.cell_width_spin.setValue(640)
        self.cell_width_spin.setSingleStep(10)
        self.cell_width_spin.valueChanged.connect(self.update_preview)
        cell_size_layout.addWidget(QLabel(tr("width")))
        cell_size_layout.addWidget(self.cell_width_spin)
        
        cell_size_layout.addSpacing(10)
        
        self.cell_height_spin = QSpinBox()
        self.cell_height_spin.setRange(100, 2160)
        self.cell_height_spin.setValue(360)
        self.cell_height_spin.setSingleStep(10)
        self.cell_height_spin.valueChanged.connect(self.update_preview)
        cell_size_layout.addWidget(QLabel(tr("height")))
        cell_size_layout.addWidget(self.cell_height_spin)
        
        settings_layout.addRow(tr("cell_size") + ":", cell_size_layout)
        
        self.spacing_spin = QSpinBox()
        self.spacing_spin.setRange(0, 100)
        self.spacing_spin.setValue(10)
        self.spacing_spin.valueChanged.connect(self.update_preview)
        settings_layout.addRow(tr("spacing") + ":", self.spacing_spin)
        
        self.fps_combo = QComboBox()
        self.fps_combo.addItems(["24", "30", "60"])
        self.fps_combo.setCurrentText("30")
        settings_layout.addRow(tr("frame_rate") + ":", self.fps_combo)
        
        self.output_res_label = QLabel("1300 x 740")
        settings_layout.addRow(tr("output_resolution") + ":", self.output_res_label)
        
        settings_group.setLayout(settings_layout)
        right_layout.addWidget(settings_group)
        
        # Preview
        preview_label = QLabel(tr("layout_preview"))
        right_layout.addWidget(preview_label)
        
        self.preview_widget = GridPreviewWidget()
        right_layout.addWidget(self.preview_widget, stretch=1)
        
        content_layout.addLayout(right_layout, stretch=1)
        
        layout.addLayout(content_layout)
        
        # Output directory
        output_layout = QHBoxLayout()
        output_layout.addWidget(QLabel(tr("output_directory")))
        
        self.output_label = QLabel(tr("not_selected"))
        self.output_label.setStyleSheet("color: #888;")
        output_layout.addWidget(self.output_label, stretch=1)
        
        self.select_output_btn = QPushButton(tr("select"))
        self.select_output_btn.clicked.connect(self.select_output_dir)
        output_layout.addWidget(self.select_output_btn)
        
        layout.addLayout(output_layout)
        
        # Progress
        self.progress_label = QLabel("")
        layout.addWidget(self.progress_label)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # Bottom buttons
        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch()
        
        self.export_btn = QPushButton(tr("export_video"))
        self.export_btn.setObjectName("PrimaryBtn")
        self.export_btn.clicked.connect(self.export_video)
        bottom_layout.addWidget(self.export_btn)
        
        self.cancel_btn = QPushButton(tr("cancel"))
        self.cancel_btn.clicked.connect(self.reject)
        bottom_layout.addWidget(self.cancel_btn)
        
        layout.addLayout(bottom_layout)
        
        # Initial preview update
        self.update_preview()
    
    def add_videos(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            tr("select_videos"),
            "",
            "Video Files (*.mp4 *.mkv *.avi *.mov *.flv *.wmv *.webm)"
        )
        
        if files:
            for file in files:
                if file not in self.video_paths:
                    self.video_paths.append(file)
                    item = QListWidgetItem(os.path.basename(file))
                    item.setToolTip(file)
                    self.video_list.addItem(item)
            # Set default output directory if not set
            if not self.output_dir and files:
                self.output_dir = os.path.dirname(files[0])
                self.output_label.setText(self.output_dir)
                self.output_label.setStyleSheet("color: #ddd;")
            self.update_preview()
    
    def remove_selected_video(self):
        current_row = self.video_list.currentRow()
        if current_row >= 0:
            self.video_list.takeItem(current_row)
            self.video_paths.pop(current_row)
            self.update_preview()
    
    def clear_videos(self):
        self.video_list.clear()
        self.video_paths.clear()
        self.update_preview()
    
    def on_list_reordered(self):
        # Update video_paths based on new order
        self.video_paths = []
        for i in range(self.video_list.count()):
            item = self.video_list.item(i)
            self.video_paths.append(item.toolTip())
        self.update_preview()
    
    def update_preview(self):
        rows = self.rows_spin.value()
        cols = self.cols_spin.value()
        cell_w = self.cell_width_spin.value()
        cell_h = self.cell_height_spin.value()
        spacing = self.spacing_spin.value()
        
        # Update output resolution
        output_w = cols * cell_w + (cols + 1) * spacing
        output_h = rows * cell_h + (rows + 1) * spacing
        self.output_res_label.setText(f"{output_w} x {output_h}")
        
        # Update preview
        self.preview_widget.update_grid(rows, cols, cell_w, cell_h, spacing, len(self.video_paths))
    
    def export_video(self):
        # Validate
        if not self.video_paths:
            QMessageBox.warning(self, tr("warning"), tr("no_videos_selected"))
            return
        
        if not self.output_dir:
            QMessageBox.warning(self, tr("warning"), tr("no_output_directory"))
            return
        
        # Get save path with default directory
        default_path = os.path.join(self.output_dir, "merged_output.mp4")
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            tr("export_video"),
            default_path,
            "Video Files (*.mp4)"
        )
        
        if not save_path:
            return
        
        # Start export
        self.start_export(save_path)
    
    def start_export(self, save_path: str):
        # Disable controls
        self.export_btn.setEnabled(False)
        self.add_videos_btn.setEnabled(False)
        self.remove_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)
        
        # Show progress
        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_label.setText(tr("processing"))
        
        # Create merger
        self.merger = VideoMerger(
            rows=self.rows_spin.value(),
            cols=self.cols_spin.value(),
            cell_width=self.cell_width_spin.value(),
            cell_height=self.cell_height_spin.value(),
            spacing=self.spacing_spin.value(),
            fps=int(self.fps_combo.currentText())
        )
        
        # Start worker
        self.worker = MergeWorker(self.merger, self.video_paths, save_path)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()
        
        # Change cancel button
        self.cancel_btn.setText(tr("cancel"))
        self.cancel_btn.clicked.disconnect()
        self.cancel_btn.clicked.connect(self.cancel_export)
    
    def on_progress(self, progress: int):
        self.progress_bar.setValue(progress)
    
    def on_finished(self, success: bool, error: str):
        self.progress_bar.setVisible(False)
        
        # Re-enable controls
        self.export_btn.setEnabled(True)
        self.add_videos_btn.setEnabled(True)
        self.remove_btn.setEnabled(True)
        self.clear_btn.setEnabled(True)
        
        # Reset cancel button
        self.cancel_btn.clicked.disconnect()
        self.cancel_btn.clicked.connect(self.reject)
        self.cancel_btn.setText(tr("close"))
        
        if success:
            QMessageBox.information(self, tr("success"), tr("export_success"))
            self.progress_label.setText(tr("export_success"))
        else:
            QMessageBox.warning(self, tr("error"), f"{tr('export_failed')}\\n{error[-500:]}")
            self.progress_label.setText(tr("export_failed"))
    
    def cancel_export(self):
        if self.merger:
            self.merger.cancel()
        self.progress_label.setText(tr("cancelling"))
    
    def select_output_dir(self):
        """Select output directory."""
        dir_path = QFileDialog.getExistingDirectory(
            self,
            tr("select_output_directory"),
            self.output_dir if self.output_dir else ""
        )
        
        if dir_path:
            self.output_dir = dir_path
            self.output_label.setText(dir_path)
            self.output_label.setStyleSheet("color: #ddd;")
    
    def dragEnterEvent(self, event):
        """Handle drag enter event."""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
    
    def dropEvent(self, event):
        """Handle drop event."""
        files = []
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            # Check if it's a video file
            if file_path.lower().endswith(('.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', '.webm')):
                files.append(file_path)
        
        if files:
            for file in files:
                if file not in self.video_paths:
                    self.video_paths.append(file)
                    item = QListWidgetItem(os.path.basename(file))
                    item.setToolTip(file)
                    self.video_list.addItem(item)
            
            # Set default output directory if not set
            if not self.output_dir:
                self.output_dir = os.path.dirname(files[0])
                self.output_label.setText(self.output_dir)
                self.output_label.setStyleSheet("color: #ddd;")
            
            self.update_preview()
            event.acceptProposedAction()

