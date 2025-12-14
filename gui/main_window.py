import sys
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFrame, 
                             QStackedWidget, QButtonGroup, QLabel, QFileDialog, 
                             QPushButton, QComboBox, QCheckBox, QApplication)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon

from core.settings import settings
from core.translations import tr

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("app_title"))
        self.resize(1200, 800)
        
        self.init_ui()
        
        # Apply theme after UI is initialized
        self.update_theme()
        
    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # --- Sidebar ---
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(250)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(10, 20, 10, 20)
        sidebar_layout.setSpacing(10)
        
        # App Title in Sidebar
        self.app_title = QLabel(tr("app_title"))
        self.app_title.setObjectName("SidebarTitle")
        sidebar_layout.addWidget(self.app_title)
        
        # Sidebar Buttons
        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)
        
        self.btn_editor = self.create_sidebar_btn(tr("lossless_cut"), checked=True)
        self.btn_frame_extractor = self.create_sidebar_btn(tr("frame_extractor"))
        self.btn_crop = self.create_sidebar_btn(tr("video_crop"))
        self.btn_audio = self.create_sidebar_btn(tr("audio_processing"))
        self.btn_image_tools = self.create_sidebar_btn(tr("image_tools"))
        self.btn_gif = self.create_sidebar_btn(tr("gif_tools"))
        self.btn_settings = self.create_sidebar_btn(tr("settings"))
        
        sidebar_layout.addWidget(self.btn_editor)
        sidebar_layout.addWidget(self.btn_frame_extractor)
        sidebar_layout.addWidget(self.btn_crop)
        sidebar_layout.addWidget(self.btn_audio)
        sidebar_layout.addWidget(self.btn_image_tools)
        sidebar_layout.addWidget(self.btn_gif)
        sidebar_layout.addWidget(self.btn_settings)
        
        sidebar_layout.addStretch()
        
        # Version Info
        version_label = QLabel("v1.0.0")
        version_label.setStyleSheet("color: #555; padding-left: 10px;")
        sidebar_layout.addWidget(version_label)
        
        main_layout.addWidget(self.sidebar)
        
        # --- Content Area ---
        content_area = QFrame()
        content_area.setObjectName("ContentArea")
        content_layout = QVBoxLayout(content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        
        self.stack = QStackedWidget()
        
        # Import widgets after QApplication exists
        from gui.editor_widget import VideoEditorWidget
        from gui.frame_extractor_widget import FrameExtractorWidget
        from gui.crop_widget import VideoCropWidget
        from gui.audio_processor_widget import AudioProcessorWidget
        from gui.image_tools_widget import ImageToolsWidget
        from gui.gif_widget import GifWidget
        
        # Page 1: Editor
        self.editor_page = VideoEditorWidget()
        self.stack.addWidget(self.editor_page)
        
        # Page 2: Frame Extractor
        self.frame_extractor_page = FrameExtractorWidget()
        self.stack.addWidget(self.frame_extractor_page)
        
        # Page 3: Crop
        self.crop_page = VideoCropWidget()
        self.stack.addWidget(self.crop_page)
        
        # Page 4: Audio Processing
        self.audio_page = AudioProcessorWidget()
        self.stack.addWidget(self.audio_page)
        
        # Page 5: Image Tools (Split + Compress)
        self.image_tools_page = ImageToolsWidget()
        self.stack.addWidget(self.image_tools_page)
        
        # Page 6: GIF Tools
        self.gif_page = GifWidget()
        self.stack.addWidget(self.gif_page)
        
        # Page 7: Settings
        self.settings_page = self.create_settings_page()
        self.stack.addWidget(self.settings_page)
        
        content_layout.addWidget(self.stack)
        main_layout.addWidget(content_area)
        
        # Connect sidebar buttons to stack pages
        self.btn_editor.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.btn_frame_extractor.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        self.btn_crop.clicked.connect(lambda: self.stack.setCurrentIndex(2))
        self.btn_audio.clicked.connect(lambda: self.stack.setCurrentIndex(3))
        self.btn_image_tools.clicked.connect(lambda: self.stack.setCurrentIndex(4))
        self.btn_gif.clicked.connect(lambda: self.stack.setCurrentIndex(5))
        self.btn_settings.clicked.connect(lambda: self.stack.setCurrentIndex(6))
        
        # Ensure editor is selected by default
        self.btn_editor.setChecked(True)
        
    def create_sidebar_btn(self, text, checked=False):
        btn = QPushButton(text)
        btn.setObjectName("SidebarBtn")
        btn.setCheckable(True)
        btn.setChecked(checked)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_group.addButton(btn)
        return btn

    def create_settings_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        self.settings_title = QLabel(tr("settings"))
        self.settings_title.setStyleSheet("font-size: 24px; font-weight: bold; margin-bottom: 20px;")
        layout.addWidget(self.settings_title)
        
        # Theme Setting
        theme_layout = QHBoxLayout()
        self.theme_label = QLabel(tr("theme") + ":")
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Light", "Dark"])
        self.theme_combo.setCurrentText(settings.get("theme"))
        self.theme_combo.currentTextChanged.connect(self.on_theme_changed)
        theme_layout.addWidget(self.theme_label)
        theme_layout.addWidget(self.theme_combo)
        theme_layout.addStretch()
        layout.addLayout(theme_layout)
        
        # Language Setting
        lang_layout = QHBoxLayout()
        self.lang_label = QLabel(tr("language") + ":")
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["English", "Chinese"])
        self.lang_combo.setCurrentText(settings.get("language"))
        self.lang_combo.currentTextChanged.connect(self.on_language_changed)
        lang_layout.addWidget(self.lang_label)
        lang_layout.addWidget(self.lang_combo)
        lang_layout.addStretch()
        layout.addLayout(lang_layout)
        
        # Output Settings
        layout.addSpacing(20)
        
        # --- Lossless Cut Settings ---
        self.editor_group = QFrame()
        self.editor_group.setObjectName("SettingsGroup")
        self.editor_group.setStyleSheet("QFrame#SettingsGroup { border: 1px solid #ddd; border-radius: 8px; padding: 15px; background: #fff; }")
        editor_layout = QVBoxLayout(self.editor_group)
        
        self.editor_title = QLabel(tr("lossless_cut_settings"))
        self.editor_title.setStyleSheet("font-weight: bold; font-size: 16px; color: #333;")
        editor_layout.addWidget(self.editor_title)
        editor_layout.addSpacing(10)
        
        self.editor_source_cb = QCheckBox(tr("save_to_source"))
        self.editor_source_cb.setChecked(settings.get("editor_save_source"))
        self.editor_source_cb.stateChanged.connect(self.on_editor_source_changed)
        editor_layout.addWidget(self.editor_source_cb)
        
        editor_default_layout = QHBoxLayout()
        self.editor_default_cb = QCheckBox(tr("use_default_folder"))
        self.editor_default_cb.setChecked(settings.get("editor_use_default"))
        self.editor_default_cb.stateChanged.connect(self.on_editor_default_changed)
        
        self.editor_path_lbl = QLabel(settings.get("editor_default_path") or "Not set")
        self.editor_path_lbl.setStyleSheet("color: #666; font-style: italic;")
        
        self.editor_browse_btn = QPushButton(tr("browse"))
        self.editor_browse_btn.clicked.connect(self.on_editor_browse)
        self.editor_browse_btn.setEnabled(self.editor_default_cb.isChecked())
        
        editor_default_layout.addWidget(self.editor_default_cb)
        editor_default_layout.addWidget(self.editor_path_lbl)
        editor_default_layout.addWidget(self.editor_browse_btn)
        editor_default_layout.addStretch()
        editor_layout.addLayout(editor_default_layout)
        
        layout.addWidget(self.editor_group)
        layout.addSpacing(20)
        
        # --- Frame Extractor Settings ---
        self.extractor_group = QFrame()
        self.extractor_group.setObjectName("SettingsGroup")
        self.extractor_group.setStyleSheet("QFrame#SettingsGroup { border: 1px solid #ddd; border-radius: 8px; padding: 15px; background: #fff; }")
        extractor_layout = QVBoxLayout(self.extractor_group)
        
        self.extractor_title = QLabel(tr("frame_extractor_settings"))
        self.extractor_title.setStyleSheet("font-weight: bold; font-size: 16px; color: #333;")
        extractor_layout.addWidget(self.extractor_title)
        extractor_layout.addSpacing(10)
        
        self.extractor_source_cb = QCheckBox(tr("save_to_source"))
        self.extractor_source_cb.setChecked(settings.get("extractor_save_source"))
        self.extractor_source_cb.stateChanged.connect(self.on_extractor_source_changed)
        extractor_layout.addWidget(self.extractor_source_cb)
        
        extractor_default_layout = QHBoxLayout()
        self.extractor_default_cb = QCheckBox(tr("use_default_folder"))
        self.extractor_default_cb.setChecked(settings.get("extractor_use_default"))
        self.extractor_default_cb.stateChanged.connect(self.on_extractor_default_changed)
        
        self.extractor_path_lbl = QLabel(settings.get("extractor_default_path") or "Not set")
        self.extractor_path_lbl.setStyleSheet("color: #666; font-style: italic;")
        
        self.extractor_browse_btn = QPushButton(tr("browse"))
        self.extractor_browse_btn.clicked.connect(self.on_extractor_browse)
        self.extractor_browse_btn.setEnabled(self.extractor_default_cb.isChecked())
        
        extractor_default_layout.addWidget(self.extractor_default_cb)
        extractor_default_layout.addWidget(self.extractor_path_lbl)
        extractor_default_layout.addWidget(self.extractor_browse_btn)
        extractor_default_layout.addStretch()
        extractor_layout.addLayout(extractor_default_layout)
        
        layout.addWidget(self.extractor_group)
        
        layout.addSpacing(20)
        self.restart_label = QLabel(tr("restart_required"))
        self.restart_label.setStyleSheet("color: #888; font-style: italic;")
        layout.addWidget(self.restart_label)
        
        layout.addStretch()
        return page

    def on_theme_changed(self, text):
        settings.set("theme", text)
        self.update_theme()
        
    def on_language_changed(self, text):
        settings.set("language", text)
        self.update_ui_text()
        
    def update_theme(self):
        from gui.styles import get_current_theme
        # Apply to global application to ensure dialogs are styled
        app = QApplication.instance()
        if app:
            app.setStyleSheet(get_current_theme())
        else:
            self.setStyleSheet(get_current_theme())

    def on_editor_source_changed(self, state):
        checked = state == Qt.CheckState.Checked.value
        settings.set("editor_save_source", checked)
        if checked:
            self.editor_default_cb.setChecked(False)
            
    def on_editor_default_changed(self, state):
        checked = state == Qt.CheckState.Checked.value
        settings.set("editor_use_default", checked)
        self.editor_browse_btn.setEnabled(checked)
        if checked:
            self.editor_source_cb.setChecked(False)
            
    def on_editor_browse(self):
        folder = QFileDialog.getExistingDirectory(self, tr("select_folder"))
        if folder:
            settings.set("editor_default_path", folder)
            self.editor_path_lbl.setText(folder)
            
    def on_extractor_source_changed(self, state):
        checked = state == Qt.CheckState.Checked.value
        settings.set("extractor_save_source", checked)
        if checked:
            self.extractor_default_cb.setChecked(False)
            
    def on_extractor_default_changed(self, state):
        checked = state == Qt.CheckState.Checked.value
        settings.set("extractor_use_default", checked)
        self.extractor_browse_btn.setEnabled(checked)
        if checked:
            self.extractor_source_cb.setChecked(False)
            
    def on_extractor_browse(self):
        folder = QFileDialog.getExistingDirectory(self, tr("select_folder"))
        if folder:
            settings.set("extractor_default_path", folder)
            self.extractor_path_lbl.setText(folder)
        
    def update_ui_text(self):
        # Main window
        self.setWindowTitle(tr("app_title"))
        self.app_title.setText(tr("app_title"))
        
        # Sidebar buttons
        self.btn_editor.setText(tr("lossless_cut"))
        self.btn_frame_extractor.setText(tr("frame_extractor"))
        self.btn_crop.setText(tr("video_crop"))
        self.btn_audio.setText(tr("audio_processing"))
        self.btn_image_tools.setText(tr("image_tools"))
        self.btn_gif.setText(tr("gif_tools"))
        self.btn_settings.setText(tr("settings"))
        
        # Settings page
        self.settings_title.setText(tr("settings"))
        self.theme_label.setText(tr("theme") + ":")
        self.lang_label.setText(tr("language") + ":")
        self.restart_label.setText(tr("restart_required"))
        
        self.editor_title.setText(tr("lossless_cut_settings"))
        self.editor_source_cb.setText(tr("save_to_source"))
        self.editor_default_cb.setText(tr("use_default_folder"))
        self.editor_browse_btn.setText(tr("browse"))
        
        self.extractor_title.setText(tr("frame_extractor_settings"))
        self.extractor_source_cb.setText(tr("save_to_source"))
        self.extractor_default_cb.setText(tr("use_default_folder"))
        self.extractor_default_cb.setText(tr("use_default_folder"))
        self.extractor_browse_btn.setText(tr("browse"))
        
        # Update child widgets
        try:
            self.editor_page.update_ui_text()
        except Exception as e:
            print(f"Error updating editor UI text: {e}")
            
        try:
            self.frame_extractor_page.update_ui_text()
        except Exception as e:
            print(f"Error updating extractor UI text: {e}")
            
        try:
            self.crop_page.update_ui_text()
        except Exception as e:
            print(f"Error updating crop UI text: {e}")
            
        try:
            self.audio_page.update_ui_text()
        except Exception as e:
            print(f"Error updating audio UI text: {e}")
            
        try:
            self.image_tools_page.update_ui_text()
        except Exception as e:
            print(f"Error updating image tools UI text: {e}")
            
        try:
            self.gif_page.update_ui_text()
        except Exception as e:
            print(f"Error updating GIF UI text: {e}")

