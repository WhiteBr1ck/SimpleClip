import os
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QFileDialog, QLabel, QSlider, QMessageBox, 
                             QLineEdit, QApplication, QTimeEdit)
from PyQt6.QtCore import Qt, QUrl, QTime
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget

from core.ffmpeg_handler import get_video_info, get_frame_rate, extract_frame
from core.translations import tr
from core.settings import settings

class FrameExtractorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.video_path = None
        self.fps = 0
        self.total_frames = 0
        self.current_frame = 0
        self.show_remaining = False
        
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
        title_label = QLabel(tr("frame_extractor"))
        title_label.setObjectName("HeaderLabel")
        header_layout.addWidget(title_label)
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
        
        # Video widget
        self.video_widget = QVideoWidget()
        self.video_widget.setMinimumHeight(400)
        main_layout.addWidget(self.video_widget)
        
        # Play/Pause button
        playback_layout = QHBoxLayout()
        self.play_pause_btn = QPushButton(tr("play"))
        self.play_pause_btn.clicked.connect(self.toggle_play_pause)
        # self.play_pause_btn.setEnabled(False) # Keep enabled
        playback_layout.addWidget(self.play_pause_btn)
        playback_layout.addStretch()
        main_layout.addLayout(playback_layout)
        
        # Frame info display
        info_layout = QHBoxLayout()
        self.frame_info_label = QLabel(tr("frame_info").format(frame=0, time="00:00:00.000"))
        self.frame_info_label.setObjectName("HeaderLabel")
        info_layout.addWidget(self.frame_info_label)
        info_layout.addStretch()
        self.total_frames_label = QLabel(tr("total_frames").format(total=0))
        info_layout.addWidget(self.total_frames_label)
        main_layout.addLayout(info_layout)
        
        # Frame slider with time labels
        slider_layout = QHBoxLayout()
        slider_layout.setSpacing(15)
        slider_layout.setContentsMargins(0, 10, 0, 10)
        
        self.current_time_lbl = QLabel("00:00:00")
        self.current_time_lbl.setFixedWidth(80)
        self.current_time_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.current_time_lbl.setStyleSheet("font-weight: bold; color: #1F2937;")
        slider_layout.addWidget(self.current_time_lbl)
        
        self.frame_slider = QSlider(Qt.Orientation.Horizontal)
        self.frame_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.frame_slider.setMinimum(0)
        self.frame_slider.setMaximum(0)
        self.frame_slider.valueChanged.connect(self.on_slider_changed)
        slider_layout.addWidget(self.frame_slider)
        
        self.total_time_btn = QPushButton("00:00:00")
        self.total_time_btn.setFlat(True)
        self.total_time_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.total_time_btn.setFixedWidth(90)
        self.total_time_btn.clicked.connect(self.toggle_time_mode)
        self.total_time_btn.setStyleSheet("QPushButton { border: none; background: transparent; text-align: right; font-weight: bold; padding-right: 5px; } QPushButton:hover { color: #2563EB; }")
        slider_layout.addWidget(self.total_time_btn)
        
        main_layout.addLayout(slider_layout)
        
        # Navigation controls
        nav_layout = QHBoxLayout()
        
        # Previous frame button
        self.prev_btn = QPushButton(tr("prev_frame"))
        self.prev_btn.clicked.connect(self.prev_frame)
        # self.prev_btn.setEnabled(False) # Keep enabled
        nav_layout.addWidget(self.prev_btn)
        
        # Next frame button
        self.next_btn = QPushButton(tr("next_frame"))
        self.next_btn.clicked.connect(self.next_frame)
        # self.next_btn.setEnabled(False) # Keep enabled
        nav_layout.addWidget(self.next_btn)
        
        nav_layout.addStretch()
        
        # Jump to time input (using QTimeEdit for better control)
        self.jump_label = QLabel(tr("jump_to"))
        nav_layout.addWidget(self.jump_label)
        
        self.time_input = QTimeEdit()
        self.time_input.setDisplayFormat("HH:mm:ss")
        self.time_input.setTime(QTime(0, 0, 0))
        self.time_input.setFixedWidth(140) # Increased width
        self.time_input.setButtonSymbols(QTimeEdit.ButtonSymbols.UpDownArrows)
        # self.time_input.setEnabled(False) # Keep enabled
        nav_layout.addWidget(self.time_input)
        
        # Jump button
        self.jump_btn = QPushButton(tr("jump"))
        self.jump_btn.clicked.connect(self.jump_to_time)
        # self.jump_btn.setEnabled(False) # Keep enabled
        nav_layout.addWidget(self.jump_btn)
        
        main_layout.addLayout(nav_layout)
        
        # Extract button
        self.extract_btn = QPushButton(tr("extract_frame"))
        self.extract_btn.setObjectName("PrimaryBtn")
        self.extract_btn.clicked.connect(self.extract_current_frame)
        # self.extract_btn.setEnabled(False) # Keep enabled
        main_layout.addWidget(self.extract_btn)
        
        # Shortcuts
        self.setup_shortcuts()
        
        # Set FocusPolicy to NoFocus for all buttons to prevent Space/Arrows from triggering them
        for btn in self.findChildren(QPushButton):
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.frame_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        
    def setup_shortcuts(self):
        # Space -> Play/Pause
        self.shortcut_space = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        self.shortcut_space.setContext(Qt.ShortcutContext.WindowShortcut)
        self.shortcut_space.activated.connect(self.toggle_play_pause)
        
        # Left -> Prev Frame
        self.shortcut_left = QShortcut(QKeySequence(Qt.Key.Key_Left), self)
        self.shortcut_left.setContext(Qt.ShortcutContext.WindowShortcut)
        self.shortcut_left.activated.connect(self.prev_frame)
        
        # Right -> Next Frame
        self.shortcut_right = QShortcut(QKeySequence(Qt.Key.Key_Right), self)
        self.shortcut_right.setContext(Qt.ShortcutContext.WindowShortcut)
        self.shortcut_right.activated.connect(self.next_frame)

    def init_player(self):
        self.player = QMediaPlayer()
        self.player.setVideoOutput(self.video_widget)
        self.player.positionChanged.connect(self.on_position_changed)
        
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
        
        # Get video info
        info = get_video_info(file_path)
        if not info:
            QMessageBox.critical(self, "Error", "Failed to load video")
            return
            
        # Get frame rate
        self.fps = get_frame_rate(file_path)
        if not self.fps:
            QMessageBox.critical(self, "Error", "Failed to get frame rate")
            return
            
        # Calculate total frames
        self.total_frames = int(info['duration'] * self.fps)
        
        # Update UI
        self.total_frames_label.setText(tr("total_frames").format(total=self.total_frames))
        self.frame_slider.setMaximum(self.total_frames - 1)
        self.frame_slider.setValue(0)
        
        # Enable controls (already enabled, but good to ensure state)
        self.prev_btn.setEnabled(True)
        self.next_btn.setEnabled(True)
        self.time_input.setEnabled(True)
        self.jump_btn.setEnabled(True)
        self.extract_btn.setEnabled(True)
        self.play_pause_btn.setEnabled(True)
        
        # Load video in player
        self.player.setSource(QUrl.fromLocalFile(file_path))
        self.player.pause()
        
        # Set to first frame
        self.goto_frame(0)
        
    def goto_frame(self, frame_number):
        if not self.video_path or frame_number < 0 or frame_number >= self.total_frames:
            return
            
        self.current_frame = frame_number
        
        # Calculate timestamp in milliseconds
        timestamp_ms = int((frame_number / self.fps) * 1000)
        
        # Seek to position
        self.player.setPosition(timestamp_ms)
        
        # Update frame info
        self.update_frame_info()
        
        # Update slider without triggering valueChanged
        self.frame_slider.blockSignals(True)
        self.frame_slider.setValue(frame_number)
        self.frame_slider.blockSignals(False)
        
    def update_frame_info(self):
        # Format timestamp
        total_seconds = self.current_frame / self.fps
        hours = int(total_seconds // 3600)
        minutes = int((total_seconds % 3600) // 60)
        seconds = total_seconds % 60
        time_str = f"{hours:02d}:{minutes:02d}:{seconds:06.3f}"
        
        # Calculate sub-frame (frame within current second)
        frame_in_second = int(self.current_frame % self.fps)
        
        # Display: Frame 1234 (00:00:51.416 + 20)
        self.frame_info_label.setText(f"Frame {self.current_frame} ({time_str[:-4]} + {frame_in_second})")
        
        # Update slider labels
        self.current_time_lbl.setText(f"{hours:02d}:{minutes:02d}:{int(seconds):02d}")
        
        if self.total_frames > 0:
            if self.show_remaining:
                rem_frames = self.total_frames - self.current_frame
                rem_seconds = rem_frames / self.fps
                r_h = int(rem_seconds // 3600)
                r_m = int((rem_seconds % 3600) // 60)
                r_s = int(rem_seconds % 60)
                self.total_time_btn.setText(f"-{r_h:02d}:{r_m:02d}:{r_s:02d}")
            else:
                tot_seconds = self.total_frames / self.fps
                t_h = int(tot_seconds // 3600)
                t_m = int((tot_seconds % 3600) // 60)
                t_s = int(tot_seconds % 60)
                self.total_time_btn.setText(f"{t_h:02d}:{t_m:02d}:{t_s:02d}")
                
    def toggle_time_mode(self):
        self.show_remaining = not self.show_remaining
        if self.video_path:
            self.update_frame_info()
        
    def on_slider_changed(self, value):
        self.goto_frame(value)
        
    def prev_frame(self):
        if not self.video_path: return
        if self.current_frame > 0:
            self.goto_frame(self.current_frame - 1)
            
    def next_frame(self):
        if not self.video_path: return
        if self.current_frame < self.total_frames - 1:
            self.goto_frame(self.current_frame + 1)
            
    def jump_to_time(self):
        if not self.video_path: return
        try:
            # Get time from QTimeEdit
            time = self.time_input.time()
            hours = time.hour()
            minutes = time.minute()
            seconds = time.second()
            
            total_seconds = hours * 3600 + minutes * 60 + seconds
            frame_number = int(total_seconds * self.fps)
            
            if 0 <= frame_number < self.total_frames:
                self.goto_frame(frame_number)
            else:
                QMessageBox.warning(self, "Invalid Time", "Time is out of video range")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to jump: {str(e)}")
            
    def toggle_play_pause(self):
        if not self.video_path: return
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.play_pause_btn.setText(tr("play"))
        else:
            self.player.play()
            self.play_pause_btn.setText(tr("pause"))
            
    def on_position_changed(self, position):
        # Update current frame based on player position
        if self.fps > 0:
            self.current_frame = int((position / 1000.0) * self.fps)
            self.update_frame_info()
            
            # Update slider position during playback
            self.frame_slider.blockSignals(True)
            self.frame_slider.setValue(self.current_frame)
            self.frame_slider.blockSignals(False)
            
    def extract_current_frame(self):
        if not self.video_path:
            return
            
        # Generate default filename
        dir_name = os.path.dirname(self.video_path)
        base_name = os.path.splitext(os.path.basename(self.video_path))[0]
        default_filename = f"{base_name}_frame_{self.current_frame:06d}.png"
        
        # Determine output path based on settings
        save_source = settings.get("extractor_save_source")
        use_default = settings.get("extractor_use_default")
        default_folder = settings.get("extractor_default_path")
        
        final_save_path = None
        
        if save_source:
            final_save_path = os.path.join(dir_name, default_filename)
        elif use_default and default_folder and os.path.isdir(default_folder):
            final_save_path = os.path.join(default_folder, default_filename)
            
        if final_save_path:
            if os.path.exists(final_save_path):
                 # If exists, ask user to be safe
                 output_path, _ = QFileDialog.getSaveFileName(
                    self,
                    tr("extract_frame"),
                    final_save_path,
                    "PNG Images (*.png)"
                )
            else:
                output_path = final_save_path
        else:
            # Show save dialog
            output_path, _ = QFileDialog.getSaveFileName(
                self,
                tr("extract_frame"),
                os.path.join(dir_name, default_filename),
                "PNG Images (*.png)"
            )
            
        if not output_path:
            return
            
        # Extract frame
        self.extract_btn.setEnabled(False)
        self.extract_btn.setText(tr("processing"))
        QApplication.processEvents()
        
        success, error_msg = extract_frame(self.video_path, self.current_frame, output_path)
        
        self.extract_btn.setEnabled(True)
        self.extract_btn.setText(tr("extract_frame"))
        
        if success:
            QMessageBox.information(self, "Success", f"{tr('frame_extracted')}:\n{output_path}")
        else:
            QMessageBox.critical(self, "Error", f"{tr('extraction_failed')}:\n{error_msg}")
    
    def update_ui_text(self):
        """Update all UI text when language changes"""
        # Header
        self.open_btn.setText(tr("open_file"))
        
        # Play/Pause button
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.play_pause_btn.setText(tr("pause"))
        else:
            self.play_pause_btn.setText(tr("play"))
        
        # Navigation buttons
        self.prev_btn.setText(tr("prev_frame"))
        self.next_btn.setText(tr("next_frame"))
        if hasattr(self, 'jump_btn'):
            self.jump_btn.setText(tr("jump"))
        if hasattr(self, 'jump_label'):
            self.jump_label.setText(tr("jump_to"))
        
        # Extract button
        self.extract_btn.setText(tr("extract_frame"))
        
        # Update frame info and total frames if video is loaded
        if self.video_path:
            self.update_frame_info()
            self.total_frames_label.setText(tr("total_frames").format(total=self.total_frames))
            
        self.close_btn.setText(tr("close_video"))
            
    def close_video(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.video_path = None
        self.fps = 0
        self.total_frames = 0
        self.current_frame = 0
        
        self.frame_info_label.setText(tr("frame_info").format(frame=0, time="00:00:00.000"))
        self.total_frames_label.setText(tr("total_frames").format(total=0))
        self.current_time_lbl.setText("00:00:00")
        self.total_time_btn.setText("00:00:00")
        self.frame_slider.setValue(0)
        self.frame_slider.setMaximum(0)
        
        self.prev_btn.setEnabled(True) # Keep enabled as per design
        self.next_btn.setEnabled(True)
        self.time_input.setEnabled(True)
        self.jump_btn.setEnabled(True)
        self.extract_btn.setEnabled(True)
        self.play_pause_btn.setEnabled(True)
        self.play_pause_btn.setText(tr("play"))
            
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            
    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            if file_path:
                self.load_video(file_path)
    
    def keyPressEvent(self, event):
        """Handle keyboard shortcuts - Deprecated, using QShortcut instead"""
        super().keyPressEvent(event)
