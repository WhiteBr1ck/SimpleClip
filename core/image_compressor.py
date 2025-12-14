import os
import shutil
import zipfile
import tempfile
from PIL import Image
from typing import Tuple, Optional


class ImageCompressor:
    """
    图片压缩与转换器
    """
    
    @staticmethod
    def process_image(
        image_path: str,
        output_dir: str,
        target_format: str = 'original',
        quality: int = 80,
        compress_level: int = 6,
        resize_max_width: int = 0,
        resize_max_height: int = 0,
        min_size_mb: float = 0
    ) -> Tuple[bool, str, str, int]:
        """
        处理单张图片
        
        Args:
            image_path: 输入图片路径
            output_dir: 输出目录
            target_format: 目标格式 ('original', 'jpg', 'png', 'webp')
            quality: JPG/WebP 质量 (1-100)
            compress_level: PNG 压缩等级 (0-9)
            resize_max_width: 最大宽度 (0表示不限制)
            resize_max_height: 最大高度 (0表示不限制)
            min_size_mb: 最小处理大小(MB)，小于此值不处理
            
        Returns:
            (success, error_message, output_path, output_size)
        """
        try:
            # 检查文件大小过滤
            file_size_mb = os.path.getsize(image_path) / (1024 * 1024)
            if min_size_mb > 0 and file_size_mb < min_size_mb:
                return True, "skipped_size", "", 0
            
            img = Image.open(image_path)
            
            # 调整尺寸 (Resize)
            if resize_max_width > 0 or resize_max_height > 0:
                width, height = img.size
                new_width, new_height = width, height
                
                # 计算缩放比例
                if resize_max_width > 0 and new_width > resize_max_width:
                    ratio = resize_max_width / new_width
                    new_width = resize_max_width
                    new_height = int(new_height * ratio)
                
                if resize_max_height > 0 and new_height > resize_max_height:
                    ratio = resize_max_height / new_height
                    new_height = resize_max_height
                    new_width = int(new_width * ratio)
                
                if new_width != width or new_height != height:
                    img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # 确定输出格式
            original_ext = os.path.splitext(image_path)[1].lower().replace('.', '')
            if original_ext == 'jpeg': original_ext = 'jpg'
            
            if target_format == 'original':
                out_ext = original_ext
            else:
                out_ext = target_format
            
            # 构建输出路径
            base_name = os.path.splitext(os.path.basename(image_path))[0]
            output_path = os.path.join(output_dir, f"{base_name}.{out_ext}")
            
            # 避免覆盖原文件或已存在的文件
            if os.path.exists(output_path):
                counter = 1
                while True:
                    new_name = f"{base_name}_{counter}.{out_ext}"
                    new_output_path = os.path.join(output_dir, new_name)
                    if not os.path.exists(new_output_path):
                        output_path = new_output_path
                        break
                    counter += 1
            
            # 保存
            save_kwargs = {}
            
            # 格式特定处理
            if out_ext in ['jpg', 'jpeg']:
                if img.mode == 'RGBA':
                    # JPG不支持透明，转为RGB白色背景
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    background.paste(img, mask=img.split()[3])
                    img = background
                elif img.mode != 'RGB':
                    img = img.convert('RGB')
                
                save_kwargs['quality'] = quality
                
            elif out_ext == 'png':
                save_kwargs['compress_level'] = compress_level
                
            elif out_ext == 'webp':
                save_kwargs['quality'] = quality
                save_kwargs['method'] = 6  # 最慢但最好的压缩方法
            
            img.save(output_path, **save_kwargs)
            
            return True, "", output_path, os.path.getsize(output_path)
            
        except Exception as e:
            return False, str(e), "", 0

    @staticmethod
    def create_zip(files: list, output_path: str):
        """创建ZIP压缩包"""
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for file_path in files:
                if os.path.exists(file_path):
                    zf.write(file_path, os.path.basename(file_path))
