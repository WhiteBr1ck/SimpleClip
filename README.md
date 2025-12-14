# SimpleClip

SimpleClip 是一个基于 Python 和 FFmpeg 的轻量级视频处理工具。

![Logo](assets/logo.png)

## ✨ 主要功能

*   **无损剪切 (Lossless Cut)**: 快速剪切视频片段，不进行重编码，保持原画质。
*   **视频帧提取 (Frame Extractor)**: 精确提取视频帧，支持批量导出。
*   **画面裁剪 (Crop)**: 可视化裁剪视频画面大小。
*   **GIF 制作**: 
    *   视频转 GIF：支持时间范围选择、帧率调整、尺寸缩放。
    *   图片合成 GIF：将多张图片序列合并为 GIF。
*   **图片工具**: 提供图片分割与压缩功能。
*   **音频处理**: 替换、删除视频音频。


## 📜 许可证 (License)

本项目采用 [MIT License](LICENSE) 开源。

> **注意**：本项目依赖 FFmpeg 进行媒体处理。FFmpeg 根据编译选项不同可能适用 LGPL 或 GPL 许可证。请在使用和分发时遵守 FFmpeg 的许可协议。
