import os
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QLabel, QFileDialog, QMessageBox, QRadioButton,
                             QButtonGroup, QGroupBox, QProgressBar, QLineEdit)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QUrl
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from typing import Optional

from core.translations import tr
from core.audio_processor import AudioProcessor
from core.ffmpeg_handler import get_video_info


class AudioWorker(QThread):
    """音频处理工作线程"""
    
    finished = pyqtSignal(bool, str)  # success, error_message
    
    def __init__(self, processor: AudioProcessor, operation: str, **kwargs):
        super().__init__()
        self.processor = processor
        self.operation = operation
        self.kwargs = kwargs
    
    def run(self):
        if self.operation == 'remove':
            success, error = self.processor.remove_audio(
                self.kwargs['video_path'],
                self.kwargs['output_path']
            )
        elif self.operation == 'extract':
            success, error = self.processor.extract_audio(
                self.kwargs['video_path'],
                self.kwargs['output_path'],
                self.kwargs['format']
            )
        elif self.operation == 'replace':
            success, error = self.processor.replace_audio(
                self.kwargs['video_path'],
                self.kwargs['audio_path'],
                self.kwargs['output_path'],
                self.kwargs.get('audio_codec', 'aac')
            )
        else:
            success, error = False, "Unknown operation"
        
        self.finished.emit(success, error)


