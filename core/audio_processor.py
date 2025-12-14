import os
import subprocess
from typing import Tuple, Optional, Dict

class AudioProcessor:
    """
    音频处理器 - 支持音频删除、提取和替换。
    """
    
    def __init__(self):
        self.is_cancelled = False
    
    def get_audio_info(self, video_path: str) -> Optional[Dict]:
        """
        获取视频的音频信息。
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            音频信息字典，包含codec, channels, sample_rate, duration等
            如果没有音频返回None
        """
        from core.ffmpeg_handler import get_ffprobe_cmd
        
        cmd = [
            get_ffprobe_cmd(),
            '-v', 'error',
            '-select_streams', 'a:0',
            '-show_entries', 'stream=codec_name,channels,sample_rate,duration,bit_rate',
            '-of', 'json',
            video_path
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            
            import json
            data = json.loads(result.stdout)
            
            if 'streams' in data and len(data['streams']) > 0:
                stream = data['streams'][0]
                return {
                    'codec': stream.get('codec_name', 'unknown'),
                    'channels': int(stream.get('channels', 0)),
                    'sample_rate': int(stream.get('sample_rate', 0)),
                    'bit_rate': int(stream.get('bit_rate', 0)) if stream.get('bit_rate') else 0,
                    'duration': float(stream.get('duration', 0))
                }
            
            return None
            
        except Exception as e:
            print(f"Error getting audio info: {e}")
            return None
    
    def remove_audio(
        self,
        video_path: str,
        output_path: str
    ) -> Tuple[bool, str]:
        """
        删除视频中的音频。
        
        Args:
            video_path: 输入视频路径
            output_path: 输出视频路径
            
        Returns:
            (success, error_message)
        """
        from core.ffmpeg_handler import get_ffmpeg_cmd
        
        self.is_cancelled = False
        
        cmd = [
            get_ffmpeg_cmd(),
            '-i', video_path,
            '-c:v', 'copy',  # 视频流直接复制
            '-an',           # 移除音频
            '-y',
            output_path
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            
            return True, ""
            
        except subprocess.CalledProcessError as e:
            return False, e.stderr
        except Exception as e:
            return False, str(e)
    
    def extract_audio(
        self,
        video_path: str,
        output_path: str,
        format: str = 'aac'
    ) -> Tuple[bool, str]:
        """
        从视频中提取音频。
        
        Args:
            video_path: 输入视频路径
            output_path: 输出音频路径
            format: 输出格式 ('aac', 'mp3', 'wav', 'flac')
            
        Returns:
            (success, error_message)
        """
        from core.ffmpeg_handler import get_ffmpeg_cmd
        
        self.is_cancelled = False
        
        # 根据格式选择编码器
        codec_map = {
            'aac': 'copy',  # 尝试直接复制，如果失败则使用aac编码
            'mp3': 'libmp3lame',
            'wav': 'pcm_s16le',
            'flac': 'flac'
        }
        
        codec = codec_map.get(format.lower(), 'copy')
        
        cmd = [
            get_ffmpeg_cmd(),
            '-i', video_path,
            '-vn',  # 不包含视频
        ]
        
        if codec == 'copy':
            # 对于AAC，先尝试直接复制
            cmd.extend(['-acodec', 'copy'])
        else:
            cmd.extend(['-acodec', codec])
            
            # 为MP3设置高质量
            if format.lower() == 'mp3':
                cmd.extend(['-q:a', '2'])  # VBR quality 2 (high quality)
        
        cmd.extend(['-y', output_path])
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            
            return True, ""
            
        except subprocess.CalledProcessError as e:
            # 如果copy失败，尝试重新编码为aac
            if codec == 'copy' and format.lower() == 'aac':
                cmd_retry = [
                    get_ffmpeg_cmd(),
                    '-i', video_path,
                    '-vn',
                    '-acodec', 'aac',
                    '-b:a', '192k',
                    '-y', output_path
                ]
                
                try:
                    subprocess.run(
                        cmd_retry,
                        capture_output=True,
                        text=True,
                        encoding='utf-8',
                        errors='ignore',
                        check=True,
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                    )
                    return True, ""
                except:
                    pass
            
            return False, e.stderr
        except Exception as e:
            return False, str(e)
    
    def replace_audio(
        self,
        video_path: str,
        audio_path: str,
        output_path: str,
        audio_codec: str = 'aac'
    ) -> Tuple[bool, str]:
        """
        替换视频的音频。
        
        时长处理：
        - 音频 > 视频：截断音频
        - 音频 < 视频：静音填充
        
        Args:
            video_path: 输入视频路径
            audio_path: 输入音频路径
            output_path: 输出视频路径
            audio_codec: 音频编码器 ('aac', 'mp3', etc.)
            
        Returns:
            (success, error_message)
        """
        from core.ffmpeg_handler import get_ffmpeg_cmd, get_video_info
        
        self.is_cancelled = False
        
        # 获取视频和音频时长
        video_info = get_video_info(video_path)
        if not video_info:
            return False, "无法获取视频信息"
        
        video_duration = video_info['duration']
        audio_info = self.get_audio_info(audio_path)
        
        if not audio_info:
            # 如果是纯音频文件，用ffprobe获取时长
            audio_duration = self._get_audio_duration(audio_path)
        else:
            audio_duration = audio_info.get('duration', 0)
        
        # 构建FFmpeg命令
        cmd = [
            get_ffmpeg_cmd(),
            '-i', video_path,
            '-i', audio_path,
        ]
        
        # 如果音频短于视频，使用apad填充静音
        if audio_duration > 0 and audio_duration < video_duration:
            cmd.extend([
                '-filter_complex', '[1:a]apad[a]',
                '-map', '0:v:0',
                '-map', '[a]'
            ])
        else:
            # 音频等于或长于视频，直接映射
            cmd.extend([
                '-map', '0:v:0',
                '-map', '1:a:0'
            ])
        
        # 视频流复制
        cmd.extend(['-c:v', 'copy'])
        
        # 音频编码
        if audio_codec == 'aac':
            cmd.extend(['-c:a', 'aac', '-b:a', '192k'])
        else:
            cmd.extend(['-c:a', audio_codec])
        
        # 以视频时长为准
        cmd.extend([
            '-shortest',
            '-y',
            output_path
        ])
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            
            return True, ""
            
        except subprocess.CalledProcessError as e:
            return False, e.stderr
        except Exception as e:
            return False, str(e)
    
    def _get_audio_duration(self, audio_path: str) -> float:
        """获取纯音频文件的时长"""
        from core.ffmpeg_handler import get_ffprobe_cmd
        
        cmd = [
            get_ffprobe_cmd(),
            '-v', 'error',
            '-show_entries', 'format=duration',
            '-of', 'json',
            audio_path
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            
            import json
            data = json.loads(result.stdout)
            return float(data.get('format', {}).get('duration', 0))
            
        except:
            return 0
    
    def cancel(self):
        """取消当前操作"""
        self.is_cancelled = True
