import os
import subprocess
from typing import List, Tuple, Optional, Callable

class VideoMerger:
    """
    Merge multiple videos into a grid layout with customizable parameters.
    """
    
    def __init__(
        self, 
        rows: int, 
        cols: int, 
        cell_width: int, 
        cell_height: int,
        spacing: int = 10,
        border_width: int = 2,
        fps: int = 30
    ):
        """
        Initialize video merger with grid parameters.
        
        Args:
            rows: Number of rows in grid
            cols: Number of columns in grid
            cell_width: Width of each cell in pixels
            cell_height: Height of each cell in pixels
            spacing: Spacing between cells in pixels
            border_width: Border width around each cell
            fps: Output frame rate
        """
        self.rows = rows
        self.cols = cols
        self.cell_width = cell_width
        self.cell_height = cell_height
        self.spacing = spacing
        self.border_width = border_width
        self.fps = fps
        self.is_cancelled = False
        
        # Calculate output resolution
        self.output_width = cols * cell_width + (cols + 1) * spacing
        self.output_height = rows * cell_height + (rows + 1) * spacing
    
    def merge_videos(
        self,
        video_paths: List[str],
        output_path: str,
        progress_callback: Optional[Callable[[int], None]] = None
    ) -> Tuple[bool, str]:
        """
        Merge videos into grid layout.
        
        Args:
            video_paths: List of video file paths (ordered by position)
            output_path: Path to save merged video
            progress_callback: Optional callback for progress updates (0-100)
            
        Returns:
            Tuple of (success, error_message)
        """
        self.is_cancelled = False
        
        if not video_paths:
            return False, "No videos to merge"
        
        # Get maximum duration from all videos
        max_duration = self._get_max_duration(video_paths)
        if max_duration == 0:
            return False, "Could not determine video durations"
        
        # Build filter complex
        filter_complex = self._build_filter_complex(video_paths, max_duration)
        
        # Build FFmpeg command
        from core.ffmpeg_handler import get_ffmpeg_cmd, settings
        
        cmd = [get_ffmpeg_cmd()]
        
        # Add input files
        for video_path in video_paths:
            cmd.extend(['-i', video_path])
        
        # Add filter complex
        cmd.extend([
            '-filter_complex', filter_complex,
            '-map', '[out]',
            '-r', str(self.fps),
            '-c:v', 'libx264',
            '-preset', 'medium',
            '-crf', '23',
            '-an',  # No audio
            '-y',  # Overwrite
            output_path
        ])
        
        # Apply GPU encoding if enabled
        gpu_encoder = settings.get("gpu_encoder")
        if gpu_encoder and gpu_encoder != "CPU":
            cmd = self._apply_gpu_encoding(cmd, gpu_encoder)
        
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
                
            return True, ""
            
        except Exception as e:
            return False, str(e)
    
    def _get_max_duration(self, video_paths: List[str]) -> float:
        """Get maximum duration from all videos."""
        from core.ffmpeg_handler import get_video_info
        
        max_duration = 0
        for video_path in video_paths:
            info = get_video_info(video_path)
            if info and info['duration'] > max_duration:
                max_duration = info['duration']
        
        return max_duration
    
    def _build_filter_complex(self, video_paths: List[str], max_duration: float) -> str:
        """
        Build FFmpeg filter_complex string for grid layout.
        
        Args:
            video_paths: List of video paths
            max_duration: Maximum duration for all videos
            
        Returns:
            filter_complex string
        """
        filters = []
        
        # Create black background
        filters.append(
            f"color=c=black:s={self.output_width}x{self.output_height}:d={max_duration}:r={self.fps}[base]"
        )
        
        # Process each video
        total_cells = self.rows * self.cols
        for i, video_path in enumerate(video_paths[:total_cells]):
            row = i // self.cols
            col = i % self.cols
            
            # Calculate position
            x = self.spacing + col * (self.cell_width + self.spacing)
            y = self.spacing + row * (self.cell_height + self.spacing)
            
            # Scale video to cell size
            filters.append(
f"[{i}:v]scale={self.cell_width}:{self.cell_height}:force_original_aspect_ratio=decrease,pad={self.cell_width}:{self.cell_height}:(ow-iw)/2:(oh-ih)/2:black,setpts=PTS-STARTPTS,fps={self.fps}[v{i}]"
            )
        
        # Overlay videos onto background
        last_output = "[base]"
        for i in range(len(video_paths[:total_cells])):
            row = i // self.cols
            col = i % self.cols
            x = self.spacing + col * (self.cell_width + self.spacing)
            y = self.spacing + row * (self.cell_height + self.spacing)
            
            current_output = f"[tmp{i}]" if i < len(video_paths[:total_cells]) - 1 else "[out]"
            filters.append(f"{last_output}[v{i}]overlay={x}:{y}:shortest=0{current_output}")
            last_output = current_output
        
        return ";".join(filters)
    
    def _apply_gpu_encoding(self, cmd: List[str], gpu_type: str) -> List[str]:
        """Apply GPU encoding settings to command."""
        # Remove software encoder settings
        new_cmd = []
        skip_next = False
        
        for i, arg in enumerate(cmd):
            if skip_next:
                skip_next = False
                continue
            
            if arg == '-c:v':
                skip_next = True
                continue
            
            new_cmd.append(arg)
        
        # Find position to insert GPU encoder (before output file)
        insert_pos = len(new_cmd) - 1
        
        if gpu_type == "NVIDIA":
            new_cmd.insert(insert_pos, '-c:v')
            new_cmd.insert(insert_pos + 1, 'h264_nvenc')
            new_cmd.insert(insert_pos + 2, '-preset')
            new_cmd.insert(insert_pos + 3, 'fast')
        elif gpu_type == "Intel":
            new_cmd.insert(insert_pos, '-c:v')
            new_cmd.insert(insert_pos + 1, 'h264_qsv')
        elif gpu_type == "AMD":
            new_cmd.insert(insert_pos, '-c:v')
            new_cmd.insert(insert_pos + 1, 'h264_amf')
        
        return new_cmd
    
    def cancel(self):
        """Cancel the merge operation."""
        self.is_cancelled = True
    
    def get_output_resolution(self) -> Tuple[int, int]:
        """Get calculated output resolution."""
        return (self.output_width, self.output_height)
