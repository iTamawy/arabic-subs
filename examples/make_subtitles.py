"""Render a small Arabic subtitle set and print the ffmpeg command.

Run from the repo root after `pip install -e .`:

    python examples/make_subtitles.py
"""

from arabic_subs import ffmpeg_overlay_command, render_subtitles

LINES = [
    "عملت مساعد ذكاء اصطناعي… على اللابتوب بتاعي!",
    "كنت عايز حد يفهم عربي، ويرد عليّا بالمصري، من غير اشتراكات.",
    "جربت Strands مع Gemini — أول مرة رد عليّا بالمصري.",
    "دي البداية بس… اللي جاي أقوى. تابعني.",
]

# (start, end) in seconds for each line
TIMES = [(0.0, 3.5), (3.5, 7.5), (7.5, 11.0), (11.0, 14.0)]


def main() -> None:
    paths = render_subtitles(LINES, "subs")
    for path in paths:
        print("wrote", path)
    timed = [(str(p), start, end) for p, (start, end) in zip(paths, TIMES)]
    print("\nOverlay them on your video with:")
    print(ffmpeg_overlay_command("input.mp4", timed, "output.mp4"))


if __name__ == "__main__":
    main()
