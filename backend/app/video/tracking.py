"""Only the in-memory Tracker sees P1 association hints."""
from collections import deque
from difflib import SequenceMatcher
from math import hypot

import cv2
import numpy as np

from ..api.models import Box, Track, Keyframe, Interval


def padded(b, video, confidence=1.0, uncertain=False, drift=0):
    # High-confidence OCR already localizes the value. Keep its guard band tight
    # so tracking does not mask the neighboring field label. Uncertainty and
    # measured drift add a larger conservative margin.
    risk = max(1-confidence, .5 if uncertain else 0)
    extra = min(.25*b.height, drift*.20)
    if uncertain:
        mx = max(5, round(min(.05*b.width, .30*b.height)+risk*.25*b.height+extra))
        my = max(5, round(b.height*(.12+.25*risk)+extra))
    else:
        risk = min(risk, .15)
        mx = max(2 if confidence < .5 else 1,
                 round(min(.002*b.width, .03*b.height)+risk*.10*b.height+extra))
        my = max(3 if confidence < .5 else 1,
                 round(b.height*(.02+.15*risk)+extra))
    x, y = max(0, b.x-mx), max(0, b.y-my)
    return Box(x=x, y=y, width=min(video.width, b.x+b.width+mx)-x,
               height=min(video.height, b.y+b.height+my)-y)


def similarity(first, last, a, b):
    """Compare the same tracked patch after compensating for translation."""
    src = first[a.y:a.y+a.height, a.x:a.x+a.width]
    dst = last[b.y:b.y+b.height, b.x:b.x+b.width]
    if min(src.std(), dst.std()) < 5:
        return None
    return float(cv2.matchTemplate(src, dst, cv2.TM_CCOEFF_NORMED)[0, 0])


def aggregate(scores):
    # Recency-weighted mean of original P1 readings. Never changes a category.
    weights = range(1, len(scores)+1)
    return sum(s*w for s, w in zip(scores, weights))/sum(weights)


def movement(prev, gray, b):
    x, y, w, h = b.x, b.y, b.width, b.height
    area = np.s_[y:y+h, x:x+w]
    if np.array_equal(prev[area], gray[area]):
        return b
    points = cv2.goodFeaturesToTrack(prev[area], 60, .01, 3)
    if points is None or len(points) < 6:
        return None
    points += np.float32([x, y])
    to, ok, _ = cv2.calcOpticalFlowPyrLK(prev, gray, points, None)
    back, good, _ = cv2.calcOpticalFlowPyrLK(gray, prev, to, None)
    keep = (ok & good).ravel().astype(bool) & (np.linalg.norm(points-back, axis=2).ravel() <= 2)
    if keep.sum() < 6:
        return None
    dx, dy = np.median((to-points)[keep, 0], axis=0)
    if hypot(dx, dy) > .2*hypot(*gray.shape):
        return None
    return Box(x=max(0, min(gray.shape[1]-w, x+round(float(dx)))),
               y=max(0, min(gray.shape[0]-h, y+round(float(dy)))), width=w, height=h)


def cost(a, b, old, new, recovering):
    distance = hypot(a.x-b.x+(a.width-b.width)/2, a.y-b.y+(a.height-b.height)/2)
    distance /= max(hypot(a.width, a.height), hypot(b.width, b.height))
    overlap = max(0, min(a.x+a.width, b.x+b.width)-max(a.x, b.x)) * \
              max(0, min(a.y+a.height, b.y+b.height)-max(a.y, b.y))
    iou = overlap/(a.width*a.height+b.width*b.height-overlap)
    if iou < .2 and distance > 1.5:
        return None
    reliable = old and new and min(old.quality, new.quality) >= .6
    if recovering and not reliable:
        return None
    sim = SequenceMatcher(None, old.normalized_text, new.normalized_text).ratio() if reliable else .5
    if reliable and sim < .7:
        return None
    return .5*(1-iou)+.3*distance+.2*(1-sim)


def _compatible(tr, m):
    if tr.category == m.category and tr.proposed_category == m.proposed_category:
        return True
    if tr.category is None and m.category is not None:
        return tr.proposed_category is None or tr.proposed_category == m.category
    if tr.category is not None and m.category is None:
        return m.proposed_category is None or m.proposed_category == tr.category
    return False


