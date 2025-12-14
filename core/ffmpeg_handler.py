import shutil
import os
import sys
import subprocess
import json
import static_ffmpeg
from static_ffmpeg import run

# Ensure static_ffmpeg is initialized
run.check_system()

def get_executable_path(name):
    # 1. Check PATH
    path = shutil.which(name)
    if path:
        return path
        
    # 1.5 Check current application directory (for portable/frozen app)
    if getattr(sys, 'frozen', False):
        # Running as PyInstaller bundle
        app_dir = os.path.dirname(sys.executable)
    else:
        # Running as script
        app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
    local_path = os.path.join(app_dir, f"{name}.exe" if os.name == 'nt' else name)
    if os.path.exists(local_path):
        return local_path
        
    # Check bin/win32 subfolder in app dir
    bin_path = os.path.join(app_dir, "bin", "win32", f"{name}.exe" if os.name == 'nt' else name)
    if os.path.exists(bin_path):
        return bin_path
    
    # 2. Check static_ffmpeg bin folder
    # static_ffmpeg usually installs to <package>/bin/win32/ffmpeg.exe
    package_dir = os.path.dirname(static_ffmpeg.__file__)
    bin_dir = os.path.join(package_dir, "bin", "win32")
    exe_name = f"{name}.exe" if os.name == 'nt' else name
    path = os.path.join(bin_dir, exe_name)
    
    if os.path.exists(path):
        return path
        
    return name # Fallback to just name

def get_ffmpeg_cmd():
    """Returns the command to run ffmpeg."""
    return get_executable_path("ffmpeg")

def get_ffprobe_cmd():
    """Returns the command to run ffprobe."""
    return get_executable_path("ffprobe")

def get_video_info(file_path):
    """
    Get video duration and resolution using ffprobe.
    Returns a dict with 'duration' (float in seconds), 'width', 'height'.
    """
    cmd = [
        get_ffprobe_cmd(),
        "-v", "error",
        "-show_entries", "format=duration:stream=width,height",
        "-of", "json",
        file_path
    ]
    
    try:
        # Use UTF-8 encoding and ignore errors to handle Chinese paths
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            encoding='utf-8',
            errors='ignore',
            check=True,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        data = json.loads(result.stdout)
        
        duration = float(data['format']['duration'])
        
        # Find video stream for dimensions
        width = 0
        height = 0
        if 'streams' in data:
            for stream in data['streams']:
                if 'width' in stream and 'height' in stream:
                    width = int(stream['width'])
                    height = int(stream['height'])
                    break
                    
        return {
            'duration': duration,
            'width': width,
            'height': height
        }
    except Exception as e:
        print(f"Error getting video info: {e}")
        return None

