import os
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QFileDialog, QLabel, QMessageBox, QFrame, QStackedLayout, QApplication, QSlider,
                             QGraphicsView, QGraphicsScene, QTimeEdit, QCheckBox, QComboBox, QStyleOptionSlider, QStyle)
from PyQt6.QtCore import Qt, QUrl, QTimer, QSizeF, QTime, QRect
from PyQt6.QtGui import QPainter
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem

from core.translations import tr
from core.settings import settings
from core.ffmpeg_handler import get_video_info, generate_masking_filter, FFmpegProcess
from gui.crop_overlay import CropOverlay
from gui.progress_dialog import ProgressDialog
from gui.custom_widgets import MarkedSlider
from gui.batch_crop_dialog import BatchCropDialog



class VideoCropWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.video_path = None
        self.video_info = None
        self.duration = 0
        self.start_time = 0
        self.end_time = 0
        self.was_playing_before_seek = False
        self.show_remaining_time = False
        
        # Enable Drag & Drop
        self.setAcceptDrops(True)
        
        # For async export
        self.ffmpeg_process = None
        self.progress_dialog = None
        self.progress_timer = None
        
        self.init_ui()
        self.init_player()
        
    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(20)
        
        # Header
        header_layout = QHBoxLayout()
        self.title_label = QLabel(tr("video_crop"))
        self.title_label.setObjectName("HeaderLabel")
        header_layout = QHBoxLayout()
        self.title_label = QLabel(tr("video_crop"))
        self.title_label.setObjectName("HeaderLabel")
        self.title_label.setWordWrap(True) # Allow wrapping
        self.title_label.setMinimumWidth(200) # Ensure it has some width to wrap
        header_layout.addWidget(self.title_label, stretch=1) # Give it space
        # header_layout.addStretch() # Removed stretch to let label expand
        
        self.open_btn = QPushButton(tr("open_file"))
        self.open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_btn.clicked.connect(self.open_file)
        header_layout.addWidget(self.open_btn)
        
        main_layout.addLayout(header_layout)
        
        # Video Area with GraphicsView
        video_container = QFrame()
        video_container.setStyleSheet("background-color: #000; border-radius: 8px; border: 1px solid #333;")
        video_container.setMinimumHeight(400)
        video_layout = QVBoxLayout(video_container)
        video_layout.setContentsMargins(0, 0, 0, 0)
        
        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene)
        self.view.setStyleSheet("background: black; border: none;")
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        self.video_item = QGraphicsVideoItem()
        self.video_item.nativeSizeChanged.connect(self.video_native_size_changed)
        self.scene.addItem(self.video_item)
        
        self.crop_overlay = CropOverlay()
        self.crop_proxy = self.scene.addWidget(self.crop_overlay)
        self.crop_proxy.setZValue(1) # Ensure on top of video
        self.crop_proxy.setVisible(False) # Hide until video loaded
        
        video_layout.addWidget(self.view)
        
        main_layout.addWidget(video_container, stretch=1)
        
        # Playback Controls (Timeline)
        timeline_layout = QHBoxLayout()
        
        self.current_time_label = QLabel("00:00:00")
        timeline_layout.addWidget(self.current_time_label)
        
        self.seek_slider = MarkedSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.seek_slider.sliderMoved.connect(self.set_position)
        self.seek_slider.sliderPressed.connect(self.slider_clicked)
        self.seek_slider.sliderReleased.connect(self.slider_released)
        timeline_layout.addWidget(self.seek_slider)
        
        self.total_time_label = QLabel("00:00:00")
        self.total_time_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.total_time_label.mousePressEvent = self.toggle_time_display
        timeline_layout.addWidget(self.total_time_label)
        
        main_layout.addLayout(timeline_layout)
        
        # Row 1: Playback & View Controls
        row1_layout = QHBoxLayout()
        
        self.play_btn = QPushButton(tr("play"))
        self.play_btn.setMinimumWidth(80)
        self.play_btn.clicked.connect(self.toggle_play)
        row1_layout.addWidget(self.play_btn)
        
        row1_layout.addSpacing(20)
        
        row1_layout.addWidget(QLabel(tr("presets") + ":"))
        
        btn_16_9 = QPushButton("16:9")
        btn_16_9.clicked.connect(lambda: self.crop_overlay.apply_aspect_ratio(16/9))
        row1_layout.addWidget(btn_16_9)
        
        btn_4_3 = QPushButton("4:3")
        btn_4_3.clicked.connect(lambda: self.crop_overlay.apply_aspect_ratio(4/3))
        row1_layout.addWidget(btn_4_3)
        
        btn_1_1 = QPushButton("1:1")
        btn_1_1.clicked.connect(lambda: self.crop_overlay.apply_aspect_ratio(1/1))
        row1_layout.addWidget(btn_1_1)
        
        btn_full = QPushButton(tr("full_screen"))
        btn_full.clicked.connect(self.crop_overlay.set_full_screen_box)
        row1_layout.addWidget(btn_full)
        
        row1_layout.addSpacing(20)
        
        self.snap_cb = QCheckBox(tr("snap_alignment"))
        self.snap_cb.setChecked(True)
        self.snap_cb.stateChanged.connect(self.on_snap_changed)
        row1_layout.addWidget(self.snap_cb)
        
        row1_layout.addStretch()
        
        self.close_btn = QPushButton(tr("close_video"))
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(self.close_video)
        row1_layout.addWidget(self.close_btn)
        
        main_layout.addLayout(row1_layout)
        
        # Row 2: Trimming & Actions
        row2_layout = QHBoxLayout()
        
        # Trim Controls
        self.start_input = self.create_time_input()
        self.start_input.timeChanged.connect(self.on_start_input_changed)
        row2_layout.addWidget(QLabel(tr("start_time")))
        row2_layout.addWidget(self.start_input)
        
        self.btn_set_start = QPushButton(tr("set_start"))
        self.btn_set_start.setMinimumWidth(60)
        self.btn_set_start.clicked.connect(self.set_start_point)
        row2_layout.addWidget(self.btn_set_start)
        
        row2_layout.addSpacing(15)
        
        self.end_input = self.create_time_input()
        self.end_input.timeChanged.connect(self.on_end_input_changed)
        row2_layout.addWidget(QLabel(tr("end_time")))
        row2_layout.addWidget(self.end_input)
        
        self.btn_set_end = QPushButton(tr("set_end"))
        self.btn_set_end.setMinimumWidth(60)
        self.btn_set_end.clicked.connect(self.set_end_point)
        row2_layout.addWidget(self.btn_set_end)
        
        row2_layout.addSpacing(30)
        
        self.clear_btn = QPushButton(tr("clear_all"))
        self.clear_btn.clicked.connect(self.crop_overlay.clear_all)
        row2_layout.addWidget(self.clear_btn)
        
        self.remove_btn = QPushButton(tr("remove_selected"))
        self.remove_btn.clicked.connect(self.crop_overlay.remove_selected)
        row2_layout.addWidget(self.remove_btn)
        
        row2_layout.addStretch()
        
        self.batch_btn = QPushButton(tr("batch_crop"))
        self.batch_btn.clicked.connect(self.open_batch_dialog)
        row2_layout.addWidget(self.batch_btn)
        
        self.export_btn = QPushButton(tr("export_crop"))
        self.export_btn.setObjectName("PrimaryBtn")
        self.export_btn.clicked.connect(self.export_video)
        row2_layout.addWidget(self.export_btn)
        
        main_layout.addLayout(row2_layout)
        
        # GPU Settings (Moved from Global)
        gpu_layout = QHBoxLayout()
        gpu_layout.addWidget(QLabel(tr("hardware_acceleration") + ":"))
        
        self.gpu_combo = QComboBox()
        self.gpu_combo.addItem(tr("cpu_default"), "CPU")
        self.gpu_combo.addItem(tr("nvidia_nvenc"), "NVIDIA")
        self.gpu_combo.addItem(tr("intel_qsv"), "Intel")
        self.gpu_combo.addItem(tr("amd_amf"), "AMD")
        
        # Set current selection
        current_gpu = settings.get("gpu_encoder")
        index = self.gpu_combo.findData(current_gpu)
        if index >= 0:
            self.gpu_combo.setCurrentIndex(index)
            
        self.gpu_combo.currentIndexChanged.connect(self.on_gpu_changed)
        gpu_layout.addWidget(self.gpu_combo)
        gpu_layout.addStretch()
        
        main_layout.addLayout(gpu_layout)
        
    def init_player(self):
        self.player = QMediaPlayer()
        self.player.setVideoOutput(self.video_item)
        self.player.positionChanged.connect(self.position_changed)
        self.player.durationChanged.connect(self.duration_changed)
        self.player.playbackStateChanged.connect(self.media_state_changed)
        self.player.errorOccurred.connect(self.handle_errors)
        
    def video_native_size_changed(self, size):
        self.video_item.setSize(size)
        self.crop_overlay.resize(int(size.width()), int(size.height()))
        # Position overlay at the same location as video_item
        self.crop_proxy.setPos(self.video_item.pos())
        self.crop_proxy.setVisible(True)
        self.view.fitInView(self.video_item, Qt.AspectRatioMode.KeepAspectRatio)
        
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.video_item.size().isValid():
            self.view.fitInView(self.video_item, Qt.AspectRatioMode.KeepAspectRatio)
        
    def handle_errors(self):
        err_msg = self.player.errorString()
        QMessageBox.warning(self, "Error", f"Playback Error: {err_msg}")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        files = [u.toLocalFile() for u in event.mimeData().urls()]
        if files:
            self.load_video(files[0])
            
    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()
            
    def media_state_changed(self, state):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.play_btn.setText(tr("pause"))
        else:
            self.play_btn.setText(tr("play"))
            
    def position_changed(self, position):
        if not self.seek_slider.isSliderDown():
            self.seek_slider.setValue(position)
        self.update_time_labels(position)
        
    def duration_changed(self, duration):
        self.seek_slider.setRange(0, duration)
        self.duration = duration
        
        # Set end time to duration by default
        self.end_time = duration
        self.update_inputs_text()
        self.update_slider_marks()
        
        self.update_time_labels(self.player.position())
        
    def set_position(self, position):
        self.player.setPosition(position)
        self.update_time_labels(position)
        
    def slider_clicked(self):
        self.was_playing_before_seek = (self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState)
        self.player.pause()
        self.player.setPosition(self.seek_slider.value())
        
    def slider_released(self):
        if self.was_playing_before_seek:
            self.player.play()
            
    def format_time(self, ms):
        seconds = (ms // 1000) % 60
        minutes = (ms // 60000) % 60
        hours = (ms // 3600000)
        return f"{hours:02}:{minutes:02}:{seconds:02}"
        
    def update_time_labels(self, position):
        self.current_time_label.setText(self.format_time(position))
        
        if self.show_remaining_time:
            remaining = max(0, self.duration - position)
            self.total_time_label.setText("-" + self.format_time(remaining))
        else:
            self.total_time_label.setText(self.format_time(self.duration))
            
    def toggle_time_display(self, event):
        self.show_remaining_time = not self.show_remaining_time
        self.update_time_labels(self.player.position())
        
    def close_video(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.video_path = None
        self.video_info = None
        self.title_label.setText(tr("video_crop"))
        self.crop_proxy.setVisible(False)
        # Don't clear crop boxes - user may want to reuse them
        # self.crop_overlay.clear_all()
        self.seek_slider.setValue(0)
        self.seek_slider.setRange(0, 0)
        self.current_time_label.setText("00:00:00")
        self.total_time_label.setText("00:00:00")
        self.start_time = 0
        self.end_time = 0
        self.update_inputs_text()
        self.seek_slider.set_marks(0, 0, 0)
        
    def open_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            tr("open_file"),
            "",
            "Video Files (*.mp4 *.mkv *.avi *.mov *.flv *.wmv *.webm)"
        )
        
        if file_path:
            self.load_video(file_path)
            
    def load_video(self, file_path):
        self.video_path = file_path
        self.player.setSource(QUrl.fromLocalFile(file_path))
        self.player.play()
        
        # Get video info
        self.video_info = get_video_info(file_path)
        if self.video_info:
            filename = os.path.basename(file_path)
            w = self.video_info.get('width', 0)
            h = self.video_info.get('height', 0)
            self.title_label.setText(f"{filename} ({w}x{h})")
            
    def create_time_input(self):
        te = QTimeEdit()
        te.setDisplayFormat("HH:mm:ss")
        te.setTime(QTime(0, 0, 0))
        te.setFixedWidth(120)
        te.setButtonSymbols(QTimeEdit.ButtonSymbols.UpDownArrows)
        return te
        
    def set_start_point(self):
        self.start_time = self.player.position()
        self.update_inputs_text()
        
    def set_end_point(self):
        self.end_time = self.player.position()
        self.update_inputs_text()
        
    def on_start_input_changed(self):
        time = self.start_input.time()
        ms = (time.hour() * 3600 + time.minute() * 60 + time.second()) * 1000
        self.start_time = ms
        self.update_slider_marks()
        
    def on_end_input_changed(self):
        time = self.end_input.time()
        ms = (time.hour() * 3600 + time.minute() * 60 + time.second()) * 1000
        self.end_time = ms
        self.update_slider_marks()
        
    def update_slider_marks(self):
        self.seek_slider.set_marks(self.start_time, self.end_time, self.duration)
        

    def on_snap_changed(self, state):
        self.crop_overlay.set_snapping_enabled(state == Qt.CheckState.Checked.value)
        
    def on_gpu_changed(self, index):
        data = self.gpu_combo.currentData()
        settings.set("gpu_encoder", data)
        
    def update_inputs_text(self):
        def ms_to_qtime(ms):
            s = (ms // 1000) % 60
            m = (ms // 60000) % 60
            h = (ms // 3600000)
            return QTime(h, m, s)
            
        self.start_input.blockSignals(True)
        self.start_input.setTime(ms_to_qtime(self.start_time))
        self.start_input.blockSignals(False)
        
        self.end_input.blockSignals(True)
        self.end_input.setTime(ms_to_qtime(self.end_time))
        self.end_input.blockSignals(False)
        
        self.update_slider_marks()
        
    def export_video(self):
        if not self.video_path or not self.video_info:
            return
            
        boxes = self.crop_overlay.get_boxes()
        if not boxes:
            QMessageBox.warning(self, tr("warning"), tr("no_crop_boxes"))
            return
            
        # Convert normalized boxes to pixel boxes
        vw = self.video_info['width']
        vh = self.video_info['height']
        
        pixel_boxes = []
        for box in boxes:
            x = int(box.x() * vw)
            y = int(box.y() * vh)
            w = int(box.width() * vw)
            h = int(box.height() * vh)
            
            # Ensure valid dimensions
            if w > 0 and h > 0:
                pixel_boxes.append((x, y, w, h))
                
        if not pixel_boxes:
            return
            
        # Generate filter
        filter_str = generate_masking_filter(vw, vh, pixel_boxes)
        
        # Determine output path
        dir_name = os.path.dirname(self.video_path)
        base_name = os.path.basename(self.video_path)
        name, ext = os.path.splitext(base_name)
        output_path = os.path.join(dir_name, f"{name}_crop{ext}")
        
        # Use settings logic (reuse editor settings or add new ones? 
        # For now, let's reuse editor settings or just prompt, 
        # but user asked for modular settings. 
        # I didn't add crop specific settings yet. 
        # I'll default to prompt for now to be safe, or use editor settings as fallback.)
        # Actually, let's just prompt for now as it wasn't explicitly requested to have settings for Crop module.
        
        save_path, _ = QFileDialog.getSaveFileName(self, tr("export_crop"), output_path, f"Video Files (*{ext})")
        
        if not save_path:
            return
            
        # Start export
        self.start_export_with_progress(save_path, filter_str)
        
    def start_export_with_progress(self, save_path, filter_str):
        """Start export with progress dialog"""
        # Create and show progress dialog
        self.progress_dialog = ProgressDialog(self)
        self.progress_dialog.cancelled.connect(self.on_export_cancelled)
        self.progress_dialog.show()
        
        # Disable export button
        self.export_btn.setEnabled(False)
        
        # Create and start FFmpeg process
        # Use start/end times if valid
        start_sec = self.start_time / 1000.0
        end_sec = self.end_time / 1000.0
        
        if end_sec <= start_sec:
            end_sec = self.video_info['duration']
            
        self.ffmpeg_process = FFmpegProcess(
            self.video_path,
            save_path,
            start_time=start_sec,
            end_time=end_sec,
            filter_complex=filter_str
        )
        self.ffmpeg_process.start()
        
        # Start timer to check progress
        self.progress_timer = QTimer()
        self.progress_timer.timeout.connect(self.check_export_progress)
        self.progress_timer.start(100)  # Check every 100ms
        
    def check_export_progress(self):
        """Called periodically to check export progress"""
        if not self.ffmpeg_process:
            return
            
        # Update progress
        progress = self.ffmpeg_process.get_progress()
        if progress is not None and self.progress_dialog:
            self.progress_dialog.set_progress(progress)
            
        # Check if finished
        if not self.ffmpeg_process.is_running():
            self.progress_timer.stop()
            self.on_export_finished()
            
    def on_export_finished(self):
        """Handle export completion"""
        if not self.ffmpeg_process:
            return
            
        success, error_msg = self.ffmpeg_process.wait()
        
        # Update progress to 100% and show it briefly
        if self.progress_dialog:
            self.progress_dialog.set_progress(100)
            QApplication.processEvents()
            import time
            time.sleep(0.3)
        
        # Clean up
        if self.progress_dialog:
            self.progress_dialog.close()
            self.progress_dialog = None
        self.ffmpeg_process = None
        self.progress_timer = None
        
        # Re-enable export button
        self.export_btn.setEnabled(True)
        
        if success:
            QMessageBox.information(self, "Success", tr("export_success"))
        else:
            QMessageBox.warning(self, tr("export_failed"), f"Error:\n{error_msg[-500:] if error_msg else 'Unknown'}")
            
    def on_export_cancelled(self):
        """Handle user cancelling export"""
        if self.ffmpeg_process:
            self.ffmpeg_process.cancel()
            
        if self.progress_timer:
            self.progress_timer.stop()
            
        # Clean up
        if self.progress_dialog:
            self.progress_dialog.close()
            self.progress_dialog = None
        self.ffmpeg_process = None
        self.progress_timer = None
        
        # Re-enable export button
        self.export_btn.setEnabled(True)
        
    def open_batch_dialog(self):
        """Open batch crop processing dialog."""
        boxes = self.crop_overlay.get_boxes()
        if not boxes:
            QMessageBox.warning(self, tr("warning"), tr("no_crop_boxes"))
            return
        
        dialog = BatchCropDialog(boxes, self.video_path, self)
        dialog.exec()
        
    def update_ui_text(self):
        self.title_label.setText(tr("video_crop"))
        self.open_btn.setText(tr("open_file"))
        self.play_btn.setText(tr("pause") if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState else tr("play"))
        self.clear_btn.setText(tr("clear_all"))
        self.remove_btn.setText(tr("remove_selected"))
        self.export_btn.setText(tr("export_crop"))
        self.btn_set_start.setText(tr("set_start"))
        self.btn_set_end.setText(tr("set_end"))
        self.close_btn.setText(tr("close_video"))
        self.snap_cb.setText(tr("snap_alignment"))
        
        # Update GPU combo
        self.gpu_combo.setItemText(0, tr("cpu_default"))
        self.gpu_combo.setItemText(1, tr("nvidia_nvenc"))
        self.gpu_combo.setItemText(2, tr("intel_qsv"))
        self.gpu_combo.setItemText(3, tr("amd_amf"))
