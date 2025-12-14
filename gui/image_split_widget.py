import os
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QLabel, QFileDialog, QMessageBox, QRadioButton,
                             QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
                             QButtonGroup, QGroupBox, QProgressBar, QLineEdit, QCheckBox,
                             QMenu)
from PyQt6.QtGui import QAction
from PyQt6.QtCore import Qt, QRectF, QLineF, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QPixmap, QBrush, QPainterPath
from typing import List, Tuple, Optional

from core.translations import tr
from core.image_splitter import ImageSplitter


class SplitLine:
    """分割线数据类"""
    def __init__(self, position: int, is_horizontal: bool):
        self.position = position  # Y坐标(横线) 或 X坐标(竖线)
        self.is_horizontal = is_horizontal
    
    def __repr__(self):
        line_type = "H" if self.is_horizontal else "V"
        return f"SplitLine({line_type}, {self.position})"


class ImageSplitOverlay(QWidget):
    """图片分割线覆盖层"""
    
    HANDLE_SIZE = 18
    LINE_COLOR = QColor(0, 200, 0)
    SELECTED_COLOR = QColor(255, 100, 0)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.image_width = 0
        self.image_height = 0
        
        self.h_lines = []  # List of y positions
        self.v_lines = []  # List of x positions
        
        self.selected_line = None  # (type, index) where type is 'h' or 'v'
        self.dragging = False
        self.drag_start_pos = None
        
        # Undo/Redo
        self.history = []
        self.history_index = -1
        
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        
        # Make background transparent so image shows through
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    
    def set_image_size(self, width: int, height: int):
        """设置图片尺寸"""
        self.image_width = width
        self.image_height = height
        self.resize(width, height)
    
    def clear_all(self):
        """清除所有线条"""
        self.h_lines.clear()
        self.v_lines.clear()
        self.selected_line = None
        self.save_state()
        self.update()
    
    def apply_preset(self, rows: int, cols: int):
        """应用预设分割"""
        self.h_lines.clear()
        self.v_lines.clear()
        
        # 添加横线 (rows-1 条)
        for i in range(1, rows):
            y = int(self.image_height * i / rows)
            self.h_lines.append(y)
        
        # 添加竖线 (cols-1 条)
        for i in range(1, cols):
            x = int(self.image_width * i / cols)
            self.v_lines.append(x)
        
        self.save_state()
        self.update()
    
    def add_h_line(self):
        """添加横线（在最大间隙中间）"""
        if self.image_height > 0:
            # 找到最大间隙
            splits = [0] + sorted(self.h_lines) + [self.image_height]
            max_gap = 0
            insert_y = self.image_height // 2
            
            for i in range(len(splits) - 1):
                gap = splits[i+1] - splits[i]
                if gap > max_gap:
                    max_gap = gap
                    insert_y = splits[i] + gap // 2
            
            self.h_lines.append(insert_y)
            self.save_state()
            self.update()
    
    def add_v_line(self):
        """添加竖线（在最大间隙中间）"""
        if self.image_width > 0:
            # 找到最大间隙
            splits = [0] + sorted(self.v_lines) + [self.image_width]
            max_gap = 0
            insert_x = self.image_width // 2
            
            for i in range(len(splits) - 1):
                gap = splits[i+1] - splits[i]
                if gap > max_gap:
                    max_gap = gap
                    insert_x = splits[i] + gap // 2
            
            self.v_lines.append(insert_x)
            self.save_state()
            self.update()
    
    def delete_selected(self):
        """删除选中的线"""
        if self.selected_line:
            line_type, index = self.selected_line
            if line_type == 'h' and 0 <= index < len(self.h_lines):
                self.h_lines.pop(index)
            elif line_type == 'v' and 0 <= index < len(self.v_lines):
                self.v_lines.pop(index)
            self.selected_line = None
            self.save_state()
            self.update()
    
    def get_grid_size(self) -> Tuple[int, int, int]:
        """获取网格大小 (rows, cols, total)"""
        rows = len(self.h_lines) + 1
        cols = len(self.v_lines) + 1
        return rows, cols, rows * cols
    
    # Undo/Redo
    def save_state(self):
        """保存当前状态"""
        # 删除当前位置之后的历史
        self.history = self.history[:self.history_index + 1]
        
        # 保存新状态
        state = {
            'h_lines': self.h_lines.copy(),
            'v_lines': self.v_lines.copy()
        }
        self.history.append(state)
        self.history_index += 1
        
        # 限制历史记录数量
        if len(self.history) > 50:
            self.history.pop(0)
            self.history_index -= 1
    
    def undo(self):
        """撤销"""
        if self.history_index > 0:
            self.history_index -= 1
            self.restore_state()
    
    def redo(self):
        """重做"""
        if self.history_index < len(self.history) - 1:
            self.history_index += 1
            self.restore_state()
    
    def restore_state(self):
        """恢复状态"""
        if 0 <= self.history_index < len(self.history):
            state = self.history[self.history_index]
            self.h_lines = state['h_lines'].copy()
            self.v_lines = state['v_lines'].copy()
            self.selected_line = None
            self.update()
    
    def can_undo(self) -> bool:
        return self.history_index > 0
    
    def can_redo(self) -> bool:
        return self.history_index < len(self.history) - 1
    
    # Mouse events
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.pos()
            
            # 检查是否点击了某条线
            clicked_line = self.get_line_at(pos)
            if clicked_line:
                self.selected_line = clicked_line
                self.dragging = True
                self.drag_start_pos = pos
                self.update()
            else:
                self.selected_line = None
                self.update()
    
    def mouseMoveEvent(self, event):
        pos = event.pos()
        
        if self.dragging and self.selected_line:
            line_type, index = self.selected_line
            
            if line_type == 'h':
                # 横线，限制在图片高度范围内
                new_y = max(0, min(pos.y(), self.image_height))
                if 0 <= index < len(self.h_lines):
                    self.h_lines[index] = new_y
            else:  # 'v'
                # 竖线，限制在图片宽度范围内
                new_x = max(0, min(pos.x(), self.image_width))
                if 0 <= index < len(self.v_lines):
                    self.v_lines[index] = new_x
            
            self.update()
        else:
            # 更新光标
            if self.get_line_at(pos):
                self.setCursor(Qt.CursorShape.SizeAllCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
    
    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.dragging:
            self.dragging = False
            self.save_state()
    
    def contextMenuEvent(self, event):
        """右键菜单"""
        pos = event.pos()
        line = self.get_line_at(pos)
        
        if line:
            self.selected_line = line
            self.update()
            
            menu = QMenu(self)
            delete_action = QAction(tr("delete_line"), self)
            delete_action.triggered.connect(self.delete_selected)
            menu.addAction(delete_action)
            menu.exec(event.globalPos())
    
    def get_line_at(self, pos: QPointF) -> Optional[Tuple[str, int]]:
        """获取点击位置的线条"""
        tolerance = 5
        
        # 检查横线
        for i, y in enumerate(self.h_lines):
            if abs(pos.y() - y) < tolerance:
                return ('h', i)
        
        # 检查竖线  
        for i, x in enumerate(self.v_lines):
            if abs(pos.x() - x) < tolerance:
                return ('v', i)
        
        return None
    
    def paintEvent(self, event):
        """绘制分割线"""
        if self.image_width == 0 or self.image_height == 0:
            return
        
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 绘制横线
        for i, y in enumerate(self.h_lines):
            is_selected = self.selected_line == ('h', i)
            color = self.SELECTED_COLOR if is_selected else self.LINE_COLOR
            pen = QPen(color, 6 if is_selected else 4)
            painter.setPen(pen)
            
            painter.drawLine(0, y, self.image_width, y)
            
            # 绘制手柄
            self.draw_handle(painter, self.image_width // 2, y, color)
        
        # 绘制竖线
        for i, x in enumerate(self.v_lines):
            is_selected = self.selected_line == ('v', i)
            color = self.SELECTED_COLOR if is_selected else self.LINE_COLOR
            pen = QPen(color, 6 if is_selected else 4)
            painter.setPen(pen)
            
            painter.drawLine(x, 0, x, self.image_height)
            
            # 绘制手柄
            self.draw_handle(painter, x, self.image_height // 2, color)
    
    def draw_handle(self, painter: QPainter, x: int, y: int, color: QColor):
        """绘制拖动手柄"""
        painter.setBrush(QBrush(color))
        painter.setPen(QPen(Qt.GlobalColor.white, 1))
        painter.drawEllipse(QPointF(x, y), self.HANDLE_SIZE // 2, self.HANDLE_SIZE // 2)


class ImageSplitWidget(QWidget):
    """图片分割主组件"""
    
    def __init__(self):
        super().__init__()
        self.image_path = None
        self.output_dir = ""
        
        self.init_ui()
        self.setAcceptDrops(True)
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        # Header
        self.header_label = QLabel(tr("image_split"))
        self.header_label.setObjectName("HeaderLabel")
        layout.addWidget(self.header_label)
        
        # Top buttons
        top_layout = QHBoxLayout()
        
        self.select_btn = QPushButton(tr("select_image"))
        self.select_btn.clicked.connect(self.select_image)
        top_layout.addWidget(self.select_btn)
        
        self.clear_workspace_btn = QPushButton(tr("clear_workspace"))
        self.clear_workspace_btn.clicked.connect(self.clear_workspace)
        top_layout.addWidget(self.clear_workspace_btn)
        
        self.undo_btn = QPushButton(tr("undo"))
        self.undo_btn.clicked.connect(self.undo)
        self.undo_btn.setEnabled(False)
        top_layout.addWidget(self.undo_btn)
        
        self.redo_btn = QPushButton(tr("redo"))
        self.redo_btn.clicked.connect(self.redo)
        self.redo_btn.setEnabled(False)
        top_layout.addWidget(self.redo_btn)
        
        top_layout.addStretch()
        layout.addLayout(top_layout)
        
        # Preset buttons
        self.preset_group = QGroupBox(tr("quick_split"))
        preset_layout = QHBoxLayout()
        
        for size in [3, 4, 5, 6]:
            btn = QPushButton(f"{size}×{size}")
            btn.clicked.connect(lambda checked, s=size: self.apply_preset(s, s))
            preset_layout.addWidget(btn)
        
        self.preset_group.setLayout(preset_layout)
        layout.addWidget(self.preset_group)
        
        # Manual controls
        self.manual_group = QGroupBox(tr("manual_adjust"))
        manual_layout = QHBoxLayout()
        
        self.add_h_btn = QPushButton(tr("add_h_line"))
        self.add_h_btn.clicked.connect(self.add_h_line)
        manual_layout.addWidget(self.add_h_btn)
        
        self.add_v_btn = QPushButton(tr("add_v_line"))
        self.add_v_btn.clicked.connect(self.add_v_line)
        manual_layout.addWidget(self.add_v_btn)
        
        self.delete_btn = QPushButton(tr("delete_selected"))
        self.delete_btn.clicked.connect(self.delete_selected)
        manual_layout.addWidget(self.delete_btn)
        
        self.clear_btn = QPushButton(tr("clear_all_lines"))
        self.clear_btn.clicked.connect(self.clear_all)
        manual_layout.addWidget(self.clear_btn)
        
        self.manual_group.setLayout(manual_layout)
        layout.addWidget(self.manual_group)
        
        # Image view
        self.graphics_view = QGraphicsView()
        self.graphics_view.setMinimumHeight(400)
        self.scene = QGraphicsScene()
        self.graphics_view.setScene(self.scene)
        
        self.image_item = None
        self.overlay = ImageSplitOverlay()
        self.overlay_proxy = self.scene.addWidget(self.overlay)
        self.overlay_proxy.setVisible(False)
        
        layout.addWidget(self.graphics_view)
        
        # Preview info
        self.preview_label = QLabel(tr("no_image_loaded"))
        layout.addWidget(self.preview_label)
        
        # Output format
        format_layout = QHBoxLayout()
        self.format_label = QLabel(tr("output_format") + ":")
        format_layout.addWidget(self.format_label)
        
        self.format_group = QButtonGroup()
        
        self.jpg_radio = QRadioButton("JPG")
        self.jpg_radio.setChecked(True)
        self.format_group.addButton(self.jpg_radio, 0)
        format_layout.addWidget(self.jpg_radio)
        
        self.png_radio = QRadioButton("PNG")
        self.format_group.addButton(self.png_radio, 1)
        format_layout.addWidget(self.png_radio)
        
        format_layout.addStretch()
        layout.addLayout(format_layout)
        
        # Export mode
        export_mode_layout = QHBoxLayout()
        self.export_mode_label = QLabel(tr("export_mode") + ":")
        export_mode_layout.addWidget(self.export_mode_label)
        
        self.export_mode_group = QButtonGroup()
        
        self.folder_radio = QRadioButton(tr("export_to_folder"))
        self.folder_radio.setChecked(True)
        self.export_mode_group.addButton(self.folder_radio, 0)
        export_mode_layout.addWidget(self.folder_radio)
        
        self.zip_radio = QRadioButton(tr("export_to_zip"))
        self.export_mode_group.addButton(self.zip_radio, 1)
        export_mode_layout.addWidget(self.zip_radio)
        
        self.subfolder_cb = QCheckBox(tr("create_subfolder"))
        self.subfolder_cb.setChecked(True)
        export_mode_layout.addWidget(self.subfolder_cb)
        
        # Disable subfolder checkbox when ZIP is selected
        self.zip_radio.toggled.connect(lambda checked: self.subfolder_cb.setEnabled(not checked))
        
        export_mode_layout.addStretch()
        layout.addLayout(export_mode_layout)
        
        # Output directory
        output_layout = QHBoxLayout()
        self.output_label = QLabel(tr("output_directory"))
        output_layout.addWidget(self.output_label)
        
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText(tr("not_selected"))
        output_layout.addWidget(self.output_edit, stretch=1)
        
        self.output_btn = QPushButton(tr("browse"))
        self.output_btn.clicked.connect(self.select_output_dir)
        output_layout.addWidget(self.output_btn)
        
        layout.addLayout(output_layout)
        
        # Progress
        self.progress_label = QLabel("")
        layout.addWidget(self.progress_label)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # Export button
        self.export_btn = QPushButton(tr("export_all"))
        self.export_btn.setObjectName("PrimaryBtn")
        self.export_btn.clicked.connect(self.export_images)
        self.export_btn.setEnabled(False)
        layout.addWidget(self.export_btn)
    
    def select_image(self):
        """选择图片"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            tr("select_image"),
            "",
            "Image Files (*.jpg *.jpeg *.png *.bmp *.gif *.webp)"
        )
        
        if file_path:
            self.load_image(file_path)
    
    def load_image(self, file_path: str):
        """加载图片"""
        try:
            pixmap = QPixmap(file_path)
            if pixmap.isNull():
                QMessageBox.warning(self, tr("error"), tr("failed_to_load_image"))
                return
            
            self.image_path = file_path
            
            # 清空场景
            self.scene.clear()
            
            # 添加图片
            self.image_item = self.scene.addPixmap(pixmap)
            
            # 设置overlay
            self.overlay = ImageSplitOverlay()
            self.overlay.set_image_size(pixmap.width(), pixmap.height())
            self.overlay_proxy = self.scene.addWidget(self.overlay)
            self.overlay_proxy.setPos(0, 0)
            self.overlay_proxy.setVisible(True)
            
            # 适应视图
            self.graphics_view.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
            
            # 设置默认输出目录
            if not self.output_dir:
                self.output_dir = os.path.dirname(file_path)
                self.output_edit.setText(self.output_dir)
            
            self.export_btn.setEnabled(True)
            self.update_preview()
            
        except Exception as e:
            QMessageBox.warning(self, tr("error"), str(e))
    
    def clear_workspace(self):
        """清空工作区"""
        self.image_path = None
        self.scene.clear()
        self.image_item = None
        self.overlay = None
        self.preview_label.setText(tr("no_image_loaded"))
        self.export_btn.setEnabled(False)
        self.undo_btn.setEnabled(False)
        self.redo_btn.setEnabled(False)
    
    def select_output_dir(self):
        """选择输出目录"""
        dir_path = QFileDialog.getExistingDirectory(
            self,
            tr("select_output_directory"),
            self.output_dir if self.output_dir else ""
        )
        
        if dir_path:
            self.output_dir = dir_path
            self.output_edit.setText(dir_path)
    
    def apply_preset(self, rows: int, cols: int):
        """应用预设"""
        if self.overlay:
            self.overlay.apply_preset(rows, cols)
            self.update_preview()
            self.update_undo_redo_buttons()
    
    def add_h_line(self):
        """添加横线"""
        if self.overlay:
            self.overlay.add_h_line()
            self.update_preview()
            self.update_undo_redo_buttons()
    
    def add_v_line(self):
        """添加竖线"""
        if self.overlay:
            self.overlay.add_v_line()
            self.update_preview()
            self.update_undo_redo_buttons()
    
    def delete_selected(self):
        """删除选中"""
        if self.overlay:
            self.overlay.delete_selected()
            self.update_preview()
            self.update_undo_redo_buttons()
    
    def clear_all(self):
        """清除所有"""
        if self.overlay:
            self.overlay.clear_all()
            self.update_preview()
            self.update_undo_redo_buttons()
    
    def undo(self):
        """撤销"""
        if self.overlay:
            self.overlay.undo()
            self.update_preview()
            self.update_undo_redo_buttons()
    
    def redo(self):
        """重做"""
        if self.overlay:
            self.overlay.redo()
            self.update_preview()
            self.update_undo_redo_buttons()
    
    def update_undo_redo_buttons(self):
        """更新撤销/重做按钮状态"""
        if self.overlay:
            self.undo_btn.setEnabled(self.overlay.can_undo())
            self.redo_btn.setEnabled(self.overlay.can_redo())
    
    def update_preview(self):
        """更新预览信息"""
        if self.overlay:
            rows, cols, total = self.overlay.get_grid_size()
            self.preview_label.setText(
                f"{tr('preview')}: {rows}{tr('rows')} × {cols}{tr('cols')} = {total}{tr('images')}"
            )
    
    def export_images(self):
        """导出图片"""
        if not self.image_path:
            QMessageBox.warning(self, tr("warning"), tr("please_select_image"))
            return
        
        if not self.output_dir:
            QMessageBox.warning(self, tr("warning"), tr("please_select_output_dir"))
            return
        
        if not self.overlay:
            return
        
        # 获取选项
        output_format = 'jpg' if self.jpg_radio.isChecked() else 'png'
        as_zip = self.zip_radio.isChecked()
        create_subfolder = self.subfolder_cb.isChecked() and not as_zip
        
        # 显示进度
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # 不确定进度
        self.progress_label.setText(tr("processing"))
        self.export_btn.setEnabled(False)
        
        # 执行分割
        success, error, count = ImageSplitter.split_image(
            self.image_path,
            self.overlay.h_lines,
            self.overlay.v_lines,
            self.output_dir,
            output_format,
            create_subfolder=create_subfolder,
            as_zip=as_zip
        )
        
        # 隐藏进度
        self.progress_bar.setVisible(False)
        self.export_btn.setEnabled(True)
        
        if success:
            QMessageBox.information(
                self,
                tr("success"),
                f"{tr('export_success')}\n{tr('total')}: {count} {tr('images')}"
            )
            self.progress_label.setText(f"{tr('export_success')} ({count})")
        else:
            QMessageBox.warning(self, tr("error"), f"{tr('export_failed')}\n{error}")
            self.progress_label.setText(tr("export_failed"))
    
    def dragEnterEvent(self, event):
        """拖入事件"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
    
    def dropEvent(self, event):
        """拖放事件"""
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            if file_path.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp')):
                self.load_image(file_path)
                event.acceptProposedAction()
    def update_ui_text(self):
        """Update UI text for language switching"""
        self.header_label.setText(tr("image_split"))
        self.select_btn.setText(tr("select_image"))
        self.clear_workspace_btn.setText(tr("clear_workspace"))
        self.undo_btn.setText(tr("undo"))
        self.redo_btn.setText(tr("redo"))
        
        self.preset_group.setTitle(tr("quick_split"))
        self.manual_group.setTitle(tr("manual_adjust"))
        
        self.add_h_btn.setText(tr("add_h_line"))
        self.add_v_btn.setText(tr("add_v_line"))
        self.delete_btn.setText(tr("delete_selected"))
        self.clear_btn.setText(tr("clear_all_lines"))
        
        if not self.image_path:
            self.preview_label.setText(tr("no_image_loaded"))
        else:
            self.update_preview()
            
        self.format_label.setText(tr("output_format") + ":")
        self.export_mode_label.setText(tr("export_mode") + ":")
        self.folder_radio.setText(tr("export_to_folder"))
        self.zip_radio.setText(tr("export_to_zip"))
        self.subfolder_cb.setText(tr("create_subfolder"))
        
        self.output_label.setText(tr("output_directory"))
        self.output_edit.setPlaceholderText(tr("not_selected"))
        self.output_btn.setText(tr("browse"))
        
        self.export_btn.setText(tr("export_all"))
