"""Private H.264 rendering, decoded-pixel checks and independent OCR verification."""
from bisect import bisect_left, bisect_right
from datetime import datetime, timezone
from fractions import Fraction
import hashlib

import av
import cv2
import numpy as np

from ..ai import scan_frame
from ..ai.types import FrameMeta
from ..api.models import Box, Issue, Verification, Report
from .sampling import new_detail, thumbnail
from .ingest import inspect_video, open_video, oriented, decoded


def now():
    return datetime.now(timezone.utc)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def box_at(mask, t):
    if not mask.start_ms <= t < mask.end_ms:
        return None
    keys = mask.keyframes
    i = bisect_right(keys, t, key=lambda k: k.time_ms)
    if i == 0 or i == len(keys):
        return keys[max(0, i-1)].box
    a, b = keys[i-1:i+1]
    ratio = (t-a.time_ms)/(b.time_ms-a.time_ms)
    def edge(k, attr, size=None):
        return getattr(k.box, attr) + (getattr(k.box, size) if size else 0)
    def interp(*args):
        return round((1-ratio)*edge(a, *args)+ratio*edge(b, *args))
    x, y = interp("x"), interp("y")
    return Box(x=x, y=y, width=max(1, interp("x", "width")-x),
               height=max(1, interp("y", "height")-y))


def region(frame, b):
    return frame[b.y:b.y+b.height, b.x:b.x+b.width]


def _feather_alpha(w: int, h: int, margin: int) -> np.ndarray | None:
    """Build a soft border alpha mask (1.0 inside the core, tapering at outer edges)."""
    if margin <= 0 or w < margin * 2 + 2 or h < margin * 2 + 2:
        return None
    ax = np.ones(w, dtype=np.float32)
    ay = np.ones(h, dtype=np.float32)
    ramp = np.linspace(0.15, 1.0, margin, dtype=np.float32)
    ax[:margin], ax[-margin:] = ramp, ramp[::-1]
    ay[:margin], ay[-margin:] = ramp, ramp[::-1]
    return np.outer(ay, ax)[:, :, None]


