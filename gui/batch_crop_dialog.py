import os
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QLabel, QListWidget, QFileDialog, QProgressBar,
                             QMessageBox, QListWidgetItem, QCheckBox)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QRectF
from typing import List

from core.translations import tr
from core.batch_processor import BatchCropProcessor


class BatchProcessWorker(QThread):
    """Worker thread for batch processing videos."""
    
    progress = pyqtSignal(int, int, str)  # current, total, message
    finished = pyqtSignal(bool, str)  # success, error_message
    
    def __init__(self, processor: BatchCropProcessor, video_paths: List[str], output_dir: str):
        super().__init__()
        self.processor = processor
        self.video_paths = video_paths
        self.output_dir = output_dir
    
    def run(self):
        success, error = self.processor.process_videos(
            self.video_paths,
            self.output_dir,
            progress_callback=self.progress.emit
        )
        self.finished.emit(success, error)


class BatchCropDialog(QDialog):
    """Dialog for batch cropping multiple videos with the same crop boxes."""
    
    def __init__(self, crop_boxes: List[QRectF], current_video_path: str = None, parent=None):
        super().__init__(parent)
        self.crop_boxes = crop_boxes
        self.video_paths = []
        self.output_dir = ""
        self.worker = None
        self.processor = None
        self.current_video_path = current_video_path
        
        self.setWindowTitle(tr("batch_crop"))
        self.setMinimumSize(600, 500)
        self.init_ui()
        
        # Auto-add current video and set default output directory
        if current_video_path and os.path.exists(current_video_path):
            self.video_paths.append(current_video_path)
            item = QListWidgetItem(os.path.basename(current_video_path))
            item.setToolTip(current_video_path)
            self.video_list.addItem(item)
            
            # Set default output directory to source video directory
            self.output_dir = os.path.dirname(current_video_path)
            self.output_label.setText(self.output_dir)
            self.output_label.setStyleSheet("color: #ddd;")
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        # Header
        header_label = QLabel(tr("batch_crop_header"))
        header_label.setObjectName("HeaderLabel")
        layout.addWidget(header_label)
        
        # Crop boxes info
        info_label = QLabel(f"{tr('crop_boxes_count')}: {len(self.crop_boxes)}")
        layout.addWidget(info_label)
        
        # Video list
        list_label = QLabel(tr("select_videos"))
        layout.addWidget(list_label)
        
        self.video_list = QListWidget()
        self.video_list.setMinimumHeight(200)
        layout.addWidget(self.video_list)
        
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
        
        list_btn_layout.addStretch()
        layout.addLayout(list_btn_layout)
        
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
        
        # Open merger checkbox
        self.open_merger_cb = QCheckBox(tr("open_merger_after_completion"))
        self.open_merger_cb.setChecked(True)  # Default to checked
        layout.addWidget(self.open_merger_cb)
        
        # Progress
        self.progress_label = QLabel("")
        layout.addWidget(self.progress_label)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # Bottom buttons
        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch()
        
        self.start_btn = QPushButton(tr("start_processing"))
        self.start_btn.setObjectName("PrimaryBtn")
        self.start_btn.clicked.connect(self.start_processing)
        bottom_layout.addWidget(self.start_btn)
        
        self.cancel_btn = QPushButton(tr("cancel"))
        self.cancel_btn.clicked.connect(self.reject)
        bottom_layout.addWidget(self.cancel_btn)
        
        layout.addLayout(bottom_layout)
    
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
    
    def remove_selected_video(self):
        current_row = self.video_list.currentRow()
        if current_row >= 0:
            self.video_list.takeItem(current_row)
            self.video_paths.pop(current_row)
    
    def clear_videos(self):
        self.video_list.clear()
        self.video_paths.clear()
    
    def select_output_dir(self):
        dir_path = QFileDialog.getExistingDirectory(
            self,
            tr("select_output_directory"),
            ""
        )
        
        if dir_path:
            self.output_dir = dir_path
            self.output_label.setText(dir_path)
            self.output_label.setStyleSheet("color: #ddd;")
    
    def start_processing(self):
        # Validate inputs
        if not self.video_paths:
            QMessageBox.warning(self, tr("warning"), tr("no_videos_selected"))
            return
        
        if not self.output_dir:
            QMessageBox.warning(self, tr("warning"), tr("no_output_directory"))
            return
        
        # Disable controls
        self.start_btn.setEnabled(False)
        self.add_videos_btn.setEnabled(False)
        self.remove_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)
        self.select_output_btn.setEnabled(False)
        
        # Show progress
        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(len(self.video_paths))
        self.progress_bar.setValue(0)
        
        # Start processing
        self.processor = BatchCropProcessor(self.crop_boxes)
        self.worker = BatchProcessWorker(self.processor, self.video_paths, self.output_dir)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()
        
        # Change cancel button to cancel processing
        self.cancel_btn.setText(tr("cancel"))
        self.cancel_btn.clicked.disconnect()
        self.cancel_btn.clicked.connect(self.cancel_processing)
    
    def on_progress(self, current: int, total: int, message: str):
        self.progress_bar.setValue(current)
        self.progress_label.setText(message)
    
    def on_finished(self, success: bool, error: str):
        self.progress_bar.setVisible(False)
        
        # Re-enable controls
        self.start_btn.setEnabled(True)
        self.add_videos_btn.setEnabled(True)
        self.remove_btn.setEnabled(True)
        self.clear_btn.setEnabled(True)
        self.select_output_btn.setEnabled(True)
        
        # Reset cancel button
        self.cancel_btn.clicked.disconnect()
        self.cancel_btn.clicked.connect(self.reject)
        self.cancel_btn.setText(tr("close"))
        
        if success:
            self.progress_label.setText(tr("batch_processing_complete"))
            
            # Check if user wants to open merger
            if self.open_merger_cb.isChecked():
                # Collect all output files
                output_files = self._collect_output_files()
                if output_files:
                    from gui.video_merger_dialog import VideoMergerDialog
                    merger_dialog = VideoMergerDialog(output_files, self)
                    merger_dialog.exec()
            else:
                # Just show success message
                QMessageBox.information(
                    self,
                    tr("success"),
                    tr("batch_processing_complete")
                )
        else:
            QMessageBox.warning(
                self,
                tr("error"),
                f"{tr('batch_processing_failed')}\n{error}"
            )
            self.progress_label.setText(tr("batch_processing_failed"))
    
    def cancel_processing(self):
        if self.processor:
            self.processor.cancel()
        self.progress_label.setText(tr("cancelling"))
    
    def _collect_output_files(self) -> List[str]:
        """Collect all output files from batch processing."""
        output_files = []
        
        for video_path in self.video_paths:
            base_name = os.path.splitext(os.path.basename(video_path))[0]
            ext = os.path.splitext(video_path)[1]
            
            for i in range(1, len(self.crop_boxes) + 1):
                output_name = f"{base_name}_crop{i}{ext}"
                output_path = os.path.join(self.output_dir, output_name)
                
                if os.path.exists(output_path):
                    output_files.append(output_path)
        
        return output_files
