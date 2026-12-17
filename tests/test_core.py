import pytest

from arabic_subs import check_raqm, ffmpeg_overlay_command, split_runs
from arabic_subs.core import is_arabic_char

needs_raqm = pytest.mark.skipif(
    not check_raqm(), reason="Pillow built without libraqm"
)


def test_is_arabic_char():
    assert is_arabic_char("ع")
    assert is_arabic_char("ـ")  # tatweel
    assert not is_arabic_char("a")
    assert not is_arabic_char("5")


def test_split_runs_pure_arabic():
    assert split_runs("مرحبا بالعالم") == [("مرحبا بالعالم", True)]


def test_split_runs_mixed():
    runs = split_runs("جربت Strands مع Gemini")
    assert [is_ar for _, is_ar in runs] == [True, False, True, False]
    assert "".join(text for text, _ in runs) == "جربت Strands مع Gemini"


def test_split_runs_empty():
    assert split_runs("") == []


def test_ffmpeg_overlay_command():
    cmd = ffmpeg_overlay_command(
        "in.mp4", [("subs/sub1.png", 0.0, 3.5)], "out.mp4"
    )
    assert cmd.startswith("ffmpeg")
    assert "between(t,0.0,3.5)" in cmd
    assert "out.mp4" in cmd


@needs_raqm
def test_render_produces_image():
    from arabic_subs import SubtitleRenderer

    renderer = SubtitleRenderer()
    img = renderer.render("جربت Strands مع Gemini — ورد عليّا بالمصري!")
    assert img.mode == "RGBA"
    assert img.width == 1080
    assert img.height > 0


@needs_raqm
def test_wrap_respects_max_width():
    from arabic_subs import SubtitleRenderer

    renderer = SubtitleRenderer(max_width=400)
    lines = renderer.wrap("دي جملة عربية طويلة شوية عشان تتقسم على سطرين")
    assert len(lines) >= 2
    for line in lines:
        assert renderer.measure(line) <= 400 or len(line.split()) == 1
