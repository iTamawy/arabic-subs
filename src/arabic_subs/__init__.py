"""arabic-subs: Arabic subtitle PNGs for vertical video."""

from .core import (
    SubtitleRenderer,
    check_raqm,
    ffmpeg_overlay_command,
    find_font,
    is_arabic_char,
    render_subtitles,
    split_runs,
)

__version__ = "0.1.0"

__all__ = [
    "SubtitleRenderer",
    "check_raqm",
    "ffmpeg_overlay_command",
    "find_font",
    "is_arabic_char",
    "render_subtitles",
    "split_runs",
    "__version__",
]
