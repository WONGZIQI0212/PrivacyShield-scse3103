"""Produce versioned English HTML reports while retaining the historical kit."""
from contextlib import redirect_stdout
from html import escape
from io import StringIO
from pathlib import Path

from evaluation.experiments.p1_open_comparison import main

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "P1_Design_Kit"


def build():
    stream = StringIO()
    with redirect_stdout(stream):
        main()
    rows = [line.split("|")[1:-1] for line in stream.getvalue().split("## Miss")[0].splitlines()
            if line.startswith("|") and not line.startswith("|---")]
    table = []
    for index, row in enumerate(rows):
        tag = "th" if index == 0 else "td"
        cells = "".join(f"<{tag}>{escape(value.strip())}</{tag}>" for value in row)
        table.append(f"<tr>{cells}</tr>")
    for stem, title, detail in (
        ("P1_Design", "Field ownership and source geometry",
         "A complete private phone caption and a separately confirmed number must belong to "
         "one field. A translated role alone cannot establish ownership. The address path checks "
         "the owner, civic line, geographic context and source boundaries. R18 preserved earlier "
         "proposals for review but lost two Malay hits. Only 20 of 36 target envelopes had at least "
         "95% coverage even with review proposals. R19 tests Chinese and bilingual road syntax."),
        ("P1_PoC", "What the Studio upload exposed",
         "A 65-frame fictional H.264 clip contained two address appearances lasting 67 and 400 ms. "
         "Ordinary sampling at frames 0, 30 and 60 missed both. Offline luminance changes supplied "
         "four additional timestamp hints. Frames 10 and 45 matched both targets, while 25 and 58 "
         "were blank. Neither run had a sampled miss or incorrect box. Both local TestClient jobs "
         "reached review and cleaned up their media. The R18 wrapper measured source detections. "
         "Phone events, browser capture and exported pixels remain unverified."),
    ):
        original = (KIT / f"{stem}.html").read_text(encoding="utf8")
        section = f"""<section><h1>{title}</h1>
        <p>17 December 2026 · Open synthetic development · Active v10 retained</p>
        <p>{detail}</p><h2>Matched RapidOCR comparisons</h2>
        <p>Each result gives TP/FP/FN (precision, recall). Same-class one-to-one IoU ≥ 0.50.
        Review-only outputs receive no automatic credit. Focus rows repeat a subset of the
        preceding scenes. The separate 20-scene no-postcode set improved from R16 at 10/0/2
        to R18 at 12/0/0.</p><table>{''.join(table)}</table>
        <p>All eight primary cells failed the joint requirement of precision and recall above
        90%. No combined candidate was promoted. The local regression run passed 322 tests
        with one Starlette deprecation warning. Recorded acceptance remains pending.</p>
        <h2>Earlier design evidence follows</h2></section>"""
        before, marker, after = original.partition("</style>")
        assert marker and len(rows) == 16
        (KIT / f"{stem}_Open_20261217.html").write_text(
            before + marker + section + after, encoding="utf8")


if __name__ == "__main__":
    build()
