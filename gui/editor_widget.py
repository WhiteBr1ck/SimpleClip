import os
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QFileDialog, QLabel, QSlider, QMessageBox, QStyle, 
                             QFrame, QLineEdit, QApplication, QSizePolicy, QTimeEdit)
from PyQt6.QtCore import Qt, QUrl, QTimer, QTime
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget

from core.ffmpeg_handler import get_video_info, cut_video, FFmpegProcess
from core.translations import tr
from core.settings import settings
from gui.progress_dialog import ProgressDialog
from gui.custom_widgets import MarkedSlider

class VideoEditorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.video_path = None
        self.duration = 0
        self.start_time = 0
        self.end_time = 0
        self.start_time = 0
        self.end_time = 0
        self.was_playing_before_seek = False
        self.show_remaining = False
        
        # For async export
        self.ffmpeg_process = None
        self.progress_dialog = None
        self.progress_timer = None
        
        # Enable Drag & Drop
        self.setAcceptDrops(True)
        
        self.init_ui()
        self.init_player()
        
    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(20)
        
        # Header
        header_layout = QHBoxLayout()
        title_info = QVBoxLayout()
        title_info.setSpacing(5)
        self.title_label = QLabel(tr("lossless_cut"))
        self.title_label.setObjectName("HeaderLabel")
        self.title_label.setWordWrap(True)
        self.title_label.setMinimumWidth(200)
        self.subtitle_label = QLabel(tr("drag_drop"))
        self.subtitle_label.setObjectName("SubHeaderLabel")
        title_info.addWidget(self.title_label)
        title_info.addWidget(self.subtitle_label)
        header_layout.addLayout(title_info, stretch=1)
        
        header_layout.addStretch()
        
        self.open_btn = QPushButton(tr("open_file"))
        self.open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_btn.clicked.connect(self.open_file)
        header_layout.addWidget(self.open_btn)
        
        self.close_btn = QPushButton(tr("close_video"))
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(self.close_video)
        header_layout.addWidget(self.close_btn)
        
        main_layout.addLayout(header_layout)
        
        # Video Area
        video_container = QFrame()
        video_container.setStyleSheet("background-color: #000; border-radius: 8px; border: 1px solid #333;")
        video_layout = QVBoxLayout(video_container)
        video_layout.setContentsMargins(0, 0, 0, 0)
        
        self.video_widget = QVideoWidget()
        video_layout.addWidget(self.video_widget)
        
        main_layout.addWidget(video_container, stretch=1)
        
        # Controls Area
        controls_container = QWidget()
        controls_layout = QVBoxLayout(controls_container)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(15)
        
        # Timeline
        timeline_layout = QHBoxLayout()
        timeline_layout.setSpacing(15)
        timeline_layout.setContentsMargins(0, 10, 0, 10)
        
        self.current_time_label = QLabel("00:00:00")
        self.current_time_label.setFixedWidth(80)
        self.current_time_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.current_time_label.setStyleSheet("font-weight: bold; color: #1F2937;")
        timeline_layout.addWidget(self.current_time_label)
        
        self.seek_slider = MarkedSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.seek_slider.sliderMoved.connect(self.set_position)
        self.seek_slider.sliderPressed.connect(self.slider_clicked)
        self.seek_slider.sliderReleased.connect(self.slider_released)
        timeline_layout.addWidget(self.seek_slider)
        
        self.total_time_btn = QPushButton("00:00:00")
        self.total_time_btn.setFlat(True)
        self.total_time_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.total_time_btn.setFixedWidth(90)
        self.total_time_btn.clicked.connect(self.toggle_time_mode)
        self.total_time_btn.setStyleSheet("QPushButton { border: none; background: transparent; text-align: right; font-weight: bold; padding-right: 5px; } QPushButton:hover { color: #2563EB; }")
        timeline_layout.addWidget(self.total_time_btn)
        
        controls_layout.addLayout(timeline_layout)
        
        # Jump to time input - REMOVED as per user request
        # jump_layout = QHBoxLayout()
        # jump_layout.addStretch()
        # jump_label = QLabel("Jump to:")
        # jump_layout.addWidget(jump_label)
        
        # self.time_input = QTimeEdit()
        # ...
        # jump_layout.addWidget(self.jump_btn)
        
        # controls_layout.addLayout(jump_layout)
        
        # Action Bar
        action_bar = QHBoxLayout()
        action_bar.setSpacing(10)
        
        # Playback
        self.play_btn = QPushButton(tr("play"))
        self.play_btn.setMinimumWidth(80)
        self.play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_btn.clicked.connect(self.toggle_play)
        # self.play_btn.setEnabled(False) # Keep enabled for better UX
        action_bar.addWidget(self.play_btn)
        
        action_bar.addStretch()
        
        # Inputs
        self.start_label = QLabel(tr("start_time"))
        action_bar.addWidget(self.start_label)
        
        self.start_input = self.create_time_input()
        self.start_input.timeChanged.connect(self.on_start_input_changed)
        action_bar.addWidget(self.start_input)
        
        self.btn_set_start = QPushButton(tr("set_start"))
        self.btn_set_start.setMinimumWidth(40)
        self.btn_set_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_set_start.clicked.connect(self.set_start_point)
        action_bar.addWidget(self.btn_set_start)
        
        action_bar.addSpacing(15)
        
        self.end_label = QLabel(tr("end_time"))
        action_bar.addWidget(self.end_label)
        
        self.end_input = self.create_time_input()
        self.end_input.timeChanged.connect(self.on_end_input_changed)
        action_bar.addWidget(self.end_input)
        
        self.btn_set_end = QPushButton(tr("set_end"))
        self.btn_set_end.setMinimumWidth(40)
        self.btn_set_end.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_set_end.clicked.connect(self.set_end_point)
        action_bar.addWidget(self.btn_set_end)
        
        action_bar.addSpacing(30)
        
        # Export
        self.export_btn = QPushButton(tr("export_clip"))
        self.export_btn.setObjectName("PrimaryBtn")
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.setMinimumWidth(120)
        self.export_btn.clicked.connect(self.export_clip)
        # self.export_btn.setEnabled(False) # Keep enabled
        action_bar.addWidget(self.export_btn)
        
        controls_layout.addLayout(action_bar)
        main_layout.addWidget(controls_container)
        
        # Status
        self.status_label = QLabel(tr("ready"))
        self.status_label.setStyleSheet("color: #666; font-size: 12px;")
        main_layout.addWidget(self.status_label)

    def update_ui_text(self):
        self.title_label.setText(tr("lossless_cut"))
        self.subtitle_label.setText(tr("drag_drop"))
        self.open_btn.setText(tr("open_file"))
        self.play_btn.setText(tr("pause") if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState else tr("play"))
        self.start_label.setText(tr("start_time"))
        self.end_label.setText(tr("end_time"))
        self.btn_set_start.setText(tr("set_start"))
        self.btn_set_end.setText(tr("set_end"))
        self.btn_set_end.setText(tr("set_end"))
        self.export_btn.setText(tr("export_clip"))
        self.status_label.setText(tr("ready"))
        self.close_btn.setText(tr("close_video"))
        # self.jump_btn.setText(tr("jump")) # Removed
        
        # Update time labels
        if self.duration > 0:
            self.update_time_labels(self.player.position())
            
        # Shortcuts
        self.setup_shortcuts()
        
        # Set FocusPolicy to NoFocus for buttons
        for btn in self.findChildren(QPushButton):
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.seek_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            
    def setup_shortcuts(self):
        # Space -> Play/Pause
        self.shortcut_space = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        self.shortcut_space.setContext(Qt.ShortcutContext.WindowShortcut)
        self.shortcut_space.activated.connect(self.toggle_play)
        
        # Left -> Seek Backward (approx 1 frame or small step)
        self.shortcut_left = QShortcut(QKeySequence(Qt.Key.Key_Left), self)
        self.shortcut_left.setContext(Qt.ShortcutContext.WindowShortcut)
        self.shortcut_left.activated.connect(self.seek_backward)
        
        # Right -> Seek Forward
        self.shortcut_right = QShortcut(QKeySequence(Qt.Key.Key_Right), self)
        self.shortcut_right.setContext(Qt.ShortcutContext.WindowShortcut)
        self.shortcut_right.activated.connect(self.seek_forward)
        
    def seek_backward(self):
        if not self.video_path: return
        self.player.pause()
        pos = self.player.position()
        # Assume ~30fps -> 33ms, or just use 40ms as a safe step
        step = 40
        self.player.setPosition(max(0, pos - step))
        
    def seek_forward(self):
        if not self.video_path: return
        self.player.pause()
        pos = self.player.position()
        step = 40
        self.player.setPosition(min(self.duration, pos + step))

    def create_time_input(self):
        te = QTimeEdit()
        te.setDisplayFormat("HH:mm:ss")
        te.setTime(QTime(0, 0, 0))
        te.setFixedWidth(140) # Increased width from 110 to 140
        te.setButtonSymbols(QTimeEdit.ButtonSymbols.UpDownArrows)
        # te.setEnabled(False) # Keep enabled
        return te

    def init_player(self):
        self.player = QMediaPlayer()
        self.player.setVideoOutput(self.video_widget)
        self.player.positionChanged.connect(self.position_changed)
        self.player.durationChanged.connect(self.duration_changed)
        self.player.playbackStateChanged.connect(self.media_state_changed)
        self.player.errorOccurred.connect(self.handle_errors)

    def handle_errors(self):
        self.play_btn.setEnabled(False)
        err_msg = self.player.errorString()
        self.status_label.setText(f"Error: {err_msg}")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        files = [u.toLocalFile() for u in event.mimeData().urls()]
        if files:
            self.load_video(files[0])

    def open_file(self):
        file_name, _ = QFileDialog.getOpenFileName(self, tr("open_file"), "", "Video Files (*.mp4 *.mkv *.avi *.mov)")
        if file_name:
            self.load_video(file_name)

    def load_video(self, file_path):
        self.video_path = file_path
        self.player.setSource(QUrl.fromLocalFile(file_path))
        self.play_btn.setEnabled(True)
        
        filename = os.path.basename(file_path)
        self.title_label.setText(filename)
        
        # Get info for subtitle
        info = get_video_info(file_path)
        if info:
            w, h = info.get('width', 0), info.get('height', 0)
            dur = info.get('duration', 0)
            self.subtitle_label.setText(f"{w}x{h} • {self.format_time(int(dur*1000))}")
        else:
            self.subtitle_label.setText(file_path)
            
        self.player.play()
        self.status_label.setText(tr("video_loaded"))
        
        self.player.play()
        self.status_label.setText(tr("video_loaded"))
        
        # self.time_input.setEnabled(True) # Removed time_input
        # self.jump_btn.setEnabled(True) # Removed jump_btn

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
        self.end_time = duration 
        self.update_time_labels(self.player.position())
        self.update_inputs_text()
        self.update_slider_marks()
        
    def set_position(self, position):
        self.player.setPosition(position)
        self.update_time_labels(position)
        
    def slider_clicked(self):
        """Handle slider click - pause video and seek to clicked position"""
        self.was_playing_before_seek = (self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState)
        self.player.pause()
        # Set position to where user clicked
        self.player.setPosition(self.seek_slider.value())
        
    def slider_released(self):
        if self.was_playing_before_seek:
            self.player.play()

    def format_time(self, ms):
        seconds = (ms // 1000) % 60
        minutes = (ms // 60000) % 60
        hours = (ms // 3600000)
    def format_time(self, ms):
        seconds = (ms // 1000) % 60
        minutes = (ms // 60000) % 60
        hours = (ms // 3600000)
        return f"{hours:02}:{minutes:02}:{seconds:02}"
        
    def update_time_labels(self, position):
        self.current_time_label.setText(self.format_time(position))
        
        if self.duration > 0:
            if self.show_remaining:
                rem_ms = self.duration - position
                self.total_time_btn.setText(f"-{self.format_time(rem_ms)}")
            else:
                self.total_time_btn.setText(self.format_time(self.duration))
                
    def toggle_time_mode(self):
        self.show_remaining = not self.show_remaining
        self.update_time_labels(self.player.position())
        
    def jump_to_time(self):
        try:
            time = self.time_input.time()
            hours = time.hour()
            minutes = time.minute()
            seconds = time.second()
            
            total_ms = (hours * 3600 + minutes * 60 + seconds) * 1000
            
            if 0 <= total_ms <= self.duration:
                self.player.setPosition(total_ms)
            else:
                QMessageBox.warning(self, "Invalid Time", "Time is out of video range")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to jump: {str(e)}")

    def parse_time(self, time_str):
        try:
            parts = list(map(int, time_str.split(':')))
            if len(parts) == 3:
                h, m, s = parts
                return (h * 3600 + m * 60 + s) * 1000
            elif len(parts) == 2:
                m, s = parts
                return (m * 60 + s) * 1000
        except ValueError:
            pass
        return 0
        
    def set_start_point(self):
        self.start_time = self.player.position()
        self.update_inputs_text()
        self.check_export_ready()
        self.status_label.setText(f"{tr('start_time')} {self.format_time(self.start_time)}")
        
    def set_end_point(self):
        self.end_time = self.player.position()
        self.update_inputs_text()
        self.check_export_ready()
        self.status_label.setText(f"{tr('end_time')} {self.format_time(self.end_time)}")
        
    def on_start_input_changed(self):
        time = self.start_input.time()
        ms = (time.hour() * 3600 + time.minute() * 60 + time.second()) * 1000
        self.start_time = ms
        self.check_export_ready()
        
    def on_end_input_changed(self):
        time = self.end_input.time()
        ms = (time.hour() * 3600 + time.minute() * 60 + time.second()) * 1000
        self.end_time = ms
        self.check_export_ready()
        
    def update_slider_marks(self):
        self.seek_slider.set_marks(self.start_time, self.end_time, self.duration)
        
    def close_video(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.video_path = None
        self.duration = 0
        self.start_time = 0
        self.end_time = 0
        self.title_label.setText(tr("lossless_cut"))
        self.subtitle_label.setText(tr("drag_drop"))
        self.seek_slider.setValue(0)
        self.seek_slider.setRange(0, 0)
        self.seek_slider.set_marks(0, 0, 0)
        self.current_time_label.setText("00:00:00")
        self.total_time_btn.setText("00:00:00")
        self.update_inputs_text()
        self.status_label.setText(tr("ready"))
        self.play_btn.setEnabled(True) # Keep enabled or disable? Original code kept it enabled mostly.
        # Actually, let's disable play button if no video
        self.play_btn.setEnabled(False)
        
    def update_inputs_text(self):
        # Convert ms to QTime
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
        
    def check_export_ready(self):
        if self.video_path and self.end_time > self.start_time:
            # self.export_btn.setEnabled(True)
            duration_sec = (self.end_time - self.start_time) / 1000.0
            self.status_label.setText(tr("ready_export").format(duration=f"{duration_sec:.1f}"))
        else:
            # self.export_btn.setEnabled(False)
            self.status_label.setText(tr("invalid_selection"))
            
    def export_clip(self, mode='copy'):
        if not self.video_path:
            return
            
        dir_name = os.path.dirname(self.video_path)
        base_name = os.path.basename(self.video_path)
        name, ext = os.path.splitext(base_name)
        output_path = os.path.join(dir_name, f"{name}_cut{ext}")
        
        # Determine output path based on settings
        save_source = settings.get("editor_save_source")
        use_default = settings.get("editor_use_default")
        default_path = settings.get("editor_default_path")
        
        final_save_path = None
        
        if save_source:
             final_save_path = output_path # output_path is already set to source dir above
        elif use_default and default_path and os.path.isdir(default_path):
             final_save_path = os.path.join(default_path, f"{name}_cut{ext}")
             
        if final_save_path:
            # Check if file exists, maybe auto-rename or ask? 
            # For simplicity, if it exists, we might want to ask or overwrite. 
            # But standard behavior for "default path" is usually auto-save or overwrite.
            # Let's check existence. If exists, fallback to dialog to be safe.
            if os.path.exists(final_save_path):
                save_path, _ = QFileDialog.getSaveFileName(self, tr("export_clip"), final_save_path, f"Video Files (*{ext})")
            else:
                save_path = final_save_path
        else:
            # Ask user
            save_path, _ = QFileDialog.getSaveFileName(self, tr("export_clip"), output_path, f"Video Files (*{ext})")
            
        if not save_path:
            return
            
        start_sec = self.start_time / 1000.0
        end_sec = self.end_time / 1000.0
        
        # Start async export with progress dialog
        self.start_export_with_progress(save_path, start_sec, end_sec, mode)
        
    def start_export_with_progress(self, save_path, start_sec, end_sec, mode='copy'):
        """Start export with progress dialog"""
        # Create and show progress dialog
        self.progress_dialog = ProgressDialog(self)
        self.progress_dialog.cancelled.connect(self.on_export_cancelled)
        self.progress_dialog.show()
        
        # Disable export button
        self.export_btn.setEnabled(False)
        self.status_label.setText(tr("exporting"))
        
        # Create and start FFmpeg process
        self.ffmpeg_process = FFmpegProcess(
            self.video_path,
            save_path,
            start_sec,
            end_sec,
            mode=mode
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
        
        # Save the output path before cleanup
        finished_save_path = self.ffmpeg_process.output_path
        
        # Update progress to 100% and show it briefly
        if self.progress_dialog:
            self.progress_dialog.set_progress(100)
            QApplication.processEvents()
            # Wait a moment so user can see 100%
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
        self.status_label.setText(tr("ready"))
        
        if success:
            self.status_label.setText(tr("export_success"))
            QMessageBox.information(self, "Success", f"{tr('export_success')}")
        else:
            self.status_label.setText(tr("export_failed"))
            
            # Offer retry options
            msg_box = QMessageBox(self)
            msg_box.setWindowTitle(tr("export_failed"))
            msg_box.setText(tr("export_error_retry").format(error=error_msg[-500:] if error_msg else "Unknown error"))
            msg_box.setIcon(QMessageBox.Icon.Warning)
            
            btn_transcode = msg_box.addButton(tr("try_transcode"), QMessageBox.ButtonRole.ActionRole)
            btn_remove = msg_box.addButton(tr("remove_audio"), QMessageBox.ButtonRole.ActionRole)
            btn_cancel = msg_box.addButton(QMessageBox.StandardButton.Cancel)
            
            msg_box.exec()
            
            clicked_button = msg_box.clickedButton()
            
            if clicked_button == btn_transcode:
                self.start_export_with_progress(finished_save_path, self.start_time / 1000.0, self.end_time / 1000.0, mode='transcode')
            elif clicked_button == btn_remove:
                self.start_export_with_progress(finished_save_path, self.start_time / 1000.0, self.end_time / 1000.0, mode='no_audio')
                    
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
        self.status_label.setText(tr("export_cancelled"))

