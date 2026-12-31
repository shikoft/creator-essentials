"""Read-only ASS event timing audit; no typography/renderer assumptions."""
import heapq
import re
from collections import Counter

ASS_STAMP = re.compile(r"([0-9]{1,3}):([0-5][0-9]):([0-5][0-9])\.([0-9]{2})")
LAYER = re.compile(r"[+-]?[0-9]{1,10}")
REQUIRED = {"layer", "start", "end", "style", "text"}
MAX_DIALOGUES = 100_000


def ass_time(value):
    """Convert ASS centiseconds exactly to integer milliseconds."""
    m = ASS_STAMP.fullmatch(value.strip())
    if not m:
        return None
    h, minute, sec, cs = map(int, m.groups())
    return ((h * 60 + minute) * 60 + sec) * 1000 + cs * 10


def inspect_ass(text, gap_ms=3000):
    issues, rows = [], []
    cues = comments = ignored = 0
    partial = False
    in_events = saw_events = False
    fields = None
    prev_by_lane = {}

    def issue(level, code, cue, line, message, lane=None):
        item = dict(level=level, code=code, cue=cue, line=line, message=message)
        if lane is not None:
            item.update(layer=lane[0], style=lane[1])
        issues.append(item)

    for lineno, raw in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        line = raw.lstrip("\ufeff") if lineno == 1 else raw
        trimmed = line.strip()
        if not trimmed or trimmed.startswith(";"):
            continue
        if trimmed.startswith("[") and trimmed.endswith("]"):
            in_events = trimmed[1:-1].strip().casefold() == "events"
            saw_events |= in_events
            fields = None
            continue
        if not in_events:
            continue
        key, sep, value = line.partition(":")
        if not sep:
            # Only malformed supported record names are structural issues;
            # arbitrary extension records are not interpreted.
            if re.match(r"^\s*(?:Dialogue|Format)\b", line, re.I):
                issue("error", "record", 0, lineno, "Expected a colon after ASS record name.")
            else:
                ignored += 1
            continue
        kind = key.strip().casefold()
        if kind == "format":
            names = [part.strip().casefold() for part in value.split(",")]
            if (not REQUIRED.issubset(names) or len(names) != len(set(names))
                    or any(not name for name in names) or names[-1] != "text"
                    or "\x00" in value):
                fields = None
                issue("error", "format", 0, lineno,
                      "ASS Events Format needs distinct Layer, Start, End, Style and final Text fields; unsupported layout.")
            else:
                fields = names
            continue
        if kind == "comment":
            comments += 1
            continue
        if kind != "dialogue":
            ignored += 1
            continue
        if cues == MAX_DIALOGUES:
            partial = True
            issue("error", "limit", 0, lineno,
                  "Dialogue record limit (100000) exceeded; remaining input not audited.")
            break
        cues += 1
        if fields is None:
            issue("error", "missing-format", cues, lineno,
                  "Dialogue has no valid preceding Events Format.")
            continue
        # Split only the fixed number of header separators. Text, the final
        # field, may contain arbitrary commas (including override tags).
        values = value.split(",", len(fields) - 1)
        if len(values) != len(fields) or "\x00" in value:
            issue("error", "fields", cues, lineno, "Dialogue has invalid or missing fields.")
            continue
        data = dict(zip(fields, values))
        layer_text = data["layer"].strip()
        style = data["style"].strip()
        if (not LAYER.fullmatch(layer_text) or
                not -(2**31) <= int(layer_text) <= 2**31-1):
            issue("error", "layer", cues, lineno, "Layer must be a signed 32-bit integer.")
            continue
        if not style or any(ord(ch) < 32 for ch in style):
            issue("error", "style", cues, lineno, "Dialogue Style identifier is missing or invalid.")
            continue
        lane = (int(layer_text), style)
        a, b = ass_time(data["start"]), ass_time(data["end"])
        if a is None or b is None:
            issue("error", "timestamp", cues, lineno,
                  "Malformed ASS timestamp (H:MM:SS.cc; hours 0–999, centiseconds).", lane)
            continue
        if b <= a:
            issue("error", "duration", cues, lineno, "End must be after start.", lane)
            continue
        if not data["text"].strip():
            issue("warning", "empty-text", cues, lineno,
                  "Empty dialogue text may be intentional; review if unexpected.", lane)
        if lane in prev_by_lane and a < prev_by_lane[lane]:
            issue("warning", "order", cues, lineno,
                  "Dialogue starts before the previous valid event in this lane.", lane)
        prev_by_lane[lane] = a
        rows.append((a, b, cues, lineno, lane))

    if not saw_events:
        issue("error", "events", 0, 0, "No ASS [Events] section found.")
    if not cues:
        issue("error", "empty", 0, 0, "No ASS Dialogue records found.")

    # Half-open interval sweep. Counters distinguish concurrent events on the
    # exact (Layer, Style) lane, same Layer with another Style, other Layer.
    # Count the later-starting cue once per category, not all pairs.
    lane_stats = {}
    active = []
    active_lane, active_layer = Counter(), Counter()
    same_lane = same_layer = other_layer = 0
    max_end = None
    for a, b, n, lineno, lane in sorted(rows):
        stats = lane_stats.setdefault(lane, dict(
            layer=lane[0], style=lane[1], cues=0,
            same_lane_overlap_cues=0, same_layer_other_style_overlap_cues=0,
            other_layer_overlap_cues=0))
        stats["cues"] += 1
        while active and active[0][0] <= a:
            _, _, old_lane = heapq.heappop(active)
            active_lane[old_lane] -= 1
            active_layer[old_lane[0]] -= 1
            if not active_lane[old_lane]:
                del active_lane[old_lane]
            if not active_layer[old_lane[0]]:
                del active_layer[old_lane[0]]
        exact = active_lane[lane]
        layer_active = active_layer[lane[0]]
        if exact:
            same_lane += 1
            stats["same_lane_overlap_cues"] += 1
            issue("warning", "overlap-same-lane", n, lineno,
                  "Concurrent Dialogue in the same Layer and Style; may be intentional. Inspect rendered frames.", lane)
        if layer_active > exact:
            same_layer += 1
            stats["same_layer_other_style_overlap_cues"] += 1
        if len(active) > layer_active:
            other_layer += 1
            stats["other_layer_overlap_cues"] += 1
        if max_end is not None and a - max_end > gap_ms:
            issue("warning", "gap", n, lineno,
                  f"Global Dialogue-interval gap of {(a-max_end)/1000:.3f} seconds; may be intentional.", lane)
        max_end = b if max_end is None else max(b, max_end)
        heapq.heappush(active, (b, n, lane))
        active_lane[lane] += 1
        active_layer[lane[0]] += 1

    errors = sum(item["level"] == "error" for item in issues)
    return dict(
        format="ass", cues=cues, valid_dialogues=len(rows),
        comments_ignored=comments, other_event_records_ignored=ignored,
        partial=partial, errors=errors, warnings=len(issues)-errors,
        issues=issues, lanes=[lane_stats[k] for k in sorted(lane_stats)],
        overlap_summary=dict(
            same_lane_overlap_cues=same_lane,
            same_layer_other_style_overlap_cues=same_layer,
            other_layer_overlap_cues=other_layer,
        ),
        scope="Timing metadata only. Cross-lane concurrency is not a defect finding; actual visual overlap, wrapping, drawing, visibility and audio synchronization are unverified.",
    )