def protect(image, masks, t):
    # Apply opaque masks last so overlapping effects cannot undo them.
    for m in sorted(masks, key=lambda m: m.style == "solid"):
        b = box_at(m, t)
        if b is None:
            continue
        roi = region(image, b)
        if m.style == "solid":
            roi[:] = 0
            continue
        if m.style == "blur":
            sigma = min(48.0, max(m.strength * 2.5, b.height * (0.22 + 0.08 * m.strength)))
            effect = cv2.GaussianBlur(roi, (0, 0), sigma, borderType=cv2.BORDER_REPLICATE)
            margin = min(10, max(2, round(min(b.width, b.height) * 0.14)))
        else:
            block = max(4 * m.strength, round(b.height * (0.16 + 0.06 * m.strength)))
            blocks = cv2.resize(roi, (max(2, b.width // block), max(2, b.height // block)),
                                interpolation=cv2.INTER_AREA)
            effect = cv2.resize(blocks, (b.width, b.height), interpolation=cv2.INTER_NEAREST)
            margin = min(6, max(1, round(min(b.width, b.height) * 0.08)))
        alpha = _feather_alpha(b.width, b.height, margin)
        if alpha is None:
            roi[:] = effect
        else:
            roi[:] = np.clip(effect.astype(np.float32) * alpha + roi.astype(np.float32) * (1.0 - alpha),
                             0, 255).astype(np.uint8)


def encode(job, source, temp, probe, save, stop):
    video = job.video
    with open_video(source) as src, av.open(str(temp), "w", format="mp4") as out:
        v = out.add_stream("libx264", rate=Fraction(video.fps_nominal).limit_denominator(10000))
        v.width, v.height = video.width, video.height
        v.pix_fmt = "yuv420p" if not (v.width%2 or v.height%2) else "yuv444p"
        v.codec_context.time_base = Fraction(1, 1000)
        v.codec_context.thread_count = 2
        v.options = {"preset": "veryfast", "crf": "16", "bf": "0"}
        streams = [src.streams.video[0]]
        streams[0].thread_count = 1
        audio = None
        if video.has_audio:
            a = src.streams.audio[0]
            if a.codec_context.name in {"aac", "mp3", "opus", "vorbis"} and a.channels in (1, 2):
                audio = out.add_stream("aac", rate=48000)
                audio.layout = "mono" if a.channels == 1 else "stereo"
                streams.append(a)
            video.audio_preservation = "preserved" if audio else "unsupported"
        count = samples = 0
        origin = (streams[0].start_time or 0)*streams[0].time_base
        for packet in src.demux(*streams):
            if stop():
                return
            for frame in packet.decode():
                if stop():
                    return
                if isinstance(frame, av.AudioFrame):
                    samples += frame.samples
                    if samples > 61*frame.sample_rate or frame.pts is None:
                        raise ValueError("Invalid audio")
                    frame.pts -= round(origin/frame.time_base)
                    out.mux(audio.encode(frame))
                    continue
                t = probe.times[count]
                image = oriented(frame, probe.angle)
                protect(image, job.masks, t)
                target = av.VideoFrame.from_ndarray(image, format="bgr24")
                target.pts, target.time_base = t, Fraction(1, 1000)
                out.mux(v.encode(target))
                count += 1
                if count % 15 == 0:
                    job.progress = count/len(probe.times)
                    if not save(job):
                        return
        if count != len(probe.times) or (audio and not samples):
            raise ValueError("Incomplete render")
        out.mux(v.encode())
        if audio:
            out.mux(audio.encode())


def same_candidate(a, b):
    return (a.reason == b.reason == "residual_ocr" and a.start_ms == b.start_ms
            and a.category == b.category and a.proposed_category == b.proposed_category
            and a.box == b.box and a.confidence == b.confidence)


def verify(job, path, probe, engine, save, stop):
    check = job.verification
    times = probe.times
    active = {d.detection_id for d in job.detections if d.review_status != "dismissed"}
    expected = [m for m in job.baseline if m.source_detection_id in active]
    targets = set(range(0, job.video.duration_ms, 1000)) | set(job.scans) | set(job.cuts)
    for event in job.capture_events:
        targets.update(event.recording_time_ms + offset for offset in (-250, 0, 250))
    for item in [*job.baseline, *job.masks, *job.review_intervals]:
        targets.update([item.start_ms, item.end_ms-1, item.end_ms])
    indices = {min(len(times)-1, bisect_left(times, t)) for t in targets}
    indices.update(max(0, bisect_left(times, m.end_ms)-1) for m in job.masks)
    # Stagger checks between analysis samples and inspect the last visible frame.
    indices.add(len(times)-1)
    for left, right in zip(sorted(indices), sorted(indices)[1:]):
        if times[right]-times[left] >= 600:
            indices.add(bisect_left(times, (times[left]+times[right])//2))
    for interval in job.review_intervals:
        indices.add(min(len(times)-1, bisect_left(times, (interval.start_ms+interval.end_ms)//2)))
    previous_small = None
    last_extra = -250
    pending_change = False
    issues = {}
    remaining = list(job.dispositions)
    for i, frame in decoded(path, probe, stop):
        t = times[i]
        end = times[i+1] if i+1 < len(times) else job.video.duration_ms
        image = oriented(frame, probe.angle)
        # Inspect changes on the decoded output independently of source scan choices.
        small = thumbnail(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
        pending_change |= new_detail(previous_small, small)
        previous_small = small
        if pending_change and t-last_extra >= 250:
            indices.add(i)
            last_extra = t
        if i in indices:
            pending_change = False
        covered = np.zeros(image.shape[:2], np.uint8)
        for m in job.masks:
            b = box_at(m, t)
            if not b:
                continue
            region(covered, b)[:] = 1
            if m.style == "solid" and region(image, b).mean() > 25:
                check.issues.append(Issue(start_ms=t, end_ms=end, category=m.category or "UNCERTAIN",
                                          proposed_category=m.proposed_category, box=b,
                                          reason="render_mismatch", confidence=1))
                raise ValueError("Solid fill missing")
        for m in expected:
            b = box_at(m, t)
            if not b or region(covered, b).all():
                continue
            previous = issues.get(m.mask_id)
            if previous and previous.end_ms == t:
                previous.end_ms = end
            else:
                gap = Issue(start_ms=t, end_ms=end, category=m.category or "UNCERTAIN",
                            proposed_category=m.proposed_category, box=b, reason="mask_gap", confidence=1)
                issues[m.mask_id] = gap
                check.issues.append(gap)
        if i in indices:
            meta = FrameMeta(t, job.video.width, job.video.height, i, True, t)
            result = scan_frame(image, meta, engine, "hybrid")
            info = result.metadata
            check.checked_frame_count += 1
            check.method_versions.update(ocr=info.ocr_engine or "unavailable",
                                         model=info.model_version or "unavailable",
                                         rules=info.rules_version or "unavailable")
            if info.fallback_used and "Rules fallback used." not in check.limitations:
                check.limitations.append("Rules fallback used.")
            candidates = [d for d in result.detections if d.category != "NON_SENSITIVE"]
            if (info.status in ("failed", "skipped") or info.coverage != "full_frame"
                    or (info.status == "low_quality" and not candidates)):
                check.issues.append(Issue(start_ms=t, end_ms=end, category="UNCERTAIN",
                                          proposed_category=None, reason="scan_failure", confidence=0,
                                          box=Box(x=0, y=0, width=meta.width, height=meta.height)))
                raise ValueError("Verification unavailable")
            for d in candidates:
                issue = Issue(start_ms=t, end_ms=end, category=d.category, proposed_category=d.proposed_category,
                              box=Box(**vars(d.box)), reason="residual_ocr", confidence=d.confidence)
                issue.box.check(job.video)
                for old in remaining:
                    if same_candidate(old, issue):
                        issue.resolved = True
                        remaining.remove(old)
                        break
                check.issues.append(issue)
            del result
        if i in indices or i % 30 == 0:
            job.progress = (i+1)/len(times)
            if not save(job):
                return
    if stop():
        return
    check.checked_interval_count = len(expected) + len(job.review_intervals)
    check.finished_at = now()
    for decision in job.dispositions:
        check.limitations.append(f"Reviewed false positive at {decision.start_ms} ms ({decision.category}).")
    unresolved = any(not x.resolved for x in check.issues)
    check.status = "needs_review" if unresolved else "passed"
    job.status = "verification_review" if unresolved else "ready_for_confirmation"
    job.progress = 1
    save(job)


def produce(job, store, engine, stop):
    source = store.media(job.job_id)
    temp = store.media(job.job_id, ".part")
    output = store.media(job.job_id, ".mp4")
    job.timings["render_started_at"] = now()
    probe = inspect_video(source, job.video.container, stop)
    encode(job, source, temp, probe, store.save, stop)
    if stop():
        return
    actual = inspect_video(temp, "mp4", stop)
    a, v = actual.video, job.video
    if ((a.width, a.height) != (v.width, v.height) or actual.angle or actual.times != probe.times
            or abs(a.duration_ms-v.duration_ms) > 1000/v.fps_nominal+25
            or a.has_audio != (v.audio_preservation == "preserved")):
        raise ValueError("Output mismatch")
    fingerprint = digest(temp)
    if job.output_hash != fingerprint:
        job.dispositions.clear()
    job.output_hash = fingerprint
    temp.replace(output)
    job.timings["render_finished_at"] = now()
    job.status, job.progress = "verifying", 0
    job.verification = Verification(status="running", started_at=now(), method_versions=job.versions.copy())
    if v.audio_preservation == "unsupported":
        job.verification.limitations.append("Audio could not be preserved. Confirm only if you accept silent output.")
    if any(m.style != "solid" for m in job.masks):
        job.verification.limitations.append("Blur and pixelation may remain readable.")
    if store.save(job) and not stop():
        verify(job, output, actual, engine, store.save, stop)


def report(job):
    check = job.verification
    dates = dict(job.timings, verification_started_at=check.started_at, verification_finished_at=check.finished_at)
    def elapsed(phase):
        start, end = dates.get(phase+"_started_at"), dates.get(phase+"_finished_at")
        return round((end-start).total_seconds()*1000) if start and end else 0
    def count(category):
        return sum(d.category == category for d in job.detections)
    return Report(job_id=job.job_id, generated_at=now(),
                  input_video=job.video.model_dump(include={"width", "height", "duration_ms"}),
                  audio_preservation=job.video.audio_preservation,
                  counts=dict(phone_detections=count("PHONE"), address_detections=count("ADDRESS"),
                              uncertain_candidates=count("UNCERTAIN"), applied_masks=len(job.masks),
                              reviewed_regions=sum(not d.needs_review for d in job.detections),
                              unresolved_risks=sum(not issue.resolved for issue in check.issues),
                              reviewed_false_positives=len(job.dispositions)),
                  method_versions=job.versions, verification=check, user_review_complete=job.review_complete,
                  user_confirmed=job.user_confirmed, timeline=dates,
                  processing_ms={p: elapsed(p) for p in ("analysis", "render", "verification")},
                  limitations=check.limitations)
