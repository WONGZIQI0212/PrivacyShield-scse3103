"""Independent synthetic rerun for value localization. No real inputs."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evaluation.experiments import p1_design_static as base

VERSION = "p1-address-counterfactual-holdout-v1"
PHONE, ADDRESS = "PHONE", "ADDRESS"
FONT = Path(r"C:\Windows\Fonts\msyhl.ttc")
CITIES = ("Sabah", "Sarawak", "Negeri Sembilan", "Kelantan")
ZH = ("\u6c99\u5df4\u5dde", "\u7802\u62c9\u8d8a\u5dde", "\u68ee\u7f8e\u5170\u5dde", "\u5409\u5170\u4e39\u5dde")
POST = ("88450", "93250", "70300", "15200")


def fixture(seed, split):
    rng = random.Random(seed)
    data = {}
    def add(bucket, rows, style):
        data[f"{split}_{len(data)+1:03d}_{bucket}"] = (style, rows)
    for i in range(13):
        state = rng.randrange(4)
        num = 612 + i*17 + rng.randrange(17)
        road = ("Jalan Cempaka Latihan", "Lorong Senja Rekaan", "Persiaran Merbau Ujian")[i%3]
        style = ("banner", "inset", "shadow", "stacked")[i%4]
        lang = "mixed" if i <= 7 else "cn" if i <= 10 else "en" if i == 11 else "ms"
        label = ("SHIP TO / \u6536\u4ef6\u5730\u5740:", "\u5730\u5740 / Receiver:", "Alamat / \u5bc4\u9001\u5730\u5740:",
                 "Delivery address (\u4f4f\u5740):", "\u9001\u8d27\u8def\u7ebf / Address:")[i%5]
        locator = ("No. ", "No ", "Lot ", "Unit R-")[i%4]
        value = f"{locator}{num} {road}"
        if i in (1,3,7,10,12):
            value += f"\n{POST[state]} {CITIES[state]}"
        if i in (4,8,9,10):
            value = f"\u9a6c\u6765\u897f\u4e9a{ZH[state]}\u6842\u9999\u8def{num}\u53f7"
            if i in (9,10):
                value += f"\n{POST[state]}"
        if lang == "cn":
            label = "\u9001\u4ef6\u5730\u5740\uff1a"
        if lang == "en":
            label = "Destination address:"
        if lang == "ms":
            label = "Alamat destinasi:"
        rows = [(label, value, ADDRESS)]
        if i in (2,6):
            rows += [("INVOICE:", f"{POST[(state+1)%4]}-DL", None)]
            style = "columns"
        add(lang, rows, style)
    add("china", [("\u6536\u8d27\u5730\u5740 / Ship to:", "\u4e2d\u56fd\u798f\u5efa\u7701\u6cc9\u5dde\u5e02\u6842\u9999\u8def612\u53f7", None)], "shadow")
    add("negative", [("Invoice No.:", "93250-612", None), ("Postcode:", "93250", None)], "columns")
    add("negative", [("Route / \u8def\u7ebf:", "Lot 749 Jalan Rekaan Hub", None)], "banner")
    return data


def styled_render(fields, style, font):
    size = base.SIZE
    bg = (230, 235, 238) if style == "shadow" else (244, 248, 249)
    ink = (149, 156, 161) if style == "shadow" else (31, 44, 50)
    image = base.Image.new("RGB", size, bg)
    draw = base.ImageDraw.Draw(image)
    frame = (18, 43, 1258, 305)
    draw.rectangle(frame, outline=(175, 180, 180), width=2)
    if style == "banner":
        draw.rectangle((19, 44, 1257, 55), fill=(104, 125, 132))
    if style == "columns":
        draw.line((629, 36, 629, 275), fill=(149, 159, 161), width=2)
    label_boxes, truth = [], []
    y = 77
    def put(text,x,y):
        draw.text((x,y), text, font=font, fill=ink)
        return list(draw.textbbox((x,y),text,font=font))
    for i,(label,value,category) in enumerate(fields):
        x = 115 if style == "inset" else 42
        if style == "columns":
            x = 57 if i == 0 else 655
        lb = put(label,x,y)
        label_boxes.append({"field_index":i,"box_xyxy":lb})
        if style == "stacked":
            y += 61
            x += 16
        else:
            x += round(draw.textlength(label,font=font)) + (41 if style == "inset" else 11)
        lines = [put(line,x,y+n*52) for n,line in enumerate(value.split("\n"))]
        truth.append({"field_index":i,"category":category,
                      "box_xyxy":[min(b[0] for b in lines),min(b[1] for b in lines),
                                   max(b[2] for b in lines),max(b[3] for b in lines)],
                      "line_boxes_xyxy":lines})
        if style != "columns":
            y += 54*len(lines)+12
    return base.np.asarray(image)[:, :, ::-1].copy(), label_boxes, truth


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split", choices=("blind",), required=True)
    p.add_argument("--seed-file", type=Path, required=True)
    p.add_argument("--snapshot", type=Path, required=True)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--tag", required=True)
    a = p.parse_args()
    seed = int(a.seed_file.read_text(encoding="utf-8").strip())
    data = fixture(seed, a.split)
    font = base.ImageFont.truetype(str(FONT), 39)
    for key, (style, rows) in data.items():
        _, labels, truth = styled_render(rows, style, font)
        for entry in [*labels, *truth]:
            x, y, X, Y = entry["box_xyxy"]
            if not (0 <= x < X <= base.SIZE[0] and 0 <= y < Y <= base.SIZE[1]):
                raise ValueError(f"{key} would clip a label/value at frame boundary")
    # Fingerprint the exact text/variants for paired comparability; never publish text.
    manifest = hashlib.sha256(json.dumps(data, ensure_ascii=True, sort_keys=True).encode()).hexdigest()
    cached = base.cases
    previous_render = base.render
    base.render = styled_render
    base.cases = lambda _suite: ((key, style, rows) for key, (style, rows) in data.items())
    original = base.evaluate
    def evaluate(truth, predictions):
        out = original(truth, predictions)
        coverage = []
        for t in truth:
            if t["category"] is None:
                continue
            tbox = t["box_xyxy"]
            good = [(base.intersection(tbox, d["box_xyxy"]) / base.area(tbox), d["category"])
                    for d in predictions if d["category"] == t["category"] or
                    (d["category"] == "UNCERTAIN" and d["proposed_category"] == t["category"])]
            coverage.append(max(good, default=(0., "none")))
        out["appropriate_candidate_value_coverage"] = coverage
        return out
    base.evaluate = evaluate
    argv = sys.argv
    sys.argv = [str(Path(__file__)), "--root", str(a.snapshot.resolve()), "--models",
                str(a.models.resolve()), "--methods", "hybrid", "--font", str(FONT), "--output", str(a.output.resolve()),
                "--tag", f"{VERSION}/{a.split}/{manifest}/{a.tag}"]
    print(f"{VERSION} {a.split}: {len(data)} cases, fixture sha256 {manifest}", flush=True)
    try:
        base.main()
    finally:
        base.cases, base.render, base.evaluate, sys.argv = cached, previous_render, original, argv


if __name__ == "__main__":
    main()

\n