"""Experimental reading order for courier forms, isolated from the runtime."""
import re
import unicodedata

import numpy as np

from backend.app.ai.types import BoundingBox

PERSON = re.compile(r"recipient|receiver|consignee|sender|shipper|addressee|penerima|pengirim|收件|寄件|收货|签收|person receiving")
PRIVATE = re.compile(r"private|individual|personal|residen|household|home\b|tenant|peribadi|persendirian|individu|penghuni|kediaman|rumah|个人|私人|自用|住宅|住户|住家|家庭")
CONTACT = re.compile(r"phone|mobile|contact|handset|talian|telefon|hubungan|联络|联系|电话|手机|電話|手機")
EXCLUDE = re.compile(r"public|service|help|office|depot|warehouse|work|company|firm|corp|business|routing|track|invoice|parcel id|export|foreign|vendor|reference|post\s*code|unverified|unassigned|unknown|unconfirmed|cancel|gudang|syarikat|pejabat|rujukan|awam|bantuan|belum|tidak|仓库|仓站|公司|公众|公共|热线|商家|出口|办公室|未核实|不明|运单|客服|编号|邮编")
ADDRESS = re.compile(r"address|residence|alamat|地址|住址")
SENDER = re.compile(r"sender|shipper|pengirim|寄件")
RECEIVER = re.compile(r"recipient|receiver|consignee|penerima|收件|签收|收货")


def clean(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def scope(text):
    s = clean(text)
    if EXCLUDE.search(s) or (SENDER.search(s) and RECEIVER.search(s)):
        return "opposed"
    if CONTACT.search(s):
        if PRIVATE.search(s):
            return "personal"
        return "role" if PERSON.search(s) else "generic"
    if ADDRESS.search(s):
        return "residence" if PRIVATE.search(s) else "address"
    if PERSON.search(s):
        return "owner"
    return "other"


def envelope(rows):
    x = min(r.box.x for r in rows)
    y = min(r.box.y for r in rows)
    right = max(r.box.x + r.box.width for r in rows)
    bottom = max(r.box.y + r.box.height for r in rows)
    return BoundingBox(x, y, right-x, bottom-y)


def intersect(a, b):
    return max(0, min(a.x+a.width, b.x+b.width)-max(a.x, b.x)) * max(
        0, min(a.y+a.height, b.y+b.height)-max(a.y, b.y))


class Columns:
    """Find reciprocal consecutive rows along the measured text baseline."""
    def __init__(self, rows):
        edges = np.array([r.quad[1]-r.quad[0] for r in rows])
        angle = np.median(np.arctan2(edges[:, 1], edges[:, 0]))
        c, s = np.cos(angle), np.sin(angle)
        quads = np.array([r.quad for r in rows]) @ np.array([[c, -s], [s, c]])
        x = quads[:, :, 0].min(axis=1)
        y = quads[:, :, 1].mean(axis=1)
        h = np.ptp(quads[:, :, 1], axis=1)
        self.up, self.down = {}, {}
        for i in range(len(rows)):
            for sign, links in ((-1, self.up), (1, self.down)):
                dy = sign*(y-y[i])
                scale = np.maximum(h, h[i])
                valid = (dy > .55*scale) & (dy < 2.8*scale) & (np.abs(x-x[i]) < .95*scale)
                candidates = np.flatnonzero(valid)
                if len(candidates):
                    j = min(candidates, key=lambda k: dy[k])
                    if sum(abs(dy[k]-dy[j]) < .5*scale[j] for k in candidates) == 1:
                        links[i] = int(j)

    def chain(self, index, direction, count):
        forward, reverse = (self.up, self.down) if direction < 0 else (self.down, self.up)
        for _ in range(count):
            other = forward.get(index)
            if other is None or reverse.get(other) != index:
                break
            yield other
            index = other


def printed_home(text):
    """An owner chain may use a bare house number followed by a road and locality."""
    s = clean(text)
    if EXCLUDE.search(s):
        return False
    return bool(re.fullmatch(
        r"[0-9]{1,5}[a-z]?\s+(?:jalan|jln|lorong|lrg|lebuh|persiaran)\s+"
        r"[a-z][a-z0-9 .'/\-]{2,48},?\s+[0-9]{5}\s+[a-z][a-z .'-]{1,36}", s))


def printed_split(image, quad):
    """Rank actual inter-word whitespace in a perspective-corrected line."""
    import cv2
    width = int(np.linalg.norm(quad[1]-quad[0]))
    height = int(np.linalg.norm(quad[3]-quad[0]))
    if width < 4*height or height < 7:
        return []
    transform = cv2.getPerspectiveTransform(
        np.float32(quad), np.float32([[0, 0], [width, 0], [width, height], [0, height]]))
    patch = cv2.warpPerspective(image, transform, (width, height))
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
    _, dark = cv2.threshold(gray, 0, 255, cv2.THRESH_OTSU | cv2.THRESH_BINARY_INV)
    ink = np.any(dark > 0, axis=0)
    boundaries = np.flatnonzero(np.diff(np.r_[True, ink, True].astype(int)))
    spaces = [(end-start, (end+start)/(2*width)) for start, end in boundaries.reshape(-1, 2)
              if end-start >= .22*height and start >= height and width-end >= 2*height]
    return [center for _, center in sorted(spaces, reverse=True)[:5]]
