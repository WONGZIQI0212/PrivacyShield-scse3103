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

VERSION = "p1-geometry-independent-v3"
PHONE, ADDRESS = "PHONE", "ADDRESS"
FONTS = {
    "en": ("Notify by phone:", "Recipient street address:"),
    "ms": ("Nombor telefon penerima:", "Alamat penghantaran penerima:"),
    "cn": ("\u6536\u4ef6\u4eba\u8054\u7edc\u7535\u8bdd\uff1a", "\u90ae\u5bc4\u5730\u5740\uff1a"),
    "mixed": ("Tel / \u8054\u7edc\u65b9\u5f0f:", "Ship address / \u6536\u4ef6\u5730\u5740:"),
}
MY = ("Johor", "Selangor", "Kedah", "Melaka")
LOCAL = ("\u67d4\u4f5b\u5dde", "\u96ea\u5170\u83aa\u5dde", "\u5409\u6253\u5dde", "\u9a6c\u516d\u7532\u5dde")


def fixture(seed, split):
    rng = random.Random(seed)
    data = {}
    band = 0 if split == "dev" else 5000
    def suffix():
        return band + rng.randrange(4000)
    def add(language, rows, style="plain"):
        data[f"{split}_{len(data) + 1:03d}_{language}"] = (style, rows)
    for index, (language, (tel, address)) in enumerate(FONTS.items()):
        for rep in range(1 if split == "dev" else 4):
            tail = suffix()
            city = rng.randrange(4)
            house = rng.choice((7, 26, 131, 235) if split == "dev" else (19, 54, 86, 154, 201, 268))
            prefix = (index + rep) % 4
            mid = (2200 if prefix == 1 else 240) + rng.randrange(100)
            p = f"+60 1{prefix} {mid} {tail:04d}"
            if rep == 2:
                mid = (3200 if index == 1 else 330) + rng.randrange(100)
                p = f"01{index}{mid}{tail:04d}"
            if rep == 3:
                p = f"(03) {2400+rng.randrange(100)} {tail:04d}"
            if language == "cn":
                location = f"\u9a6c\u6765\u897f\u4e9a{LOCAL[city]}\u7ec3\u4e60\u8def{house}\u53f7"
                if rep == 1:
                    location += "\n" + ("81200", "43200", "06000", "75450")[city]
            else:
                location = f"Unit B-{house} Jalan Latihan"
                if rep in (1, 3):
                    location += f"\nTaman Praktis {('81200','43200','06000','75450')[city]} {MY[city]}"
            mode = ("plain", "plain", "stacked", "low_contrast")[rep]
            add(language, [(tel, p, PHONE)], mode)
            add(language, [(address, location, ADDRESS)], mode)
        add(language, [("Tracking:", f"012-420 {suffix():04d}", None), (("Tel:", "Telefon:", "\u7535\u8bdd\uff1a", "Tel/\u7535\u8bdd:")[index], f"+60 12-412 {suffix():04d}", PHONE)], "columns")
    add("foreign", [("\u7535\u8bdd\uff1a", f"+86 138 0193 {suffix():04d}", None)])
    add("foreign", [("\u5730\u5740\uff1a", "\u4e2d\u56fd\u5e7f\u4e1c\u7701\u5e7f\u5dde\u5e02\u7ec3\u4e60\u8def" + str(rng.randrange(40,70) + (0 if split == "dev" else 50)) + "\u53f7", None)])
    add("negative", [("Parcel tracking:", f"012-488 {suffix():04d}", None)])
    add("negative", [("COD:", f"RM {18 if split == 'dev' else 27}.{rng.randrange(10,99)}", None), ("Order:", f"DEMO-MY-{(1 if split == 'dev' else 2)}{rng.randrange(10000,99999)}", None)])
    add("negative", [])
    add("negative", [("", f".....  ~  //  {rng.randrange(1,9)}  {3 if split == 'dev' else 8}  .  .", None)], "low_contrast")
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split", choices=("dev", "blind"), required=True)
    p.add_argument("--seed-file", type=Path, required=True)
    p.add_argument("--snapshot", type=Path, required=True)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--tag", required=True)
    a = p.parse_args()
    seed = int(a.seed_file.read_text(encoding="utf-8").strip())
    data = fixture(seed, a.split)
    font = base.ImageFont.truetype(str(Path(base.os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "msyh.ttc"), 39)
    for key, (style, rows) in data.items():
        _, labels, truth = base.render(rows, style, font)
        for entry in [*labels, *truth]:
            x, y, X, Y = entry["box_xyxy"]
            if not (0 <= x < X <= base.SIZE[0] and 0 <= y < Y <= base.SIZE[1]):
                raise ValueError(f"{key} would clip a label/value at frame boundary")
    # Fingerprint the exact text/variants for paired comparability; never publish text.
    manifest = hashlib.sha256(json.dumps(data, ensure_ascii=True, sort_keys=True).encode()).hexdigest()
    cached = base.cases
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
                str(a.models.resolve()), "--methods", "hybrid", "--output", str(a.output.resolve()),
                "--tag", f"{VERSION}/{a.split}/{manifest}/{a.tag}"]
    print(f"{VERSION} {a.split}: {len(data)} cases, fixture sha256 {manifest}", flush=True)
    try:
        base.main()
    finally:
        base.cases, base.evaluate, sys.argv = cached, original, argv


if __name__ == "__main__":
    main()

\n