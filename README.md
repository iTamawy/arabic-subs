# arabic-subs

**Arabic subtitle PNGs for vertical video** (TikTok / Reels / Shorts),
with correct letter shaping, right-to-left order, and mixed
Arabic/Latin lines like «جربت Strands مع Gemini».

[العربية بالأسفل](#بالعربية)

## The bug this fixes

Drawing Arabic with Pillow breaks in two opposite ways:

1. **Pillow without libraqm** cannot shape Arabic at all — letters come
   out disconnected and reversed. Most Windows installs are like this.
2. **Pillow with libraqm** shapes text itself. If you *also* pre-shape
   with `arabic_reshaper` + `python-bidi` (the classic workaround for
   case 1), the text is processed twice and comes out garbled.

This project was born from case 2: subtitles that looked right in code
and broken on screen. The fix is to always pass **logical-order** text
and let raqm shape it — and to split mixed Arabic/Latin lines into
runs, each drawn with its own font and direction.

## Install

```bash
git clone https://github.com/iTamawy/arabic-subs.git
cd arabic-subs
pip install .
```

(PyPI release planned; until then, install from GitHub.)

Requires Pillow built with libraqm. Check:

```python
from PIL import features
features.check("raqm")  # must be True
```

No raqm on your platform? See [`khatt`](https://pypi.org/project/khatt/),
which shapes Arabic with HarfBuzz and needs no system libraries.

You also need an Arabic font. Free options: **Noto Sans Arabic** or
**Noto Kufi Arabic** from Google Fonts. Common system paths are
detected automatically; otherwise pass `ar_font_path=...`.

## Usage

```python
from arabic_subs import SubtitleRenderer, render_subtitles

# One subtitle -> transparent RGBA image, 1080px wide
renderer = SubtitleRenderer()
img = renderer.render("جربت Strands مع Gemini — ورد عليّا بالمصري!")
img.save("sub1.png")

# A whole script -> sub1.png, sub2.png, ...
lines = [
    "عملت مساعد ذكاء اصطناعي… على اللابتوب بتاعي!",
    "كنت عايز حد يفهم عربي، ويرد عليّا بالمصري، من غير اشتراكات.",
]
render_subtitles(lines, "subs/")
```

Overlay on video with ffmpeg (timed PNGs):

```python
from arabic_subs import ffmpeg_overlay_command

cmd = ffmpeg_overlay_command(
    "input.mp4",
    [("subs/sub1.png", 0.0, 3.5), ("subs/sub2.png", 3.5, 7.0)],
    "output.mp4",
)
print(cmd)  # run it in your shell
```

## Options

`SubtitleRenderer` defaults target 1080-wide vertical video. Useful
knobs: `font_size`, `canvas_width`, `max_width` (wrap width),
`pad_x`/`pad_y`, `box_alpha`, `radius`, `text_color`, `box_color`,
`ar_font_path`, `lat_font_path`.

## Roadmap

- SRT input (parse timings, render all cues)
- Optional `khatt` backend for platforms without raqm
- ASS/SSA export for editors that prefer styled subtitles

## License

MIT

---

## بالعربية

**arabic-subs** بيولّد صور ترجمة عربية شفافة (PNG) للفيديوهات
العمودية (تيك توك / ريلز / شورتس)، بتشكيل حروف صحيح واتجاه
يمين-لشمال، وبيتعامل مع الجمل المخلوطة عربي وإنجليزي زي
«جربت Strands مع Gemini».

المشكلة اللي بيحلها: رسم العربي بـ Pillow بيبوظ بطريقتين عكس بعض —
من غير مكتبة raqm الحروف بتطلع مفككة ومعكوسة، ومع raqm لو شكّلت
النص قبلها بـ `arabic_reshaper` بيتمعالج مرتين وبيطلع بايظ. الحل:
النص يفضل دايماً بترتيبه المنطقي وraqm هو اللي يشكّله.

التثبيت: انسخ الريبو من GitHub وشغّل `pip install .` (لسه مش على PyPI) — ولازم Pillow مبنية بـ raqm
(اتأكد بـ `features.check("raqm")`) وخط عربي زي Noto Sans Arabic.
