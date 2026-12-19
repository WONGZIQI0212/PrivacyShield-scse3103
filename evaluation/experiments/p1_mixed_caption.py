"""OPEN experiment only. Whole bilingual courier field grammar for the R1 adapter."""
import re


def mixed_caption(text, phones, personal, residents, roles):
    """Accept only complete role/qualifier and phone terms from different languages."""
    matches = set()
    for i, phone in enumerate(phones):
        for j, (private, home) in enumerate(zip(personal, residents)):
            if i == j:
                continue
            for kind, party, qualifier in (
                ("individual", "", private),
                ("residential", "recipient", home),
                *(("role_only", side, roots[j]) for side, roots in roles.items()),
            ):
                if re.fullmatch(qualifier + "的?" + phone + "|" + phone + qualifier, text):
                    matches.add((kind, party))
    return next(iter(matches)) if len(matches) == 1 else None


def qualified_phone(parts, phones, personal, residents, roles):
    """Require one complete private phone plus a consistent translated owner."""
    owners, fields = {}, {}
    for i, part in enumerate(parts):
        for lang, phone in enumerate(phones):
            private = personal[lang]
            for side, roots in roles.items():
                role = roots[lang]
                pair = f"(?:{private}{role}|{role}{private})"
                if re.fullmatch(pair, part):
                    owners[i] = side
                if re.fullmatch(pair + "的?" + phone + "|" + phone + pair, part):
                    fields[i] = side
            home = residents[lang]
            if re.fullmatch(home, part):
                owners[i] = "recipient"
            if re.fullmatch(home + private + phone, part):
                fields[i] = "recipient"
    if len(parts) == 1 and fields:
        return "individual", fields[0]
    if len(fields) == len(owners) == 1 and fields.keys().isdisjoint(owners):
        side = next(iter(fields.values()))
        if side == next(iter(owners.values())):
            return "individual", side
    return None
