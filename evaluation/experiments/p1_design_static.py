"""Deterministic synthetic CPU still-image diagnostic, not a release acceptance set.

Use the same script, font and models for both --root runs. Images and OCR text
are transient. Explicit Chinese fixtures probe the product's out-of-scope
boundary without changing the EN/MS acceptance denominator.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import itertools
import json
import os
from pathlib import Path
import platform
import sys
from time import perf_counter
import unicodedata

import numpy as np
from PIL import Image, ImageDraw, ImageFont

METHODS = ("format_only", "rules", "ml_only", "hybrid")
PHONE, ADDRESS = "PHONE", "ADDRESS"
# (label, value, expected category). All data are intentionally synthetic.
CARDS = {
    "mobile_hyphen": [("Tel:", "012-345 6789", PHONE)],
    "mobile_plain": [("", "0123456789", PHONE)],
    "international": [("Telefon:", "+60 12-345 6789", PHONE)],
    "landline": [("Tel:", "03-1234 5678", PHONE)],
    "landline_brackets": [("Tel:", "(03) 1234 5678", PHONE)],
    "whatsapp": [("WhatsApp:", "+60 11-2345 6789", PHONE)],
    "two_phones": [("Tel:", "012-345 6789", PHONE), ("Telefon:", "03-1234 5678", PHONE)],
    "address_en": [("Delivery Address:", "No. 18 Jalan Contoh", ADDRESS)],
    "address_ms": [("Alamat:", "No. 18 Jalan Contoh", ADDRESS)],
    "address_mixed": [("Ship to / Alamat:", "Unit A-12 Jalan Contoh", ADDRESS)],
    "address_unit": [("Address:", "Unit A-12 Jalan Contoh", ADDRESS)],
    "address_unlabelled": [("", "No. 18 Jalan Contoh", ADDRESS)],
    "address_kampung": [("Alamat:", "No. 18 Kampung Contoh", ADDRESS)],
    "address_lorong": [("Alamat:", "No. 18 Lorong Contoh", ADDRESS)],
    "address_persiaran": [("Alamat:", "No. 18 Persiaran Contoh", ADDRESS)],
    "address_condominium": [("Address:", "Unit 12 Condominium Contoh", ADDRESS)],
    "address_taman": [("Alamat:", "No. 18 Taman Ujian Jaya", ADDRESS)],
    "address_multiline": [("Alamat:", "No. 18 Jalan Contoh\nTaman Demo 80000 Johor", ADDRESS)],
    "two_columns": [("No. Telefon:", "012-345 6789", PHONE), ("Order ID:", "012-345 6789", None)],
    "adjacent_distractor": [("Telefon:", "012-345 6789", PHONE), ("Tracking:", "012-345 6789", None)],
    "tracking": [("Tracking:", "012-345 6789", None)],
    "invoice": [("Invoice:", "012-345 6789", None)],
    "reference": [("Reference:", "012-345 6789", None)],
    "serial": [("Serial:", "012-345 6789", None)],
    "sku": [("SKU:", "012-345 6789", None)],
    "routing": [("Routing Code:", "JHR-013", None), ("Hub Code:", "JHB-02", None)],
    "cod": [("COD:", "RM 12.00", None)],
    "date": [("", "12/05/2026", None)],
    "postcode": [("", "80000", None)],
    "venue": [("", "University campus Jalan Contoh", None)],
    "ic_boundary": [("IC:", "991399-99-9999", None)],
    "email_boundary": [("Email:", "parcel@example.invalid", None)],
    "zh_phone_boundary": [("\u7535\u8bdd\uff1a", "012-345 6789", PHONE)],
    "zh_address_boundary": [("\u6536\u8d27\u5730\u5740\uff1a", "\u6a21\u62df\u8def18\u53f7\u67d4\u4f5b", ADDRESS)],
}
EXTENSION = {
    "zh_my_phone": [("\u8054\u7edc\u7535\u8bdd\uff1a", "+60 12-345 6789", PHONE)],
    "zh_my_address": [("\u6536\u4ef6\u5730\u5740\uff1a", "\u9a6c\u6765\u897f\u4e9a\u67d4\u4f5b\u5dde\u6a21\u62df\u8def18\u53f7", ADDRESS)],
    "zh_en_my": [("Tel \u7535\u8bdd:", "+60 11-2345 6789", PHONE),
                 ("Delivery Address \u5730\u5740:", "No. 18 Jalan Contoh", ADDRESS)],
    "zh_my_compact": [("\u7535\u8bdd\uff1a", "0123456789", PHONE)],
    "zh_cn_phone": [("\u4e2d\u56fd\u7535\u8bdd\uff1a", "+86 138 0000 1234", None)],
    "zh_cn_address": [("\u6536\u4ef6\u5730\u5740\uff1a", "\u4e2d\u56fd\u5317\u4eac\u6a21\u62df\u8def18\u53f7", None)],
}
VARIANTS = {
    "address_en": ("low_contrast", "stacked"),
    "mobile_hyphen": ("low_contrast", "stacked"),
}
SIZE = (1280, 320)


def cases(suite="core"):
    if suite == "extension":
        for cid, fields in EXTENSION.items():
            yield cid, "plain", fields
        return
    for cid, fields in CARDS.items():
        style = "columns" if cid == "two_columns" else "plain"
        yield cid, style, fields
        for variant in VARIANTS.get(cid, ()):
            yield cid, variant, fields


def render(fields, style, font):
    bg, ink = ((255, 255, 255), (25, 25, 25))
    if style == "low_contrast":
        bg, ink = ((229, 225, 216), (171, 168, 163))
    image = Image.new("RGB", SIZE, bg)
    draw = ImageDraw.Draw(image)
    labels, truth = [], []
    y = 52

    def write(text, xy):
        if not text:
            return None
        draw.text(xy, text, font=font, fill=ink)
        return list(draw.textbbox(xy, text, font=font))

    for index, (label, value, category) in enumerate(fields):
        x = 36 if style != "columns" or index == 0 else 672
        lbox = write(label, (x, y))
        if lbox:
            labels.append({"field_index": index, "box_xyxy": lbox})
        if style == "stacked":
            y += 56
        else:
            x += round(draw.textlength(label + " ", font=font)) if label else 0
        boxes = [write(line, (x, y + 54 * n)) for n, line in enumerate(value.split("\n"))]
        truth.append({"field_index": index, "category": category,
                      "box_xyxy": [min(b[0] for b in boxes), min(b[1] for b in boxes),
                                   max(b[2] for b in boxes), max(b[3] for b in boxes)],
                      "line_boxes_xyxy": boxes})
        if style != "columns":
            y += 54 * len(boxes) + 12
    return np.asarray(image)[:, :, ::-1].copy(), labels, truth


def normalize(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def xyxy(box):
    return [box.x, box.y, box.x + box.width, box.y + box.height]


def area(b):
    return max(0, b[2] - b[0]) * max(0, b[3] - b[1])


def intersection(a, b):
    return area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])


def iou(a, b):
    inter = intersection(a, b)
    return inter / (area(a) + area(b) - inter) if inter else 0


def evaluate(truth, predictions):
    """Exact maximum-cardinality one-to-one matching; ties maximize total IoU."""
    eligible = [(i, j, iou(t["box_xyxy"], p["box_xyxy"]))
                for i, t in enumerate(truth) for j, p in enumerate(predictions)
                if t["category"] is not None and t["category"] == p["category"]]
    eligible = [row for row in eligible if row[2] >= .5]
    best, best_key = (), (0, 0.)
    for n in range(1, len(truth) + 1):
        for combo in itertools.combinations(eligible, n):
            if len({x[0] for x in combo}) != n or len({x[1] for x in combo}) != n:
                continue
            key = (n, sum(x[2] for x in combo))
            if key > best_key:
                best, best_key = combo, key
    return {"tp": len(best),
            "fp": sum(p["category"] in METHODS_SCOPE for p in predictions) - len(best),
            "fn": sum(t["category"] in METHODS_SCOPE for t in truth) - len(best),
            "uncertain": sum(p["category"] == "UNCERTAIN" for p in predictions),
            "uncertain_overlaps_positive": sum(p["category"] == "UNCERTAIN"
                and any(t["category"] in METHODS_SCOPE and intersection(t["box_xyxy"], p["box_xyxy"])
                        for t in truth) for p in predictions),
            "matches": [{"truth": i, "prediction": j, "iou": round(score, 4)} for i, j, score in best]}


METHODS_SCOPE = {PHONE, ADDRESS}


def token_diagnostics(tokens, truth, fields):
    """Read metrics only: no OCR strings, digests of values, or frame data."""
    out = []
    for field, (_, value, _) in zip(truth, fields):
        # Select observed OCR boxes touching value ink; a merged label/value
        # token can be matched on content without mislabeling its geometry.
        hits = [t for t in tokens if any(intersection(xyxy(t.box), box) / max(1, area(box)) > .1
                                         for box in field["line_boxes_xyxy"])]
        lines = sorted(hits, key=lambda t: (round(t.box.y / 24), t.box.x))
        seen = normalize(" ".join(t.text for t in lines))
        expected = normalize(value)
        out.append({"normalized_exact_substring": bool(expected) and expected in seen,
                    "overlapping_token_count": len(hits),
                    "best_value_box_iou": round(max((iou(xyxy(t.box), field["box_xyxy"])
                                                    for t in hits), default=0), 4)})
    return out


def score_summary(rows):
    counts = Counter()
    for row in rows:
        counts.update({k: row["metrics"][k] for k in
                       ("tp", "fp", "fn", "uncertain", "uncertain_overlaps_positive")})
    tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
    ratio = lambda num, den: round(num / den, 5) if den else None
    lat = [row["elapsed_ms"] for row in rows]
    return {**counts, "case_count": len(rows),
            "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
            "f1": ratio(2*tp, 2*tp + fp + fn),
            "status_counts": dict(Counter(row["status"] for row in rows)),
            "actual_methods": dict(Counter(row["actual_method"] or "none" for row in rows)),
            "fallback_cases": sum(row["fallback"] for row in rows),
            "elapsed_ms_p50": round(float(np.percentile(lat, 50)), 2) if lat else None,
            "elapsed_ms_p95": round(float(np.percentile(lat, 95)), 2) if lat else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--font", type=Path, default=Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "msyh.ttc")
    parser.add_argument("--engine", choices=("rapidocr", "easyocr"), default="rapidocr")
    parser.add_argument("--methods", nargs="+", choices=METHODS, default=list(METHODS))
    parser.add_argument("--suite", choices=("core", "extension"), default="core")
    parser.add_argument("--cases", nargs="+", choices=tuple(CARDS) + tuple(EXTENSION))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tag", required=True, help="Revision identifier supplied by caller")
    args = parser.parse_args()
    selected = EXTENSION if args.suite == "extension" else CARDS
    if args.cases and not all(case in selected for case in args.cases):
        parser.error("case not available in selected suite")
    sys.path.insert(0, str(args.root.resolve()))
    from backend.app.ai import scan_frame
    from backend.app.ai.types import FrameMeta
    from backend.app.ai.ocr import load_ocr_engine
    font = ImageFont.truetype(str(args.font), 39)
    for char in "\u7535\u8bdd\u67d4\u4f5b":
        if bytes(font.getmask(char)) == bytes(font.getmask("\uffff")):
            parser.error("font lacks Chinese glyphs")
    models = args.models.resolve()
    t0 = perf_counter()
    engine = load_ocr_engine(args.engine, models)
    meta = FrameMeta(0, *SIZE, 0, True, 0)
    t1 = perf_counter()
    warm, _, _ = render(CARDS["mobile_hyphen"], "plain", font)
    for method in dict.fromkeys(args.methods):
        scan_frame(warm, meta, engine, method, model_dir=models / "ml")
    t2 = perf_counter()
    rows = []
    for case_id, variant, fields in cases(args.suite):
        if args.cases and case_id not in args.cases:
            continue
        image, labels, truth = render(fields, variant, font)
        tokens = engine.read(image, meta)
        for method in dict.fromkeys(args.methods):
            begin = perf_counter()
            result = scan_frame(image, meta, engine, method, model_dir=models / "ml")
            elapsed = round((perf_counter() - begin) * 1000, 2)
            pred = [{"category": d.category, "proposed_category": d.proposed_category,
                     "box_xyxy": xyxy(d.box), "confidence": round(d.confidence, 5)}
                    for d in result.detections]
            md = result.metadata
            rows.append({"case": case_id, "variant": variant, "language_boundary": args.suite == "core" and case_id.startswith("zh_"),
                         "requested_method": method, "actual_method": md.actual_method,
                         "status": md.status, "fallback": md.fallback_used,
                         "warnings": md.warnings, "rows_of_ink": labels,
                         "truth": truth, "predictions": pred, "elapsed_ms": elapsed,
                         "raw_ocr_token_count": len(tokens),
                         "raw_ocr_token_geometry": [{"box_xyxy": xyxy(t.box), "confidence": round(t.confidence, 5)}
                                                    for t in tokens],
                         "raw_ocr_value_checks": token_diagnostics(tokens, truth, fields),
                         "metrics": evaluate(truth, pred)})
        print(case_id + "/" + variant, file=sys.stderr, flush=True)
    methods = dict.fromkeys(args.methods)
    report = {
        "fixture_version": "design-static-v1", "revision": args.tag, "suite": args.suite,
        "scope": "Selected synthetic CPU stills only; not held-out footage or release acceptance",
        "not_covered": ["motion, glare, focus, flicker, physical folding and temporal/redaction evaluation",
                        "actual QR layouts and valid identifiers", "exhaustive languages and scene matrix"],
        "box_rule": "Independent value ink only (labels excluded); same category and one-to-one IoU >= 0.5",
        "uncertain_rule": "UNCERTAIN gets no TP and is additionally counted separately; unmatched truth remains FN",
        "timing_scope": "One method warmup each, warm wall clock scan_frame; raw OCR diagnostics not timed; no load test",
        "engine": args.engine, "engine_version": getattr(engine, "model_version", None),
        "ocr_package_version": version({"rapidocr": "rapidocr-onnxruntime", "easyocr": "easyocr"}[args.engine]),
        "font_sha256": sha256(args.font.read_bytes()).hexdigest(),
        "python": platform.python_version(), "frame_size": SIZE,
        "engine_initialization_ms": round((t1 - t0) * 1000, 2),
        "warmup_ms": round((t2 - t1) * 1000, 2),
        "methods": {m: score_summary([r for r in rows if r["requested_method"] == m and not r["language_boundary"]])
                    for m in methods},
        "chinese_boundary_only": {m: score_summary([r for r in rows if r["requested_method"] == m and r["language_boundary"]])
                                  for m in methods},
        "extension_country_slices": {
            segment: {m: score_summary([r for r in rows if r["requested_method"] == m and
                                       r["case"].startswith(prefixes)]) for m in methods}
            for segment, prefixes in (("malaysia_positive", ("zh_my", "zh_en_my")),
                                      ("china_negative", ("zh_cn",)))
        } if args.suite == "extension" else {},
        "runs": rows,
    }
    with args.output.open("x", encoding="utf-8") as fp:
        json.dump(report, fp, indent=2, ensure_ascii=True, allow_nan=False)
        fp.write("\n")


if __name__ == "__main__":
    main()

\n