class AudioProcessorWidget(QWidget):
    """音频处理主组件"""
    
    def __init__(self):
        super().__init__()
        self.processor = AudioProcessor()
        self.worker = None
        self.current_mode = 'remove'  # remove, extract, replace
        
        # Preview player
        self.preview_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.preview_player.setAudioOutput(self.audio_output)
        
        # File paths
        self.video_path = None
        self.audio_path = None
        self.output_dir = ""
        
        self.init_ui()
        self.setAcceptDrops(True)
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        # Header
        self.header_label = QLabel(tr("audio_processing"))
        self.header_label.setObjectName("HeaderLabel")
        layout.addWidget(self.header_label)
        
        # Mode selection
        self.mode_group = QButtonGroup(self)
        mode_layout = QHBoxLayout()
        
        self.remove_btn = QPushButton(tr("remove_audio"))
        self.remove_btn.setCheckable(True)
        self.remove_btn.setChecked(True)
        self.remove_btn.clicked.connect(lambda: self.switch_mode('remove'))
        self.mode_group.addButton(self.remove_btn)
        mode_layout.addWidget(self.remove_btn)
        
        self.extract_btn = QPushButton(tr("extract_audio"))
        self.extract_btn.setCheckable(True)
        self.extract_btn.clicked.connect(lambda: self.switch_mode('extract'))
        self.mode_group.addButton(self.extract_btn)
        mode_layout.addWidget(self.extract_btn)
        
        self.replace_btn = QPushButton(tr("replace_audio"))
        self.replace_btn.setCheckable(True)
        self.replace_btn.clicked.connect(lambda: self.switch_mode('replace'))
        self.mode_group.addButton(self.replace_btn)
        mode_layout.addWidget(self.replace_btn)
        
        mode_layout.addStretch()
        layout.addLayout(mode_layout)
        
        # Content area
        self.content_widget = QWidget()
        self.content_layout = QVBoxLayout(self.content_widget)
        layout.addWidget(self.content_widget)
        
        # Create UIs
        self.remove_widget = self.create_remove_ui()
        self.extract_widget = self.create_extract_ui()
        self.replace_widget = self.create_replace_ui()
        
        self.content_layout.addWidget(self.remove_widget)
        self.content_layout.addWidget(self.extract_widget)
        self.content_layout.addWidget(self.replace_widget)
        
        self.extract_widget.hide()
        self.replace_widget.hide()
        
        # Progress
        self.progress_label = QLabel("")
        layout.addWidget(self.progress_label)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

    def create_remove_ui(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Video file
        video_group = QGroupBox(tr("video_file"))
        video_layout = QVBoxLayout()
        
        self.remove_video_btn = QPushButton(tr("select_video"))
        self.remove_video_btn.clicked.connect(lambda: self.select_video('remove'))
        video_layout.addWidget(self.remove_video_btn)
        
        self.remove_video_label = QLabel(tr("drag_drop"))
        self.remove_video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.remove_video_label.setStyleSheet("color: #888; padding: 10px; border: 2px dashed #444;")
        video_layout.addWidget(self.remove_video_label)
        
        video_group.setLayout(video_layout)
        layout.addWidget(video_group)
        
        # Output
        output_layout = QHBoxLayout()
        self.remove_output_label = QLabel(tr("output_directory"))
        output_layout.addWidget(self.remove_output_label)
        
        self.remove_output_edit = QLineEdit()
        self.remove_output_edit.setPlaceholderText(tr("not_selected"))
        output_layout.addWidget(self.remove_output_edit, stretch=1)
        
        self.remove_output_btn = QPushButton(tr("browse"))
        self.remove_output_btn.clicked.connect(lambda: self.select_output_dir('remove'))
        output_layout.addWidget(self.remove_output_btn)
        
        layout.addLayout(output_layout)
        
        # Process
        self.remove_process_btn = QPushButton(tr("remove_audio"))
        self.remove_process_btn.setObjectName("PrimaryBtn")
        self.remove_process_btn.clicked.connect(self.process_remove_audio)
        layout.addWidget(self.remove_process_btn)
        
        layout.addStretch()
        return widget

    def create_extract_ui(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Video file
        video_group = QGroupBox(tr("video_file"))
        video_layout = QVBoxLayout()
        
        self.extract_video_btn = QPushButton(tr("select_video"))
        self.extract_video_btn.clicked.connect(lambda: self.select_video('extract'))
        video_layout.addWidget(self.extract_video_btn)
        
        self.extract_video_label = QLabel(tr("drag_drop"))
        self.extract_video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.extract_video_label.setStyleSheet("color: #888; padding: 10px; border: 2px dashed #444;")
        video_layout.addWidget(self.extract_video_label)
        
        video_group.setLayout(video_layout)
        layout.addWidget(video_group)
        
        # Format
        self.extract_format_group = QGroupBox(tr("output_format"))
        format_layout = QHBoxLayout()
        self.format_group = QButtonGroup()
        
        formats = [("AAC", 0), ("MP3", 1), ("WAV", 2), ("FLAC", 3)]
        for name, id in formats:
            rb = QRadioButton(name)
            if id == 0: rb.setChecked(True)
            self.format_group.addButton(rb, id)
            format_layout.addWidget(rb)
            
        self.extract_format_group.setLayout(format_layout)
        layout.addWidget(self.extract_format_group)
        
        # Output
        output_layout = QHBoxLayout()
        self.extract_output_label = QLabel(tr("output_directory"))
        output_layout.addWidget(self.extract_output_label)
        
        self.extract_output_edit = QLineEdit()
        self.extract_output_edit.setPlaceholderText(tr("not_selected"))
        output_layout.addWidget(self.extract_output_edit, stretch=1)
        
        self.extract_output_btn = QPushButton(tr("browse"))
        self.extract_output_btn.clicked.connect(lambda: self.select_output_dir('extract'))
        output_layout.addWidget(self.extract_output_btn)
        
        layout.addLayout(output_layout)
        
        # Process
        self.extract_process_btn = QPushButton(tr("extract_audio"))
        self.extract_process_btn.setObjectName("PrimaryBtn")
        self.extract_process_btn.clicked.connect(self.process_extract_audio)
        layout.addWidget(self.extract_process_btn)
        
        layout.addStretch()
        return widget

    def create_replace_ui(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Video file
        video_group = QGroupBox(tr("video_file"))
        video_layout = QVBoxLayout()
        
        self.replace_video_btn = QPushButton(tr("select_video"))
        self.replace_video_btn.clicked.connect(lambda: self.select_video('replace'))
        video_layout.addWidget(self.replace_video_btn)
        
        self.replace_video_label = QLabel(tr("drag_drop"))
        self.replace_video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.replace_video_label.setStyleSheet("color: #888; padding: 10px; border: 2px dashed #444;")
        video_layout.addWidget(self.replace_video_label)
        
        self.replace_video_info = QLabel("")
        video_layout.addWidget(self.replace_video_info)
        
        video_group.setLayout(video_layout)
        layout.addWidget(video_group)
        
        # Audio file
        self.replace_audio_group = QGroupBox(tr("audio_file"))
        audio_layout = QVBoxLayout()
        
        self.replace_audio_btn = QPushButton(tr("select_audio"))
        self.replace_audio_btn.clicked.connect(self.select_audio)
        audio_layout.addWidget(self.replace_audio_btn)
        
        self.replace_audio_label = QLabel(tr("drag_drop"))
        self.replace_audio_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.replace_audio_label.setStyleSheet("color: #888; padding: 10px; border: 2px dashed #444;")
        audio_layout.addWidget(self.replace_audio_label)
        
        self.replace_audio_info = QLabel("")
        audio_layout.addWidget(self.replace_audio_info)
        
        self.replace_audio_group.setLayout(audio_layout)
        layout.addWidget(self.replace_audio_group)
        
        # Duration info
        self.duration_info_label = QLabel("")
        layout.addWidget(self.duration_info_label)
        
        # Preview
        self.preview_btn = QPushButton("▶ " + tr("preview_5_seconds"))
        self.preview_btn.clicked.connect(self.preview_result)
        self.preview_btn.setEnabled(False)
        layout.addWidget(self.preview_btn)
        
        # Output
        output_layout = QHBoxLayout()
        self.replace_output_label = QLabel(tr("output_directory"))
        output_layout.addWidget(self.replace_output_label)
        
        self.replace_output_edit = QLineEdit()
        self.replace_output_edit.setPlaceholderText(tr("not_selected"))
        output_layout.addWidget(self.replace_output_edit, stretch=1)
        
        self.replace_output_btn = QPushButton(tr("browse"))
        self.replace_output_btn.clicked.connect(lambda: self.select_output_dir('replace'))
        output_layout.addWidget(self.replace_output_btn)
        
        layout.addLayout(output_layout)
        
        # Process
        self.replace_process_btn = QPushButton(tr("replace_audio"))
        self.replace_process_btn.setObjectName("PrimaryBtn")
        self.replace_process_btn.clicked.connect(self.process_replace_audio)
        layout.addWidget(self.replace_process_btn)
        
        layout.addStretch()
        return widget
    
    def switch_mode(self, mode: str):
        """切换功能模式"""
        self.current_mode = mode
        
        # Update button states
        self.remove_btn.setChecked(mode == 'remove')
        self.extract_btn.setChecked(mode == 'extract')
        self.replace_btn.setChecked(mode == 'replace')
        
        # Show/hide widgets
        self.remove_widget.setVisible(mode == 'remove')
        self.extract_widget.setVisible(mode == 'extract')
        self.replace_widget.setVisible(mode == 'replace')
    
    def select_video(self, mode: str):
        """选择视频文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            tr("select_video"),
            "",
            "Video Files (*.mp4 *.mkv *.avi *.mov *.flv *.wmv *.webm)"
        )
        
        if file_path:
            self.video_path = file_path
            self.update_video_info(mode, file_path)
            
            # Set default output directory
            if not self.output_dir:
                self.output_dir = os.path.dirname(file_path)
                if mode == 'remove':
                    self.remove_output_edit.setText(self.output_dir)
                elif mode == 'extract':
                    self.extract_output_edit.setText(self.output_dir)
                elif mode == 'replace':
                    self.replace_output_edit.setText(self.output_dir)
    
    def select_audio(self):
        """选择音频文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            tr("select_audio"),
            "",
            "Audio Files (*.mp3 *.wav *.aac *.flac *.m4a *.ogg)"
        )
        
        if file_path:
            self.audio_path = file_path
            self.update_audio_info(file_path)
            self.update_duration_comparison()
    
    def select_output_dir(self, mode: str):
        """选择输出目录"""
        dir_path = QFileDialog.getExistingDirectory(
            self,
            tr("select_output_directory"),
            self.output_dir if self.output_dir else ""
        )
        
        if dir_path:
            self.output_dir = dir_path
            if mode == 'remove':
                self.remove_output_edit.setText(dir_path)
            elif mode == 'extract':
                self.extract_output_edit.setText(dir_path)
            elif mode == 'replace':
                self.replace_output_edit.setText(dir_path)
    
    def update_video_info(self, mode: str, file_path: str):
        """更新视频信息显示"""
        basename = os.path.basename(file_path)
        info = get_video_info(file_path)
        audio_info = self.processor.get_audio_info(file_path)
        
        if info:
            duration = int(info['duration'])
            minutes = duration // 60
            seconds = duration % 60
            time_str = f"{minutes:02d}:{seconds:02d}"
            
            if audio_info:
                codec = audio_info['codec']
                channels = audio_info['channels']
                sample_rate = audio_info['sample_rate']
                info_text = f"{basename}\n" \
                           f"{tr('duration')}: {time_str} | " \
                           f"{tr('audio_codec')}: {codec.upper()} | " \
                           f"{tr('channels')}: {channels} | " \
                           f"{tr('sample_rate')}: {sample_rate}Hz"
            else:
                info_text = f"{basename}\n{tr('duration')}: {time_str}\n{tr('no_audio_track')}"
        else:
            info_text = basename
        
        if mode == 'remove':
            self.remove_video_label.setText(info_text)
            self.remove_video_label.setStyleSheet("padding: 10px; border: 2px solid #444;")
        elif mode == 'extract':
            self.extract_video_label.setText(info_text)
            self.extract_video_label.setStyleSheet("padding: 10px; border: 2px solid #444;")
        elif mode == 'replace':
            self.replace_video_label.setText(info_text)
            self.replace_video_label.setStyleSheet("padding: 10px; border: 2px solid #444;")
            self.replace_video_info.setText(info_text)
    
    def update_audio_info(self, file_path: str):
        """更新音频信息显示"""
        basename = os.path.basename(file_path)
        audio_info = self.processor.get_audio_info(file_path)
        
        if audio_info:
            duration = int(audio_info['duration'])
            minutes = duration // 60
            seconds = duration % 60
            info_text = f"{basename}\n" \
                       f"{tr('duration')}: {minutes:02d}:{seconds:02d} | " \
                       f"{tr('codec')}: {audio_info['codec'].upper()}"
        else:
            # Try to get duration anyway
            duration = self.processor._get_audio_duration(file_path)
            if duration > 0:
                minutes = int(duration // 60)
                seconds = int(duration % 60)
                info_text = f"{basename}\n{tr('duration')}: {minutes:02d}:{seconds:02d}"
            else:
                info_text = basename
        
        self.replace_audio_label.setText(info_text)
        self.replace_audio_label.setStyleSheet("padding: 10px; border: 2px solid #444;")
        self.replace_audio_info.setText(info_text)
    
    def update_duration_comparison(self):
        """更新时长对比信息"""
        if not self.video_path or not self.audio_path:
            return
        
        video_info = get_video_info(self.video_path)
        audio_duration = self.processor._get_audio_duration(self.audio_path)
        
        if video_info and audio_duration:
            video_duration = video_info['duration']
            diff = audio_duration - video_duration
            
            vm = int(video_duration // 60)
            vs = int(video_duration % 60)
            am = int(audio_duration // 60)
            as_ = int(audio_duration % 60)
            
            if abs(diff) < 0.5:
                status = tr("duration_match")
                color = "green"
            elif diff < 0:
                status = f"{tr('audio_shorter')} ({abs(int(diff))}s), {tr('will_pad_silence')}"
                color = "orange"
            else:
                status = f"{tr('audio_longer')} (+{int(diff)}s), {tr('will_trim')}"
                color = "orange"
            
            info_text = f"{tr('video_duration')}: {vm:02d}:{vs:02d} | " \
                       f"{tr('audio_duration')}: {am:02d}:{as_:02d}\n" \
                       f"<span style='color: {color};'>{status}</span>"
            
            self.duration_info_label.setText(info_text)
            self.preview_btn.setEnabled(True)
    
    def preview_result(self):
        """预览替换结果前5秒"""
        # This would require creating a temporary merged file
        # For now, just show a message
        QMessageBox.information(
            self,
            tr("preview"),
            tr("preview_not_implemented")
        )
    
    def process_remove_audio(self):
        """处理删除音频"""
        if not self.video_path:
            QMessageBox.warning(self, tr("warning"), tr("please_select_video"))
            return
        
        if not self.output_dir:
            QMessageBox.warning(self, tr("warning"), tr("please_select_output_dir"))
            return
        
        # Generate output filename
        basename = os.path.splitext(os.path.basename(self.video_path))[0]
        ext = os.path.splitext(self.video_path)[1]
        output_path = os.path.join(self.output_dir, f"{basename}_no_audio{ext}")
        
        # Start processing
        self.start_processing('remove', video_path=self.video_path, output_path=output_path)
    
    def process_extract_audio(self):
        """处理提取音频"""
        if not self.video_path:
            QMessageBox.warning(self, tr("warning"), tr("please_select_video"))
            return
        
        if not self.output_dir:
            QMessageBox.warning(self, tr("warning"), tr("please_select_output_dir"))
            return
        
        # Get selected format
        format_map = {0: 'aac', 1: 'mp3', 2: 'wav', 3: 'flac'}
        format_id = self.format_group.checkedId()
        audio_format = format_map.get(format_id, 'aac')
        
        # Generate output filename
        basename = os.path.splitext(os.path.basename(self.video_path))[0]
        output_path = os.path.join(self.output_dir, f"{basename}.{audio_format}")
        
        # Start processing
        self.start_processing('extract', video_path=self.video_path, 
                            output_path=output_path, format=audio_format)
    
    def process_replace_audio(self):
        """处理替换音频"""
        if not self.video_path:
            QMessageBox.warning(self, tr("warning"), tr("please_select_video"))
            return
        
        if not self.audio_path:
            QMessageBox.warning(self, tr("warning"), tr("please_select_audio"))
            return
        
        if not self.output_dir:
            QMessageBox.warning(self, tr("warning"), tr("please_select_output_dir"))
            return
        
        # Generate output filename
        basename = os.path.splitext(os.path.basename(self.video_path))[0]
        ext = os.path.splitext(self.video_path)[1]
        output_path = os.path.join(self.output_dir, f"{basename}_replaced{ext}")
        
        # Start processing
        self.start_processing('replace', video_path=self.video_path, 
                            audio_path=self.audio_path, output_path=output_path)
    
    def start_processing(self, operation: str, **kwargs):
        """开始处理"""
        # Disable buttons
        self.remove_process_btn.setEnabled(False)
        self.extract_process_btn.setEnabled(False)
        self.replace_process_btn.setEnabled(False)
        
        # Show progress
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # Indeterminate
        self.progress_label.setText(tr("processing"))
        
        # Start worker
        self.worker = AudioWorker(self.processor, operation, **kwargs)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()
    
    def on_finished(self, success: bool, error: str):
        """处理完成"""
        self.progress_bar.setVisible(False)
        
        # Re-enable buttons
        self.remove_process_btn.setEnabled(True)
        self.extract_process_btn.setEnabled(True)
        self.replace_process_btn.setEnabled(True)
        
        if success:
            QMessageBox.information(self, tr("success"), tr("operation_completed"))
            self.progress_label.setText(tr("operation_completed"))
        else:
            QMessageBox.warning(self, tr("error"), f"{tr('operation_failed')}\n{error[-500:]}")
            self.progress_label.setText(tr("operation_failed"))
    
    def dragEnterEvent(self, event):
        """处理拖入事件"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
    
    def dropEvent(self, event):
        """处理拖放事件"""
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            
            # Check if it's video or audio
            video_exts = ('.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', '.webm')
            audio_exts = ('.mp3', '.wav', '.aac', '.flac', '.m4a', '.ogg')
            
            if file_path.lower().endswith(video_exts):
                self.video_path = file_path
                self.update_video_info(self.current_mode, file_path)
                
                if not self.output_dir:
                    self.output_dir = os.path.dirname(file_path)
                    if self.current_mode == 'remove':
                        self.remove_output_edit.setText(self.output_dir)
                    elif self.current_mode == 'extract':
                        self.extract_output_edit.setText(self.output_dir)
                    elif self.current_mode == 'replace':
                        self.replace_output_edit.setText(self.output_dir)
            
            elif file_path.lower().endswith(audio_exts) and self.current_mode == 'replace':
                self.audio_path = file_path
                self.update_audio_info(file_path)
                self.update_duration_comparison()
            
            event.acceptProposedAction()
    def update_ui_text(self):
        """Update UI text for language switching"""
        self.header_label.setText(tr("audio_processing"))
        self.remove_btn.setText(tr("remove_audio"))
        self.extract_btn.setText(tr("extract_audio"))
        self.replace_btn.setText(tr("replace_audio"))
        
        # Remove audio widget
        self.remove_widget.findChild(QGroupBox).setTitle(tr("video_file"))
        self.remove_video_btn.setText(tr("select_video"))
        self.remove_output_label.setText(tr("output_directory"))
        self.remove_output_edit.setPlaceholderText(tr("not_selected"))
        self.remove_output_btn.setText(tr("browse"))
        self.remove_process_btn.setText(tr("remove_audio"))
        
        # Extract audio widget
        self.extract_widget.findChild(QGroupBox).setTitle(tr("video_file"))
        self.extract_video_btn.setText(tr("select_video"))
        self.extract_format_group.setTitle(tr("output_format"))
        self.extract_output_label.setText(tr("output_directory"))
        self.extract_output_edit.setPlaceholderText(tr("not_selected"))
        self.extract_output_btn.setText(tr("browse"))
        self.extract_process_btn.setText(tr("extract_audio"))
        
        # Replace audio widget
        self.replace_widget.findChild(QGroupBox).setTitle(tr("video_file"))
        self.replace_video_btn.setText(tr("select_video"))
        self.replace_audio_group.setTitle(tr("audio_file"))
        self.replace_audio_btn.setText(tr("select_audio"))
        self.preview_btn.setText("▶ " + tr("preview_5_seconds"))
        self.replace_output_label.setText(tr("output_directory"))
        self.replace_output_edit.setPlaceholderText(tr("not_selected"))
        self.replace_output_btn.setText(tr("browse"))
        self.replace_process_btn.setText(tr("replace_audio"))