class Tracker:
    def __init__(self, job):
        self.job = job
        self.active = {}
        self.prev = None
        self.gaps = {}
        self.scores = {}
        # Bound retained grayscale frames by time and memory, even for 1080p inputs.
        size = job.video.width*job.video.height
        self.history = deque(maxlen=min(61, max(2, (32*1024*1024)//size)))

    def backfill(self, mask, tr):
        if len(self.history) < 2:
            return
        box = mask.keyframes[0].box
        source = self.prev
        earlier = []
        for when, gray in list(self.history)[:-1][::-1]:
            if mask.start_ms-when > 1000:
                break
            prior = movement(source, gray, box)
            if prior is None:
                break
            score = similarity(source, gray, box, prior)
            if score is None or score < .70:
                break
            earlier.append(Keyframe(time_ms=when, box=prior, source="tracked"))
            source, box = gray, prior
        if earlier:
            mask.keyframes[:0] = reversed(earlier)
            mask.start_ms = tr.start_ms = earlier[-1].time_ms

    def gap(self, tr, t, end):
        if tr.track_id not in self.gaps:
            interval = Interval(start_ms=t, end_ms=end, reason="tracking_gap",
                                related_detection_id=tr.detection_ids[-1])
            self.gaps[tr.track_id] = interval
            tr.gap_interval_ids.append(interval.interval_id)
            self.job.review_intervals.append(interval)
        g = self.gaps[tr.track_id]
        g.end_ms = end
        tr.state = "lost" if t-g.start_ms >= 500 else "occluded"
        tr.confidence = 0

    def advance(self, gray, t, end, cut):
        if cut:
            self.history.clear()
        self.history.append((t, gray))
        for key, (tr, mask, hint) in list(self.active.items()):
            if cut or (key in self.gaps and t-self.gaps[key].start_ms >= 1500):
                if cut:
                    self.gap(tr, t, end)
                tr.state = "expired"
                self.scores.pop(key, None)
                del self.active[key]
                continue
            b = mask.keyframes[-1].box
            moved = None if key in self.gaps else movement(self.prev, gray, b)
            # A clearly replaced or erased label ends propagation. Preserve the
            # gap for review instead of masking a new card with the previous box.
            if key not in self.gaps:
                probe = moved or b
                score = similarity(self.prev, gray, b, probe)
                erased = (self.prev[b.y:b.y+b.height, b.x:b.x+b.width].std() >= 10 and
                          gray[b.y:b.y+b.height, b.x:b.x+b.width].std() < 4)
                if erased or (score is not None and score < .23):
                    self.gap(tr, t, end)
                    tr.state = "expired"
                    self.scores.pop(key, None)
                    del self.active[key]
                    continue
            if moved is None:
                self.gap(tr, t, end)
                if tr.state == "lost":
                    continue
                moved = b
            else:
                tr.confidence *= .995
            mask.keyframes.append(Keyframe(time_ms=t, box=moved, source="tracked"))
            mask.end_ms = tr.end_ms = end
        self.prev = gray

    def associate(self, pairs, result, t, end, target=None):
        hints = {h.detection_id: h for h in result.private_association_hints}
        edges = []
        for i, (d, m) in enumerate(pairs):
            box = padded(d.box, self.job.video, d.confidence, m.category is None)
            m.keyframes[0].box = box
            for order, (key, (tr, prior, old)) in enumerate(self.active.items()):
                if target and key != target:
                    continue
                if not _compatible(tr, m):
                    continue
                score = cost(prior.keyframes[-1].box, box, old, hints.get(str(d.detection_id)),
                             key in self.gaps)
                if score is not None:
                    edges.append((score, order, i, key))
        used, matched = set(), {}
        for _, _, i, key in sorted(edges):
            if key not in used and i not in matched:
                matched[i] = self.active[key][0]
                used.add(key)
        for key, (tr, prior, _) in self.active.items():
            if key not in used and (not target or target == key):
                self.gap(tr, t, end)
        for i, (d, m) in enumerate(pairs):
            tr = matched.get(i)
            if tr is None:
                tr = Track(category=m.category, proposed_category=m.proposed_category,
                           start_ms=t, last_seen_ms=t, end_ms=end, confidence=d.confidence)
                self.job.tracks.append(tr)
                self.scores[tr.track_id] = deque(maxlen=4)
                self.backfill(m, tr)
            else:
                prior = self.active[tr.track_id][1]
                latest = prior.keyframes[-1].box
                first = prior.keyframes[0].box
                drift = hypot(latest.x-first.x, latest.y-first.y)
                m.keyframes[0].box = padded(d.box, self.job.video, d.confidence, m.category is None, drift)
                if prior.keyframes[-1].time_ms == t:
                    prior.keyframes.pop()
                    prior.end_ms = t
                if tr.category is None and m.category is not None:
                    tr.category, tr.proposed_category = m.category, m.proposed_category
                self.gaps.pop(tr.track_id, None)
            d.track_id = m.track_id = tr.track_id
            self.scores[tr.track_id].append(d.confidence)
            tr.state, tr.last_seen_ms, tr.end_ms = "active", t, end
            tr.confidence = aggregate(self.scores[tr.track_id])
            tr.detection_ids.append(d.detection_id)
            self.active[tr.track_id] = tr, m, hints.get(str(d.detection_id))
