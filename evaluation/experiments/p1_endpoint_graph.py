"""P1 experiments: role-constrained delivery graph in the plane of printed text.

No source templates, annotation files, OCR models or video dependencies. A link
is a geometric hypothesis, not a license to promote a detection by itself.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np


_EN = r"(?:delivery|dispatch|courier|collection|pickup|shipping)(?:contact|phone|telephone|mobile|cell|tel)(?:number|no)?"
_MS = r"(?:nombor|no)?(?:telefon|talian|hubungan|hubungi|untukdihubungi|urusan)(?:bagi|untuk)?(?:penerima|serahan|penghantaran|kiriman)"
_HAN = r"(?:送货|送貨|配送|派送|投递|投遞|收件|收货|收貨|签收|簽收)(?:联系|聯繫|联络|聯絡)?(?:电话|電話|手机|手機|号码|號碼)(?:号码|號碼)?"
_DIAL = re.compile(rf"(?:{_EN}|{_MS}|{_HAN})")
_CONFLICT = re.compile(r"order|tracking|reference|shipmentid|route|invoice|bank|account|student|desk|counter|hotline|warehouse|seller|return|sender|"
                       r"rujukan|akaun|invois|pesanan|pejabat|pengirim|pelajar|kaunter|"
                       r"查询|查詢|跟踪|追踪|运单|運單|单号|單號|订单|訂單|客服|商家|寄件|退件|账号|帳號|发票|發票")


def delivery_contact(text: str) -> bool:
    """Classify a whole cue; require both languages if a second one is printed.

    An affirmative result still requires a verified recipient, address, valid
    domestic number and two literal reads. Never match a substring of an ID.
    """
    s = unicodedata.normalize("NFKC", text).casefold().strip()
    if _CONFLICT.search(s) or not re.fullmatch(r"[a-z一-龥|/ .:：\t]{2,88}", s):
        return False
    parts = [re.sub(r"[\s.:：]", "", p) for p in re.split(r"[/|]", s)]
    if len(parts) == 1:
        parts = re.split(r"(?<=[a-z])(?=[一-龥])|(?<=[一-龥])(?=[a-z])", parts[0])
    if len(parts) == 1:
        return bool(_DIAL.fullmatch(parts[0]))
    if len(parts) != 2:
        return False
    latin, han = sorted(parts, key=lambda p: not p.isascii())
    if not latin.isascii() or not re.fullmatch(_HAN, han):
        return False
    return bool(_DIAL.fullmatch(latin) or re.fullmatch(
        r"(?:no|nombor)(?:serahan|penghantaran|kiriman)|(?:delivery|dispatch)(?:number|no)", latin))


def linked_form(heading, address, street, locality, contact, number) -> str | None:
    """Bind two unique caption/value pairs, in either order, to one owner.

    Require a common reading direction and a single coherent gutter or stacked
    rhythm. Coordinates are in the native text basis, not image x/y; an
    unrelated row in a nearby column cannot satisfy this spatial test alone.
    """
    q = np.asarray([heading, address, street, locality, contact, number], dtype=np.float64)
    if q.shape != (6, 4, 2) or not np.isfinite(q).all():
        return None
    edge = (q[:, 1]-q[:, 0]) + (q[:, 2]-q[:, 3])
    length = np.linalg.norm(edge, axis=1)
    if np.any(length <= 1):
        return None
    vectors = edge / length[:, None]
    direction = np.median(vectors, axis=0)
    if np.linalg.norm(direction) < .8:
        return None
    direction /= np.linalg.norm(direction)
    if np.min(vectors @ direction) < .985:
        return None
    x, y = q @ direction, q @ np.array([-direction[1], direction[0]])
    heights = np.ptp(y, axis=1)
    scale = np.median(heights)
    if (scale < 6 or min(heights) < .42*scale or max(heights) > 2.0*scale
            or np.any(y[:, 2:].mean(axis=1) <= y[:, :2].mean(axis=1))):
        return None
    left = x.min(axis=1) / scale
    right = x.max(axis=1) / scale
    mid = y.mean(axis=1) / scale
    if min(mid[1:]) - mid[0] < .45 or np.ptp(left[[0,1,4]]) > 1.2:
        return None
    if not .5 <= mid[3]-mid[2] <= 2.15 or abs(left[3]-left[2]) > 1.3:
        return None
    if min(abs(mid[5]-mid[2]),abs(mid[5]-mid[3])) < .45:
        return None
    if not (max(mid[1:4]) + .35 <= min(mid[4:]) or max(mid[4:]) + .35 <= min(mid[1:4])):
        return None
    gaps = left[[2,5]] - right[[1,4]]
    rises = mid[[2,5]] - mid[[1,4]]
    if (np.max(abs(rises)) <= .46 and min(gaps) >= -.15 and max(gaps) < 12
            and abs(left[2]-left[5]) <= 1.25):
        return "side_by_side"
    if (min(rises) >= .48 and max(rises) <= 2.2
            and np.max(abs(left[[2,5]]-left[[1,4]])) < 1.25):
        return "stacked"
    return None