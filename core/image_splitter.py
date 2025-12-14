import os
import shutil
import zipfile
import tempfile
from PIL import Image
from typing import List, Tuple


class ImageSplitter:
    """
    图片分割器 - 根据横线和竖线切割图片
    """
    
    @staticmethod
    def split_image(
        image_path: str,
        h_lines: List[int],
        v_lines: List[int],
        output_dir: str,
        output_format: str = 'jpg',
        quality: int = 95,
        create_subfolder: bool = False,
        as_zip: bool = False
    ) -> Tuple[bool, str, int]:
        """
        分割图片并保存
        
        Args:
            image_path: 输入图片路径
            h_lines: 横线Y坐标列表
            v_lines: 竖线X坐标列表
            output_dir: 输出目录
            output_format: 输出格式 ('jpg' 或 'png')
            quality: JPG质量 (1-100)
            create_subfolder: 是否创建子文件夹
            as_zip: 是否导出为ZIP压缩包
            
        Returns:
            (success, error_message, count) - 是否成功，错误信息，生成文件数
        """
        temp_dir = None
        try:
            # 打开图片
            img = Image.open(image_path)
            width, height = img.size
            
            # 构建分割点（添加边界）
            h_splits = [0] + sorted(h_lines) + [height]
            v_splits = [0] + sorted(v_lines) + [width]
            
            # 获取原文件名（不含扩展名）
            base_name = os.path.splitext(os.path.basename(image_path))[0]
            
            # 确定实际保存目录
            save_dir = output_dir
            
            if as_zip:
                # 如果是ZIP模式，先保存到临时目录
                temp_dir = tempfile.mkdtemp()
                save_dir = temp_dir
            elif create_subfolder:
                # 如果需要创建子文件夹
                save_dir = os.path.join(output_dir, f"{base_name}_split")
                os.makedirs(save_dir, exist_ok=True)
            else:
                # 确保输出目录存在
                os.makedirs(output_dir, exist_ok=True)
            
            # 生成所有切割块
            count = 0
            generated_files = []
            
            for row_idx in range(len(h_splits) - 1):
                for col_idx in range(len(v_splits) - 1):
                    # 定义切割区域 (left, upper, right, lower)
                    box = (
                        v_splits[col_idx],
                        h_splits[row_idx],
                        v_splits[col_idx + 1],
                        h_splits[row_idx + 1]
                    )
                    
                    # 切割图片
                    cropped = img.crop(box)
                    
                    # 生成输出文件名
                    output_name = f"{base_name}_split_{row_idx+1}_{col_idx+1}.{output_format}"
                    output_path = os.path.join(save_dir, output_name)
                    
                    # 保存
                    if output_format.lower() == 'jpg' or output_format.lower() == 'jpeg':
                        # JPG不支持透明度，如果是RGBA转换为RGB
                        if cropped.mode == 'RGBA':
                            # 创建白色背景
                            background = Image.new('RGB', cropped.size, (255, 255, 255))
                            background.paste(cropped, mask=cropped.split()[3])  # 使用alpha通道作为mask
                            background.save(output_path, 'JPEG', quality=quality)
                        else:
                            cropped.save(output_path, 'JPEG', quality=quality)
                    else:
                        # PNG保留透明度
                        cropped.save(output_path, 'PNG')
                    
                    generated_files.append(output_path)
                    count += 1
            
            # 如果是ZIP模式，打包并移动
            if as_zip:
                zip_name = f"{base_name}_split.zip"
                zip_path = os.path.join(output_dir, zip_name)
                
                with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                    for file_path in generated_files:
                        zf.write(file_path, os.path.basename(file_path))
                
                # 清理临时目录
                shutil.rmtree(temp_dir)
            
            return True, "", count
            
        except Exception as e:
            if temp_dir and os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
            return False, str(e), 0
    
    @staticmethod
    def get_image_size(image_path: str) -> Tuple[int, int]:
        """
        获取图片尺寸
        
        Returns:
            (width, height)
        """
        try:
            with Image.open(image_path) as img:
                return img.size
        except:
            return (0, 0)
