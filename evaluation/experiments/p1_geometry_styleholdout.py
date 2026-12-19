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

VERSION = "p1-geometry-styleholdout-v1"
PHONE, ADDRESS = "PHONE", "ADDRESS"
LABELS = {
    "mixed": (("Telephone / \u53d6\u4ef6\u8054\u7edc:", "Drop-off / \u6536\u8d27\u5730\u5740:"),
              ("\u624b\u673a\u53f7 Mobile:", "\u90ae\u5bc4 Delivery to:"),
              ("Recipient \u7535\u8bdd\uff1a", "Address / \u6536\u4ef6\u4eba\u5730\u5740\uff1a")),
    "en": (("Delivery contact number:", "Consignee address:"),),
    "ms": (("Telefon untuk penghantaran:", "Alamat penerima:"),),
    "cn": (("\u6536\u4ef6\u8054\u7cfb\u53f7\u7801\uff1a", "\u9001\u8d27\u5730\u5740\uff1a"),),
}
LOCAL_EN = ("Perak", "Pahang", "Perlis", "Terengganu")
LOCAL_ZH = ("\u9739\u96f3\u5dde", "\u5f6d\u4ea8\u5dde", "\u73bb\u7483\u5e02", "\u767b\u5609\u697c\u5dde")
POST = ("31400", "25500", "01000", "20100")
FONT = Path(r"C:\Windows\Fonts\simsun.ttc")


def fixture(seed, split):
    rng = random.Random(seed)
    data = {}
    def add(bucket, rows, style):
        data[f"{split}_{len(data)+1:03d}_{bucket}"] = (style, rows)
    for lang, groups in LABELS.items():
        repeats = 8 if lang == "mixed" else 2
        for i in range(repeats):
            tel, address = groups[(i + rng.randrange(len(groups))) % len(groups)]
            city = rng.randrange(4)
            house = 320 + i * 32 + rng.randrange(32)
            suffix = 9000 + rng.randrange(1000)
            cell = f"57{rng.randrange(10)} {suffix}"
            phone = (f"+60 17 {cell}", f"017-{cell}", f"016 {cell}",
                     f"(05) 68{rng.randrange(100):02d} {suffix}")[i % 4]
            if lang == "cn" or (lang == "mixed" and i in (1, 4, 6)):
                location = f"\u9a6c\u6765\u897f\u4e9a{LOCAL_ZH[city]}\u9759\u6ee8\u8def{house}\u53f7"
            else:
                location = f"No. {house}, Lorong Bintang Latihan"
            if i % 2:
                location += f"\n{POST[city]} {LOCAL_ZH[city] if lang == 'cn' else LOCAL_EN[city]}"
            mode = ("banner", "inset", "shadow", "stacked")[i % 4]
            pt = [(tel, phone, PHONE)]
            at = [(address, location, ADDRESS)]
            if lang == "mixed" and i in (3, 5):
                pt += [("Ref / \u8ba2\u5355:", f"017-57{rng.randrange(10)} {9000+rng.randrange(1000)}", None)]
                mode = "columns"
            add(lang, pt, mode)
            add(lang, at, ("banner", "inset", "shadow", "stacked")[i % 4])
    add("foreign", [("Mobile \u6536\u4ef6:", "+86 156 0182 9821", None)], "stacked")
    add("foreign", [("Ship to \u5730\u5740:", "\u4e2d\u56fd\u6c5f\u82cf\u7701\u5357\u4eac\u5e02\u7ec3\u4e60\u8def33\u53f7", None)], "banner")
    add("foreign", [("Phone / Tel:", "+65 6890 9782", None)], "inset")
    add("negative", [("Consignment \u8fd0\u5355:", "017-578 9588", None)], "shadow")
    add("negative", [("Reference / \u8ba2\u5355:", "DEMO-DR-412909", None)], "banner")
    add("negative", [], "inset")
    return data


def styled_render(fields, style, font):
    size = base.SIZE
    bg = (246, 243, 232) if style == "shadow" else (251, 249, 244)
    ink = (133, 131, 124) if style == "shadow" else (20, 33, 38)
    image = base.Image.new("RGB", size, bg)
    draw = base.ImageDraw.Draw(image)
    frame = (30, 20, 1250, 292)
    draw.rectangle(frame, outline=(175, 180, 180), width=2)
    if style == "banner":
        draw.rectangle((31, 21, 1249, 35), fill=(104, 125, 132))
    if style == "columns":
        draw.line((629, 36, 629, 275), fill=(149, 159, 161), width=2)
    label_boxes, truth = [], []
    y = 66
    def put(text,x,y):
        draw.text((x,y), text, font=font, fill=ink)
        return list(draw.textbbox((x,y),text,font=font))
    for i,(label,value,category) in enumerate(fields):
        x = 89 if style == "inset" else 56
        if style == "columns":
            x = 57 if i == 0 else 655
        lb = put(label,x,y)
        label_boxes.append({"field_index":i,"box_xyxy":lb})
        if style == "stacked":
            y += 61
            x += 16
        else:
            x += round(draw.textlength(label,font=font)) + (32 if style == "inset" else 15)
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