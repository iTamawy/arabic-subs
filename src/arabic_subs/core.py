"""Arabic subtitle PNG rendering for vertical video (TikTok / Reels / Shorts).

Why this exists
---------------
Drawing Arabic text with Pillow breaks in two opposite ways:

1. Pillow built *without* libraqm cannot shape Arabic at all: letters come
   out disconnected and in the wrong order. Most Windows installs are in
   this camp.
2. Pillow built *with* libraqm shapes and reorders text itself. If you
   also pre-shape with ``arabic_reshaper`` + ``python-bidi`` (the classic
   workaround for case 1), the text gets processed twice and comes out
   garbled. This is the bug that started this project: subtitles that
   looked fine in code and broken on screen.

This library takes the raqm path and does it carefully:

* Text is always handled in *logical* order. Never pre-shape it.
* Mixed Arabic/Latin lines (very common: "جربت Strands مع Gemini") are
  split into runs, each drawn with its own font and direction, then
  placed in visual order.
* Lines are wrapped by measured width, centred, and drawn on a
  transparent canvas with a rounded, semi-transparent box — ready to
  overlay on video with ffmpeg.

Requirements: Pillow built with libraqm. Check with::

    from PIL import features
    features.check("raqm")  # must be True

If raqm is unavailable on your platform, look at ``khatt`` on PyPI,
which shapes Arabic with HarfBuzz and needs no system libraries.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont, features

__all__ = [
    "is_arabic_char",
    "split_runs",
    "find_font",
    "SubtitleRenderer",
    "render_subtitles",
    "ffmpeg_overlay_command",
    "check_raqm",
]

Run = Tuple[str, bool]  # (text, is_arabic)


def check_raqm() -> bool:
    """Return True if Pillow can shape Arabic (libraqm present)."""
    return bool(features.check("raqm"))


def is_arabic_char(ch: str) -> bool:
    """True for characters in the Arabic Unicode blocks."""
    o = ord(ch)
    return (
        0x0600 <= o <= 0x06FF  # Arabic
        or 0x0750 <= o <= 0x077F  # Arabic Supplement
        or 0x08A0 <= o <= 0x08FF  # Arabic Extended-A
        or 0xFB50 <= o <= 0xFDFF  # Arabic Presentation Forms-A
        or 0xFE70 <= o <= 0xFEFF  # Arabic Presentation Forms-B
        or o == 0x0640  # tatweel
    )


def split_runs(text: str) -> List[Run]:
    """Split a logical-order string into (text, is_arabic) runs.

    Spaces and neutral punctuation join the run to their left, which
    keeps trailing punctuation attached to the phrase it belongs to.
    """
    runs: List[Run] = []
    cur, cur_ar = "", None
    for ch in text:
        if ch == " " or not (is_arabic_char(ch) or ch.isascii()):
            cls = cur_ar if cur_ar is not None else False
            if ch != " " and not ch.isascii():
                cls = True if cur_ar is None else cur_ar
        else:
            cls = is_arabic_char(ch)
        if cur_ar is None:
            cur, cur_ar = ch, cls
        elif cls == cur_ar:
            cur += ch
        else:
            runs.append((cur, bool(cur_ar)))
            cur, cur_ar = ch, cls
    if cur:
        runs.append((cur, bool(cur_ar)))
    return runs


# Common font locations per platform, best first.
_ARABIC_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/tahomabd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]
_LATIN_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


def find_font(candidates: Sequence[str]) -> str:
    """Return the first existing font path, or raise with guidance."""
    for path in candidates:
        if os.path.exists(path):
            return path
    raise FileNotFoundError(
        "No suitable font found. Pass an explicit font path. "
        "Free Arabic fonts: Noto Sans Arabic / Noto Kufi Arabic "
        "(Google Fonts). Tried: " + ", ".join(candidates)
    )


class SubtitleRenderer:
    """Render Arabic subtitle lines as transparent PNG-ready images.

    Defaults target 1080-wide vertical video (TikTok/Reels/Shorts).
    """

    def __init__(
        self,
        ar_font_path: str | None = None,
        lat_font_path: str | None = None,
        font_size: int = 70,
        lat_font_size: int | None = None,
        canvas_width: int = 1080,
        max_width: int = 980,
        pad_x: int = 34,
        pad_y: int = 26,
        line_gap: int = 16,
        box_alpha: int = 178,
        radius: int = 28,
        text_color: Tuple[int, int, int, int] = (255, 255, 255, 255),
        box_color: Tuple[int, int, int] = (0, 0, 0),
    ) -> None:
        if not check_raqm():
            raise RuntimeError(
                "Pillow was built without libraqm, so it cannot shape "
                "Arabic. Install a raqm-enabled Pillow, or use the "
                "'khatt' package which needs no system libraries."
            )
        self.ar_font = ImageFont.truetype(
            ar_font_path or find_font(_ARABIC_FONT_CANDIDATES), font_size
        )
        self.lat_font = ImageFont.truetype(
            lat_font_path or find_font(_LATIN_FONT_CANDIDATES),
            lat_font_size or max(10, int(font_size * 0.89)),
        )
        self.canvas_width = canvas_width
        self.max_width = max_width
        self.pad_x = pad_x
        self.pad_y = pad_y
        self.line_gap = line_gap
        self.box_alpha = box_alpha
        self.radius = radius
        self.text_color = text_color
        self.box_color = box_color

    # -- measuring -----------------------------------------------------
    def _run_font(self, is_arabic: bool) -> ImageFont.FreeTypeFont:
        return self.ar_font if is_arabic else self.lat_font

    def _layout(self, text: str) -> List[Tuple[str, bool, float]]:
        """Runs with explicit inter-run gaps, in logical order.

        Spaces belong to the run on their left in logical order, which
        puts them on the wrong side visually once runs are reversed.
        So strip each run and re-insert the gap between runs instead.
        Returns (stripped_text, is_arabic, gap_before_px).
        """
        probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        space_w = probe.textlength(" ", font=self.ar_font)
        layout: List[Tuple[str, bool, float]] = []
        separated = False  # whitespace seen since the last kept run
        for run_text, is_ar in split_runs(text):
            stripped = run_text.strip()
            if not stripped:
                separated = True
                continue
            gap = space_w if (layout and (separated or run_text[:1].isspace())) else 0.0
            layout.append((stripped, is_ar, gap))
            separated = run_text[-1:].isspace()
        return layout

    def measure(self, text: str) -> float:
        """Pixel width of one logical-order line, runs included."""
        probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        total = 0.0
        for run_text, is_ar, gap in self._layout(text):
            total += gap + probe.textlength(
                run_text,
                font=self._run_font(is_ar),
                direction="rtl" if is_ar else "ltr",
                language="ar" if is_ar else "en",
            )
        return total

    def wrap(self, text: str) -> List[str]:
        """Wrap text into lines that fit ``max_width`` pixels."""
        lines: List[str] = []
        cur: List[str] = []
        for word in text.split(" "):
            candidate = " ".join(cur + [word])
            if self.measure(candidate) <= self.max_width or not cur:
                cur.append(word)
            else:
                lines.append(" ".join(cur))
                cur = [word]
        if cur:
            lines.append(" ".join(cur))
        return lines

    # -- drawing -------------------------------------------------------
    def _draw_line(
        self, draw: ImageDraw.ImageDraw, text: str, baseline_y: float
    ) -> None:
        """Draw one centred logical RTL line at the given baseline."""
        layout = self._layout(text)
        total = self.measure(text)
        x = (self.canvas_width - total) / 2
        # Visual order is the reverse of logical run order for RTL text.
        # The gap stored on a run separates it from its logical
        # predecessor, i.e. from the run drawn just before it here.
        prev_gap = 0.0
        for run_text, is_ar, gap in reversed(layout):
            x += prev_gap
            font = self._run_font(is_ar)
            direction = "rtl" if is_ar else "ltr"
            language = "ar" if is_ar else "en"
            draw.text(
                (x, baseline_y),
                run_text,
                font=font,
                fill=self.text_color,
                anchor="ls",
                direction=direction,
                language=language,
            )
            x += draw.textlength(
                run_text, font=font, direction=direction, language=language
            )
            prev_gap = gap

    def render(self, text: str) -> Image.Image:
        """Render one subtitle (wrapping as needed) to an RGBA image.

        The image is ``canvas_width`` wide and as tall as the wrapped
        text plus padding — overlay it near the bottom of the frame.
        """
        wrapped = self.wrap(text)
        widths = [self.measure(line) for line in wrapped]
        max_ascent = max(
            self.ar_font.getmetrics()[0], self.lat_font.getmetrics()[0]
        )
        line_h = max(
            sum(self.ar_font.getmetrics()), sum(self.lat_font.getmetrics())
        )
        text_w = int(max(widths)) if widths else 0
        text_h = int(len(wrapped) * line_h + (len(wrapped) - 1) * self.line_gap)
        box_w = text_w + 2 * self.pad_x
        box_h = text_h + 2 * self.pad_y

        img = Image.new("RGBA", (self.canvas_width, box_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        x0 = (self.canvas_width - box_w) // 2
        draw.rounded_rectangle(
            [x0, 0, x0 + box_w, box_h],
            radius=self.radius,
            fill=(*self.box_color, self.box_alpha),
        )
        baseline_y = self.pad_y + max_ascent
        for line in wrapped:
            self._draw_line(draw, line, baseline_y)
            baseline_y += line_h + self.line_gap
        return img


def render_subtitles(
    lines: Iterable[str],
    out_dir: str | Path,
    renderer: SubtitleRenderer | None = None,
    prefix: str = "sub",
) -> List[Path]:
    """Render each line to ``{prefix}{n}.png`` in ``out_dir``."""
    renderer = renderer or SubtitleRenderer()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths: List[Path] = []
    for idx, text in enumerate(lines, start=1):
        path = out / f"{prefix}{idx}.png"
        renderer.render(text).save(path)
        paths.append(path)
    return paths


def ffmpeg_overlay_command(
    video: str,
    subtitles: Sequence[Tuple[str, float, float]],
    output: str,
    y_offset: int = 240,
) -> str:
    """Build an ffmpeg command overlaying timed subtitle PNGs.

    ``subtitles`` is a list of (png_path, start_seconds, end_seconds).
    PNGs are centred horizontally and placed ``y_offset`` pixels above
    the bottom of the frame.
    """
    inputs = [f'-i "{video}"'] + [f'-i "{png}"' for png, _, _ in subtitles]
    filters = []
    current = "[0:v]"
    for i, (_, start, end) in enumerate(subtitles, start=1):
        label = f"[v{i}]"
        filters.append(
            f"{current}[{i}:v]overlay=(W-w)/2:H-h-{y_offset}"
            f":enable='between(t,{start},{end})'{label}"
        )
        current = label
    filter_complex = ";".join(filters)
    return (
        "ffmpeg " + " ".join(inputs)
        + f' -filter_complex "{filter_complex}"'
        + f' -map "{current}" -map 0:a? -c:a copy "{output}"'
    )
