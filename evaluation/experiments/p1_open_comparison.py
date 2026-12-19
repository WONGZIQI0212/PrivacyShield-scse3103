"""Summarize only disclosed OPEN sets. No sealed data or OCR content."""
import json
from pathlib import Path
from evaluation.experiments.metrics import aggregate

PRIVATE = Path(__file__).resolve().parents[1] / "private"
PHONE = PRIVATE / "p1-phone-authority-dev"
ADDRESS = PRIVATE / "p1-direct-address-20261216"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def score(rows, key):
    result = aggregate([r[key] for r in rows])
    rates = [f"{100 * result[k]:.1f}%" if result[k] is not None else "N/A"
             for k in ("precision", "recall")]
    return f"{result['tp']}/{result['fp']}/{result['fn']} ({', '.join(rates)})"


def reason(row):
    if "stage" in row:
        d = row["stage"]
        if not d.get("authority_dual_exact_numbers"):
            return "no dual full number"
        if not (d.get("authority_explicit_dual_captions") or d.get("authority_generic_dual_captions")):
            return "no dual caption"
        if not d.get("authority_unique_exact_field_pairs"):
            return "pair unresolved"
        return "owner or geometry unresolved"
    d = row["candidate_stages"]
    if not d.get("address_private_caption_seen"):
        return "no recognized private caption"
    if not d.get("address_private_dual_caption"):
        return "caption or pane unresolved"
    if not d.get("address_private_dual_civic"):
        return "civic line unresolved"
    return "whole block unresolved"


def main():
    phone = read(PHONE / "authority-r1-independent.json")["rows"]
    mixed = read(PHONE / "authority-r2-mixed-independent.json")["rows"]
    address = read(ADDRESS / "open36-r18.json")["cases"]
    focus = read(ADDRESS / "open36-r19-focus.json")["cases"]
    omission = read(ADDRESS / "open-postcode-omission-address-r18-guarded-full.json")["cases"]
    prior = {r["key"]: r for r in address}
    assert len(focus) == 18 and len(omission) == 20
    for row in focus:
        assert row["baseline"] == prior[row["key"]]["baseline"]
    assert (len(phone), len(mixed), len(address)) == (28, 7, 36)
    assert [(r["key"], r["v10"]) for r in mixed] == [
        (r["key"], r["v10"]) for r in phone if r["lang"] == "MIXED"]
    print("# P1 open development comparison\n")
    print("Each cell gives TP/FP/FN (precision, recall). Automatic same-class one-to-one "
          "IoU >= 0.50. Review proposals receive no credit. No held-out claims.\n")
    print("| Field | Language | Scenes | Truth | v10 | Candidate |")
    print("|---|---|---:|---:|---|---|")
    misses = []
    for label, rows, lang, base, candidate in [
        ("PHONE R1", phone, "lang", "v10", "r1"),
        ("ADDRESS R18", address, "language", "baseline", "candidate"),
        ("PHONE R2 focus", mixed, "lang", "v10", "r2"),
        ("ADDRESS R19 focus", focus, "language", "baseline", "candidate"),
        ("ADDRESS R18 no postcode", omission, "language", "baseline", "candidate"),
    ]:
        for language in dict.fromkeys(r[lang] for r in rows):
            group = [r for r in rows if r[lang] == language]
            n = sum(r[base]["tp"] + r[base]["fn"] for r in group)
            print(f"| {label} | {language} | {len(group)} | {n} | {score(group, base)} | {score(group, candidate)} |")
        for i, row in enumerate(rows, 1):
            if row[candidate]["fn"]:
                misses.append(f'| {label} | {i} | {row[lang]} | {row[candidate]["fn"]} | {reason(row)} |')
    print("\nThe focus rows reuse scenes above. The no-postcode pack is separate.")
    print("R16 vs R18 on the same 20 no-postcode scenes:", score(omission, "previous"),
          "vs", score(omission, "candidate"))
    print("\n## Miss triage\n")
    print("One-based receipt order. All stills sampled. These are scene-level diagnostic "
          "signals. A nearby field can supply a dual read. They cannot prove whether the "
          "target itself was unread, misassociated or localized incorrectly.\n")
    print("| Run | Row | Language | FN | Evidence gap |\n|---|---:|---|---:|---|")
    print(*misses, sep="\n")


if __name__ == "__main__":
    main()


\n