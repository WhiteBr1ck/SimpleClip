import os
import subprocess
from typing import List, Tuple, Callable, Optional
from PyQt6.QtCore import QRectF

class BatchCropProcessor:
    """
    Batch processor for cropping multiple videos using normalized crop boxes.
    """
    
    def __init__(self, crop_boxes: List[QRectF]):
        """
        Initialize batch processor with normalized crop boxes.
        
        Args:
            crop_boxes: List of QRectF with normalized coordinates (0.0-1.0)
        """
        self.crop_boxes = crop_boxes
        self.is_cancelled = False
        
    def process_videos(
        self, 
        video_paths: List[str], 
        output_dir: str,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Tuple[bool, str]:
        """
        Process multiple videos with the same crop boxes.
        
        Args:
            video_paths: List of video file paths to process
            output_dir: Directory to save output files
            progress_callback: Callback function(current, total, message)
            
        Returns:
            Tuple of (success, error_message)
        """
        self.is_cancelled = False
        total_videos = len(video_paths)
        
        for idx, video_path in enumerate(video_paths):
            if self.is_cancelled:
                return False, "Processing cancelled by user"
                
            if progress_callback:
                progress_callback(idx, total_videos, f"Processing {os.path.basename(video_path)}...")
            
            success, error = self._process_single_video(video_path, output_dir)
            if not success:
                return False, f"Error processing {video_path}: {error}"
        
        if progress_callback:
            progress_callback(total_videos, total_videos, "Completed!")
            
        return True, ""
    
    def _process_single_video(self, video_path: str, output_dir: str) -> Tuple[bool, str]:
        """
        Process a single video with all crop boxes.
        
        Args:
            video_path: Path to input video
            output_dir: Directory to save output files
            
        Returns:
            Tuple of (success, error_message)
        """
        # Get video info to convert normalized coords to pixels
        from core.ffmpeg_handler import get_video_info
        
        video_info = get_video_info(video_path)
        if not video_info:
            return False, "Failed to get video information"
        
        vw = video_info['width']
        vh = video_info['height']
        
        # Process each crop box
        base_name = os.path.splitext(os.path.basename(video_path))[0]
        ext = os.path.splitext(video_path)[1]
        
        for i, box in enumerate(self.crop_boxes, start=1):
            if self.is_cancelled:
                return False, "Cancelled"
            
            # Convert normalized coords to pixels
            x = int(box.x() * vw)
            y = int(box.y() * vh)
            w = int(box.width() * vw)
            h = int(box.height() * vh)
            
            # Ensure even dimensions (required by some codecs)
            w = w - (w % 2)
            h = h - (h % 2)
            
            # Generate output filename
            output_name = f"{base_name}_crop{i}{ext}"
            output_path = os.path.join(output_dir, output_name)
            
            # Build FFmpeg command
            from core.ffmpeg_handler import get_ffmpeg_cmd
            cmd = [
                get_ffmpeg_cmd(),
                '-i', video_path,
                '-vf', f'crop={w}:{h}:{x}:{y}',
                '-c:a', 'copy',  # Copy audio
                '-y',  # Overwrite
                output_path
            ]
            
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='ignore',
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                
                if result.returncode != 0:
                    return False, result.stderr
                    
            except Exception as e:
                return False, str(e)
        
        return True, ""
    
    def cancel(self):
        """Cancel the batch processing."""
        self.is_cancelled = True
