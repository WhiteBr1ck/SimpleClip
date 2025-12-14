import os
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QLabel, QFileDialog, QMessageBox, QTableWidget,
                             QTableWidgetItem, QHeaderView, QComboBox, QSlider,
                             QSpinBox, QCheckBox, QGroupBox, QProgressBar, QLineEdit,
                             QRadioButton, QButtonGroup)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from typing import List

from core.translations import tr
from core.image_compressor import ImageCompressor


class CompressWorker(QThread):
    progress = pyqtSignal(int, int)  # current, total
    file_finished = pyqtSignal(int, bool, str, str, int)  # index, success, error, path, size
    finished = pyqtSignal(list)  # list of output paths

    def __init__(self, files, output_dir, settings):
        super().__init__()
        self.files = files
        self.output_dir = output_dir
        self.settings = settings
        self.is_cancelled = False

    def run(self):
        total = len(self.files)
        output_paths = []
        
        # 如果是ZIP模式，先输出到临时目录（这里简化处理，直接输出到output_dir，最后打包）
        # 实际逻辑：如果ZIP，先不打包，等所有文件处理完再打包
        
        for i, file_path in enumerate(self.files):
            if self.is_cancelled:
                break
                
            success, error, out_path, out_size = ImageCompressor.process_image(
                file_path,
                self.output_dir,
                **self.settings
            )
            
            if success and out_path:
                output_paths.append(out_path)
            
            self.file_finished.emit(i, success, error, out_path, out_size)
            self.progress.emit(i + 1, total)
        
        self.finished.emit(output_paths)

    def cancel(self):
        self.is_cancelled = True


class ImageCompressorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.files = []  # List of file paths
        self.output_dir = ""
        self.worker = None
        
        self.init_ui()
        self.setAcceptDrops(True)

    def init_ui(self):
        layout = QHBoxLayout(self)
        
        # Left side: File List
        left_layout = QVBoxLayout()
        
        # Header
        self.header_label = QLabel(tr("image_compressor"))
        self.header_label.setObjectName("HeaderLabel")
        left_layout.addWidget(self.header_label)
        
        # Toolbar
        toolbar = QHBoxLayout()
        self.add_files_btn = QPushButton(tr("add_files"))
        self.add_files_btn.clicked.connect(self.add_files)
        toolbar.addWidget(self.add_files_btn)
        
        self.clear_btn = QPushButton(tr("clear_workspace"))
        self.clear_btn.clicked.connect(self.clear_list)
        toolbar.addWidget(self.clear_btn)
        
        toolbar.addStretch()
        left_layout.addLayout(toolbar)
        
        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels([
            tr("filename"), tr("original_size"), tr("new_size"), tr("status")
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        left_layout.addWidget(self.table)
        
        layout.addLayout(left_layout, stretch=2)
        
        # Right side: Settings
        right_layout = QVBoxLayout()
        right_layout.setSpacing(15)
        
        # Format Settings
        self.format_group = QGroupBox(tr("target_format"))
        format_layout = QVBoxLayout()
        
        self.format_combo = QComboBox()
        self.format_combo.addItems(["Original", "JPG", "PNG", "WebP"])
        self.format_combo.currentTextChanged.connect(self.update_quality_ui)
        format_layout.addWidget(self.format_combo)
        
        # Quality Slider (JPG/WebP)
        self.quality_widget = QWidget()
        q_layout = QVBoxLayout(self.quality_widget)
        q_layout.setContentsMargins(0, 0, 0, 0)
        
        q_header = QHBoxLayout()
        self.quality_label = QLabel(tr("quality"))
        q_header.addWidget(self.quality_label)
        self.quality_val = QLabel("80")
        q_header.addWidget(self.quality_val)
        q_layout.addLayout(q_header)
        
        self.quality_slider = QSlider(Qt.Orientation.Horizontal)
        self.quality_slider.setRange(1, 100)
        self.quality_slider.setValue(80)
        self.quality_slider.valueChanged.connect(lambda v: self.quality_val.setText(str(v)))
        q_layout.addWidget(self.quality_slider)
        
        format_layout.addWidget(self.quality_widget)
        
        # Compression Level (PNG)
        self.compress_widget = QWidget()
        c_layout = QVBoxLayout(self.compress_widget)
        c_layout.setContentsMargins(0, 0, 0, 0)
        
        c_header = QHBoxLayout()
        self.compress_label = QLabel(tr("compression_level"))
        c_header.addWidget(self.compress_label)
        self.compress_val = QLabel("6")
        c_header.addWidget(self.compress_val)
        c_layout.addLayout(c_header)
        
        self.compress_slider = QSlider(Qt.Orientation.Horizontal)
        self.compress_slider.setRange(0, 9)
        self.compress_slider.setValue(6)
        self.compress_slider.valueChanged.connect(lambda v: self.compress_val.setText(str(v)))
        c_layout.addWidget(self.compress_slider)
        
        format_layout.addWidget(self.compress_widget)
        self.compress_widget.setVisible(False)
        
        self.format_group.setLayout(format_layout)
        right_layout.addWidget(self.format_group)
        
        # Resize Settings
        self.resize_group = QGroupBox(tr("resize_image"))
        resize_layout = QVBoxLayout()
        
        self.resize_cb = QCheckBox(tr("enable_resize"))
        self.resize_cb.toggled.connect(self.toggle_resize)
        resize_layout.addWidget(self.resize_cb)
        
        size_layout = QHBoxLayout()
        self.width_label = QLabel(tr("max_width") + ":")
        size_layout.addWidget(self.width_label)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(0, 99999)
        self.width_spin.setValue(1920)
        self.width_spin.setEnabled(False)
        size_layout.addWidget(self.width_spin)
        resize_layout.addLayout(size_layout)
        
        size_layout2 = QHBoxLayout()
        self.height_label = QLabel(tr("max_height") + ":")
        size_layout2.addWidget(self.height_label)
        self.height_spin = QSpinBox()
        self.height_spin.setRange(0, 99999)
        self.height_spin.setValue(1080)
        self.height_spin.setEnabled(False)
        size_layout2.addWidget(self.height_spin)
        resize_layout.addLayout(size_layout2)
        
        self.resize_group.setLayout(resize_layout)
        right_layout.addWidget(self.resize_group)
        
        # Filter Settings
        self.filter_group = QGroupBox(tr("filter_settings"))
        filter_layout = QVBoxLayout()
        
        filter_h = QHBoxLayout()
        self.filter_cb = QCheckBox(tr("process_only_larger_than"))
        self.filter_cb.toggled.connect(lambda c: self.filter_spin.setEnabled(c))
        filter_h.addWidget(self.filter_cb)
        
        self.filter_spin = QSpinBox()
        self.filter_spin.setRange(1, 1000)
        self.filter_spin.setValue(5)
        self.filter_spin.setSuffix(" MB")
        self.filter_spin.setEnabled(False)
        filter_h.addWidget(self.filter_spin)
        
        filter_layout.addLayout(filter_h)
        self.filter_group.setLayout(filter_layout)
        right_layout.addWidget(self.filter_group)
        
        # Output Settings
        self.output_group = QGroupBox(tr("output_settings"))
        output_layout = QVBoxLayout()
        
        # Output Dir
        dir_layout = QHBoxLayout()
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText(tr("select_output_directory"))
        dir_layout.addWidget(self.output_edit)
        
        self.browse_btn = QPushButton("...")
        self.browse_btn.clicked.connect(self.select_output_dir)
        dir_layout.addWidget(self.browse_btn)
        output_layout.addLayout(dir_layout)
        
        # Export Mode
        self.mode_group = QButtonGroup()
        
        self.folder_radio = QRadioButton(tr("export_to_folder"))
        self.folder_radio.setChecked(True)
        self.mode_group.addButton(self.folder_radio)
        output_layout.addWidget(self.folder_radio)
        
        self.subfolder_cb = QCheckBox(tr("create_subfolder"))
        self.subfolder_cb.setChecked(False)
        output_layout.addWidget(self.subfolder_cb)
        
        self.zip_radio = QRadioButton(tr("export_to_zip"))
        self.mode_group.addButton(self.zip_radio)
        output_layout.addWidget(self.zip_radio)
        
        self.zip_radio.toggled.connect(lambda c: self.subfolder_cb.setEnabled(not c))
        
        self.output_group.setLayout(output_layout)
        right_layout.addWidget(self.output_group)
        
        right_layout.addStretch()
        
        # Process Button
        self.process_btn = QPushButton(tr("start_processing"))
        self.process_btn.setObjectName("PrimaryBtn")
        self.process_btn.clicked.connect(self.start_processing)
        self.process_btn.setEnabled(False)
        right_layout.addWidget(self.process_btn)
        
        # Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        right_layout.addWidget(self.progress_bar)
        
        layout.addLayout(right_layout, stretch=1)

    def update_quality_ui(self, format_text):
        is_png = format_text == "PNG"
        self.quality_widget.setVisible(not is_png)
        self.compress_widget.setVisible(is_png)

    def toggle_resize(self, checked):
        self.width_spin.setEnabled(checked)
        self.height_spin.setEnabled(checked)

    def add_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, tr("add_files"), "", 
            "Images (*.jpg *.jpeg *.png *.webp *.bmp *.tiff)"
        )
        if files:
            self.add_file_paths(files)

    def add_file_paths(self, paths):
        for path in paths:
            if path not in self.files:
                self.files.append(path)
                row = self.table.rowCount()
                self.table.insertRow(row)
                
                # Filename
                self.table.setItem(row, 0, QTableWidgetItem(os.path.basename(path)))
                
                # Size
                size_mb = os.path.getsize(path) / (1024 * 1024)
                self.table.setItem(row, 1, QTableWidgetItem(f"{size_mb:.2f} MB"))
                
                # New Size
                self.table.setItem(row, 2, QTableWidgetItem("--"))
                
                # Status
                self.table.setItem(row, 3, QTableWidgetItem(tr("waiting")))
        
        if self.files:
            self.process_btn.setEnabled(True)
            # Default output dir to first file's dir
            if not self.output_dir:
                self.output_dir = os.path.dirname(self.files[0])
                self.output_edit.setText(self.output_dir)

    def clear_list(self):
        self.files.clear()
        self.table.setRowCount(0)
        self.process_btn.setEnabled(False)

    def select_output_dir(self):
        path = QFileDialog.getExistingDirectory(self, tr("select_output_directory"))
        if path:
            self.output_dir = path
            self.output_edit.setText(path)

    def start_processing(self):
        if not self.files or not self.output_dir:
            return
            
        # Collect settings
        settings = {
            'target_format': self.format_combo.currentText().lower(),
            'quality': self.quality_slider.value(),
            'compress_level': self.compress_slider.value(),
            'resize_max_width': self.width_spin.value() if self.resize_cb.isChecked() else 0,
            'resize_max_height': self.height_spin.value() if self.resize_cb.isChecked() else 0,
            'min_size_mb': self.filter_spin.value() if self.filter_cb.isChecked() else 0
        }
        
        # UI State
        self.process_btn.setEnabled(False)
        self.add_files_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # Determine actual output dir
        out_dir = self.output_dir
        if self.subfolder_cb.isChecked() and not self.zip_radio.isChecked():
            out_dir = os.path.join(self.output_dir, "compressed_output")
            os.makedirs(out_dir, exist_ok=True)
            
        # Start Worker
        self.worker = CompressWorker(self.files, out_dir, settings)
        self.worker.progress.connect(self.update_progress)
        self.worker.file_finished.connect(self.on_file_finished)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def update_progress(self, current, total):
        self.progress_bar.setValue(int(current / total * 100))

    def on_file_finished(self, index, success, error, path, size):
        if success:
            if error == "skipped_size":
                self.table.setItem(index, 3, QTableWidgetItem(tr("skipped")))
            else:
                size_mb = size / (1024 * 1024)
                self.table.setItem(index, 2, QTableWidgetItem(f"{size_mb:.2f} MB"))
                self.table.setItem(index, 3, QTableWidgetItem(tr("success")))
        else:
            self.table.setItem(index, 3, QTableWidgetItem(tr("error") + ": " + error))

    def on_finished(self, output_paths):
        # Handle ZIP export
        if self.zip_radio.isChecked() and output_paths:
            zip_path = os.path.join(self.output_dir, "compressed_images.zip")
            ImageCompressor.create_zip(output_paths, zip_path)
            
            # Clean up individual files if needed (optional, here we keep them or delete?)
            # Usually users expect only the zip if they selected zip.
            # But our worker generated files in output_dir.
            # Let's delete them to be clean.
            for p in output_paths:
                try:
                    os.remove(p)
                except:
                    pass
            
            # Also remove the dir if we created a subfolder for temp use (not implemented in this simplified version)
            
        self.process_btn.setEnabled(True)
        self.add_files_btn.setEnabled(True)
        self.clear_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        QMessageBox.information(self, tr("success"), tr("operation_completed"))

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        paths = [u.toLocalFile() for u in urls if u.toLocalFile().lower().endswith(
            ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tiff')
        )]
        if paths:
            self.add_file_paths(paths)
            event.acceptProposedAction()

    def update_ui_text(self):
        """Update UI text for language switching"""
        self.header_label.setText(tr("image_compressor"))
        self.add_files_btn.setText(tr("add_files"))
        self.clear_btn.setText(tr("clear_workspace"))
        
        # Update table headers
        self.table.setHorizontalHeaderLabels([
            tr("filename"), tr("original_size"), tr("new_size"), tr("status")
        ])
        
        self.format_group.setTitle(tr("target_format"))
        self.quality_label.setText(tr("quality"))
        self.compress_label.setText(tr("compression_level"))
        
        self.resize_group.setTitle(tr("resize_image"))
        self.resize_cb.setText(tr("enable_resize"))
        self.width_label.setText(tr("max_width") + ":")
        self.height_label.setText(tr("max_height") + ":")
        
        self.filter_group.setTitle(tr("filter_settings"))
        self.filter_cb.setText(tr("process_only_larger_than"))
        
        self.output_group.setTitle(tr("output_settings"))
        self.output_edit.setPlaceholderText(tr("select_output_directory"))
        self.folder_radio.setText(tr("export_to_folder"))
        self.zip_radio.setText(tr("export_to_zip"))
        self.subfolder_cb.setText(tr("create_subfolder"))
        
        self.process_btn.setText(tr("start_processing"))
        
        # Update status in table
        for row in range(self.table.rowCount()):
            status_item = self.table.item(row, 3)
            if status_item:
                text = status_item.text()
                if text in ["Waiting", "等待中"]:
                    status_item.setText(tr("waiting"))
                elif text in ["Skipped", "已跳过"]:
                    status_item.setText(tr("skipped"))
                elif text in ["Success", "成功"]:
                    status_item.setText(tr("success"))