def get_video_specs(file_path):
    """
    Get detailed video specs for merge comparison.
    Returns: { width, height, fps, codec, audio_codec, audio_sample_rate, audio_channels, duration }
    """
    cmd = [
        get_ffprobe_cmd(),
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,codec_name",
        "-of", "json",
        file_path
    ]
    
    audio_cmd = [
        get_ffprobe_cmd(),
        "-v", "error",
        "-select_streams", "a:0",
        "-show_entries", "stream=codec_name,sample_rate,channels",
        "-of", "json",
        file_path
    ]
    
    duration_cmd = [
        get_ffprobe_cmd(),
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        file_path
    ]
    
    try:
        # Get video info
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            encoding='utf-8',
            errors='ignore',
            check=True,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        data = json.loads(result.stdout)
        
        width = 0
        height = 0
        fps = 0
        codec = ""
        
        if 'streams' in data and len(data['streams']) > 0:
            stream = data['streams'][0]
            width = int(stream.get('width', 0))
            height = int(stream.get('height', 0))
            codec = stream.get('codec_name', '')
            
            # Parse frame rate (e.g., "30/1" or "30000/1001")
            fps_str = stream.get('r_frame_rate', '0/1')
            if '/' in fps_str:
                num, denom = fps_str.split('/')
                fps = round(float(num) / float(denom), 2)
            else:
                fps = float(fps_str)
        
        # Get audio info
        audio_result = subprocess.run(
            audio_cmd, 
            capture_output=True, 
            text=True, 
            encoding='utf-8',
            errors='ignore',
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        audio_data = json.loads(audio_result.stdout)
        
        audio_codec = ""
        audio_sample_rate = 0
        audio_channels = 0
        
        if 'streams' in audio_data and len(audio_data['streams']) > 0:
            audio_stream = audio_data['streams'][0]
            audio_codec = audio_stream.get('codec_name', '')
            audio_sample_rate = int(audio_stream.get('sample_rate', 0))
            audio_channels = int(audio_stream.get('channels', 0))
        
        # Get duration
        dur_result = subprocess.run(
            duration_cmd, 
            capture_output=True, 
            text=True, 
            encoding='utf-8',
            errors='ignore',
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        dur_data = json.loads(dur_result.stdout)
        duration = float(dur_data.get('format', {}).get('duration', 0))
        
        return {
            'width': width,
            'height': height,
            'fps': fps,
            'codec': codec,
            'audio_codec': audio_codec,
            'audio_sample_rate': audio_sample_rate,
            'audio_channels': audio_channels,
            'duration': duration
        }
    except Exception as e:
        print(f"Error getting video specs: {e}")
        return None

def merge_videos_lossless(video_paths, output_path, audio_transcode=False):
    """
    Merge videos losslessly (same video specs).
    If audio_transcode is True, re-encode audio to AAC while keeping video lossless.
    Returns (success, error_message)
    """
    import tempfile
    
    if len(video_paths) < 2:
        return False, "Need at least 2 videos"
    
    try:
        # Create concat file with forward slashes for Windows compatibility
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            for video_path in video_paths:
                # Convert to forward slashes for FFmpeg concat format
                safe_path = video_path.replace('\\', '/')
                # Escape single quotes
                safe_path = safe_path.replace("'", "'\\''")
                f.write(f"file '{safe_path}'\n")
            concat_file = f.name
        
        # Build command
        cmd = [
            get_ffmpeg_cmd(),
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_file,
        ]
        
        if audio_transcode:
            cmd.extend(["-c:v", "copy", "-c:a", "aac", "-b:a", "320k"])
        else:
            cmd.extend(["-c", "copy"])
        
        cmd.append(output_path)
        
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            encoding='utf-8', 
            errors='replace',
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        
        os.unlink(concat_file)
        
        if result.returncode == 0:
            return True, None
        else:
            return False, result.stderr
            
    except Exception as e:
        print(f"Error merging videos: {e}")
        return False, str(e)

def merge_videos_transcode(video_paths, output_path, target_width, target_height, target_fps):
    """
    Merge videos with re-encoding to target specs.
    Returns (success, error_message)
    """
    import tempfile
    
    if len(video_paths) < 2:
        return False, "Need at least 2 videos"
    
    try:
        # Create concat file with forward slashes for Windows compatibility
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            for video_path in video_paths:
                # Convert to forward slashes for FFmpeg concat format
                safe_path = video_path.replace('\\', '/')
                safe_path = safe_path.replace("'", "'\\''")
                f.write(f"file '{safe_path}'\n")
            concat_file = f.name
        
        # Build command with scaling and frame rate
        cmd = [
            get_ffmpeg_cmd(),
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_file,
            "-vf", f"scale={target_width}:{target_height}:force_original_aspect_ratio=decrease,pad={target_width}:{target_height}:(ow-iw)/2:(oh-ih)/2",
            "-r", str(target_fps),
            "-c:v", "libx264",
            "-crf", "18",
            "-preset", "medium",
            "-c:a", "aac",
            "-b:a", "320k",
            output_path
        ]
        
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            encoding='utf-8', 
            errors='replace',
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        
        os.unlink(concat_file)
        
        if result.returncode == 0:
            return True, None
        else:
            return False, result.stderr
            
    except Exception as e:
        print(f"Error merging videos: {e}")
        return False, str(e)


class FFmpegMergeProcess:
    """
    Async FFmpeg merge process with progress tracking.
    Uses threading to avoid blocking the main UI thread.
    """
    def __init__(self, video_paths, output_path, total_duration, lossless=True, audio_transcode=False,
                 target_width=None, target_height=None, target_fps=None):
        self.video_paths = video_paths
        self.output_path = output_path
        self.total_duration = total_duration
        self.lossless = lossless
        self.audio_transcode = audio_transcode
        self.target_width = target_width
        self.target_height = target_height
        self.target_fps = target_fps
        
        self.process = None
        self.current_progress = 0
        self._running = False
        self._error_lines = []
        self._concat_file = None
        
    def start(self):
        """Start the merge process in a background thread."""
        import threading
        
        # Build command using filter_complex concat filter
        # This handles different input formats better than concat demuxer
        cmd = [
            get_ffmpeg_cmd(),
            "-y",
        ]
        
        # Add all input files
        for video_path in self.video_paths:
            cmd.extend(["-i", video_path])
        
        n = len(self.video_paths)
        
        if self.lossless and not self.audio_transcode:
            # Try lossless mode with concat demuxer (only works for identical streams)
            import tempfile
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
                for video_path in self.video_paths:
                    safe_path = video_path.replace('\\', '/')
                    safe_path = safe_path.replace("'", "'\\''")
                    f.write(f"file '{safe_path}'\n")
                self._concat_file = f.name
            
            cmd = [
                get_ffmpeg_cmd(),
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", self._concat_file,
                "-c", "copy",
            ]
        else:
            # Use filter_complex for transcoding (handles different formats)
            # Build filter string: [0:v][0:a][1:v][1:a]...concat=n=N:v=1:a=1[v][a]
            filter_inputs_v = "".join([f"[{i}:v]" for i in range(n)])
            filter_inputs_a = "".join([f"[{i}:a]" for i in range(n)])
            
            # Scale all videos to target resolution first, then concat
            scale_filters = []
            for i in range(n):
                scale_filters.append(
                    f"[{i}:v]scale={self.target_width}:{self.target_height}:force_original_aspect_ratio=decrease,"
                    f"pad={self.target_width}:{self.target_height}:(ow-iw)/2:(oh-ih)/2,fps={self.target_fps}[v{i}]"
                )
            
            scaled_inputs = "".join([f"[v{i}]" for i in range(n)])
            filter_complex = ";".join(scale_filters) + f";{scaled_inputs}{filter_inputs_a}concat=n={n}:v=1:a=1[outv][outa]"
            
            cmd.extend([
                "-filter_complex", filter_complex,
                "-map", "[outv]",
                "-map", "[outa]",
                "-c:v", "libx264",
                "-crf", "18",
                "-preset", "medium",
                "-c:a", "aac",
                "-b:a", "320k",
            ])
        
        cmd.append(self.output_path)
        
        self._running = True
        
        # Use subprocess.PIPE for stderr to read progress
        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding='utf-8',
            errors='replace',
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        
        # Start thread to read progress from stderr
        self._progress_thread = threading.Thread(target=self._read_progress, daemon=True)
        self._progress_thread.start()
        
    def _read_progress(self):
        """Read progress from stderr in background thread."""
        import re
        
        try:
            # Read stderr line by line
            for line in iter(self.process.stderr.readline, ''):
                if not self._running:
                    break
                    
                # Check if process has finished
                if self.process.poll() is not None:
                    break
                
                if not line:
                    continue
                
                # Save error lines
                self._error_lines.append(line)
                
                # Parse progress from FFmpeg stderr output
                # FFmpeg outputs like: "time=00:01:23.45" or "frame= 1234"
                if "time=" in line:
                    match = re.search(r'time=(\d+):(\d+):(\d+\.?\d*)', line)
                    if match:
                        hours = int(match.group(1))
                        minutes = int(match.group(2))
                        seconds = float(match.group(3))
                        current_seconds = hours * 3600 + minutes * 60 + seconds
                        
                        if self.total_duration > 0:
                            progress = (current_seconds / self.total_duration) * 100
                            self.current_progress = min(progress, 99.0)
                            
        except Exception as e:
            print(f"Error reading progress: {e}")
        finally:
            self._running = False
            
    def get_progress(self):
        """Get current progress percentage (0-100)."""
        return self.current_progress
        
    def is_running(self):
        """Check if process is still running."""
        if not self.process:
            return False
        return self.process.poll() is None
        
    def wait(self):
        """Wait for process to complete and return (success, error_message)."""
        if not self.process:
            return False, "Process not started"
        
        self.process.wait()
        self._running = False
        
        # Clean up concat file
        if self._concat_file and os.path.exists(self._concat_file):
            try:
                os.unlink(self._concat_file)
            except:
                pass
        
        if self.process.returncode == 0:
            self.current_progress = 100
            return True, None
        else:
            error_msg = "".join(self._error_lines)
            return False, error_msg
            
    def cancel(self):
        """Cancel the merge process."""
        self._running = False
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except:
                self.process.kill()
        
        # Clean up concat file
        if self._concat_file and os.path.exists(self._concat_file):
            try:
                os.unlink(self._concat_file)
            except:
                pass


def cut_video(input_path, start_time, end_time, output_path, mode='copy'):
    """
    Cut video.
    mode:
      - 'copy': Stream copy both video and audio (lossless).
      - 'transcode': Copy video, transcode audio to AAC.
      - 'no_audio': Copy video, remove audio.
    
    Returns (success, error_message)
    """
    duration = end_time - start_time
    
    cmd = [
        get_ffmpeg_cmd(),
        "-y", # Overwrite output
        "-ss", str(start_time),
        "-i", input_path,
        "-t", str(duration)
    ]
    
    if mode == 'transcode':
        # Copy video, transcode audio to aac
        cmd.extend(["-c:v", "copy", "-c:a", "aac", "-b:a", "320k"])
    elif mode == 'no_audio':
        # Copy video, remove audio
        cmd.extend(["-c:v", "copy", "-an"])
    else:
        # Copy everything (default)
        cmd.extend(["-c", "copy"])
        
    cmd.extend([
        "-avoid_negative_ts", "make_zero",
        output_path
    ])
    
    try:
        # Capture output to show error if needed
        # Use errors='replace' to avoid crashing on non-decodable characters (e.g. gbk vs utf-8 mix)
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        return True, None
    except subprocess.CalledProcessError as e:
        print(f"Error cutting video: {e}")
        # Return the stderr which contains the actual ffmpeg error
        return False, e.stderr

def get_frame_rate(file_path):
    """
    Get the frame rate of the video.
    Returns fps as float, or None if error.
    """
    cmd = [
        get_ffprobe_cmd(),
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=r_frame_rate",
        "-of", "json",
        file_path
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        
        if 'streams' in data and len(data['streams']) > 0:
            fps_str = data['streams'][0]['r_frame_rate']
            # fps_str is like "24/1" or "30000/1001"
            num, denom = fps_str.split('/')
            fps = float(num) / float(denom)
            return fps
        return None
    except Exception as e:
        print(f"Error getting frame rate: {e}")
        return None

def extract_frame(input_path, frame_number, output_path):
    """
    Extract a specific frame from video and save as PNG.
    
    Args:
        input_path: Path to input video
        frame_number: Frame number to extract (0-indexed)
        output_path: Path to save PNG file
    
    Returns:
        (success, error_message)
    """
    # Get frame rate to calculate timestamp
    fps = get_frame_rate(input_path)
    if fps is None:
        return False, "Could not determine video frame rate"
    
    # Calculate timestamp for the frame
    timestamp = frame_number / fps
    
    cmd = [
        get_ffmpeg_cmd(),
        "-y",  # Overwrite output
        "-ss", str(timestamp),
        "-i", input_path,
        "-vframes", "1",  # Extract only 1 frame
        "-q:v", "1",  # Highest quality
        output_path
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, encoding='utf-8', errors='replace')
        return True, None
    except subprocess.CalledProcessError as e:
        print(f"Error extracting frame: {e}")
        return False, e.stderr

def generate_masking_filter(width, height, boxes):
    """
    Generate ffmpeg filter string for masking multiple boxes.
    boxes: list of (x, y, w, h) in pixels.
    """
    if not boxes:
        return "null"
        
    # Optimization for single box
    if len(boxes) == 1:
        x, y, w, h = boxes[0]
        return f"[0:v]crop={w}:{h}:{x}:{y},pad={width}:{height}:{x}:{y}:black"
        
    # 1. Create black background
    filter_chain = f"color=c=black:s={width}x{height}[base];"
    
    # 2. Split input if multiple boxes
    n = len(boxes)
    filter_chain += f"[0:v]split={n}"
    for i in range(n):
        filter_chain += f"[v{i}]"
    filter_chain += ";"

    # 3. Crop and Overlay
    last_out = "[base]"
    
    for i, box in enumerate(boxes):
        x, y, w, h = box
        src = f"[v{i}]"
            
        # Crop
        crop_label = f"[c{i}]"
        filter_chain += f"{src}crop={w}:{h}:{x}:{y}{crop_label};"
        
        # Overlay
        out_label = f"[tmp{i}]" if i < n - 1 else "" # Last one is final output (implicit)
        
        filter_chain += f"{last_out}{crop_label}overlay={x}:{y}{out_label}"
        
        if i < n - 1:
            filter_chain += ";"
            last_out = out_label
            
    return filter_chain

def get_gif_info(file_path):
    """
    Get GIF information: frame count, dimensions.
    Returns a dict with 'frame_count', 'width', 'height'.
    """
    cmd = [
        get_ffprobe_cmd(),
        "-v", "error",
        "-select_streams", "v:0",
        "-count_frames",
        "-show_entries", "stream=nb_read_frames,width,height",
        "-of", "json",
        file_path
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
        data = json.loads(result.stdout)
        
        if 'streams' in data and len(data['streams']) > 0:
            stream = data['streams'][0]
            return {
                'frame_count': int(stream.get('nb_read_frames', 0)),
                'width': int(stream.get('width', 0)),
                'height': int(stream.get('height', 0))
            }
        return None
    except Exception as e:
        print(f"Error getting GIF info: {e}")
        return None

def extract_gif_frame(input_path, frame_number, output_path):
    """
    Extract a specific frame from GIF and save as PNG.
    
    Args:
        input_path: Path to input GIF
        frame_number: Frame number to extract (0-indexed)
        output_path: Path to save PNG file
    
    Returns:
        (success, error_message)
    """
    cmd = [
        get_ffmpeg_cmd(),
        "-y",
        "-i", input_path,
        "-vf", f"select='eq(n,{frame_number})'",
        "-vsync", "vfn",
        "-frames:v", "1",
        output_path
    ]
    
    try:
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            check=True, 
            encoding='utf-8', 
            errors='replace',
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        return True, None
    except subprocess.CalledProcessError as e:
        print(f"Error extracting GIF frame: {e}")
        return False, e.stderr

def get_image_dimensions(file_path):
    """Get image width and height using ffprobe."""
    cmd = [
        get_ffprobe_cmd(),
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "json",
        file_path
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
        data = json.loads(result.stdout)
        
        if 'streams' in data and len(data['streams']) > 0:
            stream = data['streams'][0]
            return int(stream.get('width', 0)), int(stream.get('height', 0))
        return 0, 0
    except Exception as e:
        print(f"Error getting image dimensions: {e}")
        return 0, 0

def create_gif_from_images(image_paths, output_path, fps=10, loop=0):
    """
    Create GIF from a list of images.
    
    Args:
        image_paths: List of image file paths (in order)
        output_path: Path to save GIF
        fps: Frames per second (default 10)
        loop: Loop count (0 = infinite, default 0)
    
    Returns:
        (success, error_message)
    """
    import tempfile
    
    if len(image_paths) < 2:
        return False, "Need at least 2 images"
    
    # Find maximum dimensions
    max_width = 0
    max_height = 0
    for img_path in image_paths:
        w, h = get_image_dimensions(img_path)
        max_width = max(max_width, w)
        max_height = max(max_height, h)
    
    if max_width == 0 or max_height == 0:
        return False, "Could not determine image dimensions"
    
    # Create a temporary file with the list of images
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            for img_path in image_paths:
                # FFmpeg concat format: file 'path'
                # Escape single quotes in path
                escaped_path = img_path.replace("'", "'\\''")
                f.write(f"file '{escaped_path}'\n")
                f.write(f"duration {1.0/fps}\n")
            # Add last image again (required by concat demuxer)
            escaped_path = image_paths[-1].replace("'", "'\\''")
            f.write(f"file '{escaped_path}'\n")
            concat_file = f.name
        
        # Build FFmpeg command
        cmd = [
            get_ffmpeg_cmd(),
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_file,
            "-vf", f"scale={max_width}:{max_height}:force_original_aspect_ratio=decrease,pad={max_width}:{max_height}:(ow-iw)/2:(oh-ih)/2:color=white",
            "-loop", str(loop),
            output_path
        ]
        
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            encoding='utf-8', 
            errors='replace',
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        
        # Clean up temp file
        os.unlink(concat_file)
        
        if result.returncode == 0:
            return True, None
        else:
            return False, result.stderr
            
    except Exception as e:
        print(f"Error creating GIF: {e}")
        return False, str(e)

from core.settings import settings

class FFmpegProcess:
    """
    Wrapper for async ffmpeg process with progress tracking.
    Uses threading to avoid blocking the main UI thread.
    """
    def __init__(self, input_path, output_path, start_time=0, end_time=None, mode='copy', filter_complex=None):
        self.input_path = input_path
        self.output_path = output_path
        self.start_time = start_time
        self.end_time = end_time
        self.mode = mode
        self.filter_complex = filter_complex
        
        # Calculate duration
        if end_time is not None and start_time is not None:
            self.duration = end_time - start_time
        else:
            # If end_time not provided, assume full duration (will be updated if needed)
            self.duration = 0 
            
        self.process = None
        self.current_progress = 0
        self._running = False
        self._thread = None
        self._error_lines = []
        
    def start(self):
        """Start the ffmpeg process"""
        cmd = [
            get_ffmpeg_cmd(),
            "-y",
            "-ss", str(self.start_time),
            "-i", self.input_path,
        ]
        
        if self.end_time:
            cmd.extend(["-t", str(self.duration)])
        
        if self.filter_complex:
            cmd.extend(["-filter_complex", self.filter_complex])
            
            # GPU Acceleration Logic
            gpu_encoder = settings.get("gpu_encoder")
            
            if gpu_encoder == "NVIDIA":
                # NVIDIA NVENC
                cmd.extend(["-c:v", "h264_nvenc", "-preset", "p4"])
            elif gpu_encoder == "Intel":
                # Intel QSV
                cmd.extend(["-c:v", "h264_qsv", "-preset", "medium"])
            elif gpu_encoder == "AMD":
                # AMD AMF
                cmd.extend(["-c:v", "h264_amf"])
            else:
                # CPU (Default)
                cmd.extend(["-c:v", "libx264", "-crf", "23", "-preset", "medium"])
            
            cmd.extend(["-c:a", "copy"])
        elif self.mode == 'transcode':
            cmd.extend(["-c:v", "copy", "-c:a", "aac", "-b:a", "320k"])
        elif self.mode == 'no_audio':
            cmd.extend(["-c:v", "copy", "-an"])
        else:
            cmd.extend(["-c", "copy"])
            
        cmd.extend([
            "-avoid_negative_ts", "make_zero",
            self.output_path
        ])
        
        # Start process - ffmpeg outputs progress to stderr
        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            encoding='utf-8',
            errors='replace'
        )
        
        self._running = True
        
        # Start thread to read progress from stderr
        import threading
        self._thread = threading.Thread(target=self._read_progress, daemon=True)
        self._thread.start()
        
    def _read_progress(self):
        """Read progress from stderr in background thread"""
        import re
        
        try:
            # Read from stderr where ffmpeg outputs progress
            while self._running and self.process and self.process.poll() is None:
                line = self.process.stderr.readline()
                if not line:
                    break
                
                # Save all error lines for later
                self._error_lines.append(line)
                    
                # Parse progress - ffmpeg outputs like: "time=00:01:23.45"
                time_match = re.search(r'time=(\d{2}):(\d{2}):(\d{2}\.\d{2})', line)
                if time_match:
                    hours = int(time_match.group(1))
                    minutes = int(time_match.group(2))
                    seconds = float(time_match.group(3))
                    current_seconds = hours * 3600 + minutes * 60 + seconds
                    
                    if self.duration > 0:
                        progress = (current_seconds / self.duration) * 100
                        # Cap at 99% until process actually finishes
                        self.current_progress = min(progress, 99.0)
                        
        except Exception as e:
            print(f"Error reading progress: {e}")
            import traceback
            traceback.print_exc()
        finally:
            pass
        
    def get_progress(self):
        """
        Get current progress percentage (0-100).
        Non-blocking - safe to call from main thread.
        """
        return self.current_progress
        
    def is_running(self):
        """Check if process is still running"""
        if not self.process:
            return False
        return self.process.poll() is None
        
    def wait(self):
        """Wait for process to complete and return (success, error_message)"""
        if not self.process:
            return False, "Process not started"
            
        self._running = False
        self.process.wait()
        
        # Wait for thread to finish reading
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        
        # Set to 100% when complete
        self.current_progress = 100
        
        if self.process.returncode == 0:
            return True, None
        else:
            # Return last 50 lines of error output
            error_msg = ''.join(self._error_lines[-50:])
            return False, error_msg
            
    def cancel(self):
        """Cancel the running process"""
        self._running = False
        if self.process and self.is_running():
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except:
                self.process.kill()

