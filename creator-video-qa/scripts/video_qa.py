#!/usr/bin/env python3
"""Creator Video QA — inspect one local video; never edit or upload the source."""
import argparse
from fractions import Fraction
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "1.0.3"
NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
BLOCKED_SUFFIXES = {".m3u", ".m3u8", ".ffconcat", ".sdp", ".mpd", ".pls"}
FFMPEG_HEAD = ["-nostdin", "-hide_banner", "-nostats", "-protocol_whitelist", "file,pipe"]
# Constrain input by detected demuxer, not just filename extension. Exclude
# playlist and reference formats even if disguised with another suffix.
MEDIA_FORMATS = "mov,matroska,avi,mpegts,mpeg,flv,asf,ogg"
MEDIA_HEAD = FFMPEG_HEAD + ["-format_whitelist", MEDIA_FORMATS]


def number(value):
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (ValueError, TypeError, OverflowError):
        return None


def positive(value):
    v = number(value)
    if v is None or v <= 0:
        raise argparse.ArgumentTypeError("must be a positive finite number")
    return v


def negative_db(value):
    v = number(value)
    if v is None or v < -100 or v >= 0:
        raise argparse.ArgumentTypeError("must be between -100 and 0 dB (exclusive of 0)")
    return v


def fps_value(value):
    try:
        n = float(Fraction(str(value)))
        return n if n > 0 and math.isfinite(n) else None
    except (ValueError, ZeroDivisionError, TypeError, OverflowError):
        return None


def expected_fps(value):
    parsed = fps_value(value)
    if parsed is None:
        raise argparse.ArgumentTypeError("use a positive FPS or fraction, e.g. 24 or 24000/1001")
    return parsed


def optional_int(value):
    try:
        n = int(value)
        return n if n >= 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def run(binary, args, timeout):
    """No shell expansion, machine-specific paths, or network protocols."""
    try:
        p = subprocess.run([binary, *args], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, check=False)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"Timed out after {timeout:g} seconds"
    except OSError as exc:
        # Keep diagnostics concise and avoid leaking workstation paths.
        return 126, "", f"Could not start tool: {exc.strerror or type(exc).__name__}"


def diagnostic(text, source, out):
    """Last useful diagnostic lines, with known input/output paths redacted."""
    cleaned = text
    for path, replacement in ((source, "[input]"), (out, "[output]")):
        if path is not None:
            for candidate in {str(path), str(path).replace("\\", "/")}:
                cleaned = cleaned.replace(candidate, replacement)
    return "\n".join(x.strip() for x in cleaned.replace("\r", "\n").splitlines()
                     if x.strip())[-2000:]


def choose(streams, kind):
    selected = [x for x in streams if x.get("codec_type") == kind
                and not x.get("disposition", {}).get("attached_pic", 0)]
    # Prefer default track if present; otherwise first in file order.
    chosen = next((x for x in selected if x.get("disposition", {}).get("default", 0)),
                  selected[0] if selected else None)
    return chosen, selected


def rotation(stream):
    for side in stream.get("side_data_list", []):
        value = number(side.get("rotation"))
        if value is not None:
            return value
    value = number(stream.get("tags", {}).get("rotate"))
    return value if value is not None else 0.0


def stream_summary(video, audios, chosen_audio):
    w = optional_int(video.get("width"))
    h = optional_int(video.get("height"))
    rot = rotation(video)
    # Common phone orientation metadata. Arbitrary-angle display transforms
    # cannot be represented reliably by a simple width/height swap.
    normalized = rot % 360
    quarter = min(abs(normalized - a) for a in (0, 90, 180, 270, 360)) <= 0.01
    portrait_swap = quarter and (abs(normalized - 90) <= 0.01 or abs(normalized - 270) <= 0.01)
    dw, dh = (h, w) if portrait_swap else (w, h)
    return {
        "video": {
            "index": video.get("index"), "codec": video.get("codec_name"),
            "pixel_format": video.get("pix_fmt"), "coded_width": w, "coded_height": h,
            "display_width": dw if quarter else None, "display_height": dh if quarter else None,
            "rotation_degrees": rot, "sample_aspect_ratio": video.get("sample_aspect_ratio"),
            "average_fps": fps_value(video.get("avg_frame_rate")),
            "average_fps_rational": video.get("avg_frame_rate"),
            "nominal_fps_rational": video.get("r_frame_rate"),
            "duration_seconds": number(video.get("duration")),
            "frame_count_metadata": optional_int(video.get("nb_frames")),
        },
        "audio": {
            "present": bool(audios), "stream_count": len(audios),
            "tracks": [{"index": a.get("index"), "codec": a.get("codec_name"),
                        "channels": optional_int(a.get("channels")),
                        "sample_rate_hz": optional_int(a.get("sample_rate")),
                        "duration_seconds": number(a.get("duration"))}
                       for a in audios],
            "silence_scan_track": chosen_audio.get("index") if chosen_audio else None,
        },
    }


def parse_segments(log, prefix, known_duration=None):
    """Extract starts/ends; mark an EOF-open segment, never fabricate an exact end."""
    events = re.finditer(r"(?<![\w.])(?:lavfi\.)?(?:freezedetect\.)?" +
                         re.escape(prefix) + r"_(start|end)\s*:\s*(" + NUMBER + ")", log)
    start = None
    segments = []
    for e in events:
        value = number(e.group(2))
        if value is None:
            continue
        if e.group(1) == "start":
            if start is not None:
                segments.append({"start_seconds": round(start, 6), "end_seconds": None,
                                 "duration_seconds": None, "end_basis": "missing_end"})
            start = value
        elif start is not None and value >= start:
            segments.append({"start_seconds": round(start, 6), "end_seconds": round(value, 6),
                             "duration_seconds": round(value - start, 6), "end_basis": "filter"})
            start = None
    if start is not None:
        # When the filter did not emit an end on a final hold, metadata can
        # approximate it. Do not use a shorter or invalid duration.
        end = known_duration if known_duration is not None and known_duration >= start else None
        segments.append({"start_seconds": round(start, 6),
                         "end_seconds": round(end, 6) if end is not None else None,
                         "duration_seconds": round(end - start, 6) if end is not None else None,
                         "end_basis": "stream_duration_estimate" if end is not None else "open_at_eof"})
    return segments


def save_json(out, report):
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False,
                                               allow_nan=False) + "\n", encoding="utf-8")


def render_text(report):
    lines = ["Creator Video QA " + VERSION, "=" * 34, "File: " + report["file"],
             "Status: " + report["status"].upper()]
    info = report.get("media")
    if info:
        v = info["video"]
        a = info["audio"]
        lines.extend([
            f"Format: {info['container']} | {info['size_bytes']} bytes",
            f"Display raster: {v['display_width']} × {v['display_height']} "
            f"(coded {v['coded_width']} × {v['coded_height']}, rotation {v['rotation_degrees']:g}°)",
            f"Average FPS: {v['average_fps']} ({v['average_fps_rational']}); "
            f"nominal rate: {v['nominal_fps_rational']}",
            f"Container duration: {info['duration_seconds']} s | video duration: {v['duration_seconds']} s",
            f"Video codec: {v['codec']} | frame count metadata: {v['frame_count_metadata']}",
            f"Audio: {'present' if a['present'] else 'absent'} ({a['stream_count']} stream(s))",
        ])
        for track in a["tracks"]:
            lines.append(f"  Track {track['index']}: {track['codec']}, {track['channels']} ch, "
                         f"{track['sample_rate_hz']} Hz")
    for item in report.get("requirements", []):
        lines.append(f"Requirement [{item['result'].upper()}] {item['name']}: "
                     f"expected {item['expected']}; measured {item['actual']}")
    checks = report.get("checks", {})
    if "decode" in checks:
        lines.append("Decode: " + checks["decode"]["status"])
        count = checks["decode"].get("video_frames_reported")
        if count is not None:
            lines.append(f"  FFmpeg reported output frames: {count}")
    for name, title in (("freezes", "Near-static intervals"), ("silence", "Quiet intervals")):
        if name not in checks:
            continue
        check = checks[name]
        lines.append(f"{title}: {check['status']} | {len(check.get('segments', []))} flagged")
        for x in check.get("segments", []):
            suffix = " (estimated EOF)" if x["end_basis"] == "stream_duration_estimate" else ""
            end = f"{x['end_seconds']:.3f}s" if x["end_seconds"] is not None else "unknown end"
            lines.append(f"  {x['start_seconds']:.3f}s → {end}{suffix}")
    if "samples" in checks:
        s = checks["samples"]
        lines.append(f"Samples: {s['status']} | {len(s.get('frames', []))} frame(s)")
        for frame in s.get("frames", []):
            lines.append(f"  {frame['file']} — requested seek {frame['requested_seek_seconds']:.3f}s")
        if s.get("contact_sheet"):
            lines.append("Contact sheet: " + s["contact_sheet"])
    if report.get("findings"):
        lines.append("\nReview notes:")
        lines.extend("- " + item for item in report["findings"])
    for name, check in checks.items():
        if check.get("error"):
            lines.extend([f"\n{name} diagnostic:", check["error"]])
    if report.get("probe_error"):
        lines.extend(["\nProbe diagnostic:", report["probe_error"]])
    lines.append("\nA decode pass is not proof of visual/narrative/audio quality. "
                 "Near-static and quiet intervals are review hints, not defects.")
    return "\n".join(lines) + "\n"


def finish(report, out, code):
    save_json(out, report)
    text = render_text(report)
    (out / "report.txt").write_text(text, encoding="utf-8")
    # Use encoding-safe stdout on terminals with a legacy code page,
    # including user-selected output paths.
    console_text = text + f"Report directory: {out}\n"
    encoding = sys.stdout.encoding or "ascii"
    print(console_text.encode(encoding, "backslashreplace").decode(encoding), end="")
    return code


def add_requirement(report, name, expected, actual, tolerance=0):
    if actual is None:
        result = "unknown"
    elif isinstance(expected, bool):
        result = "pass" if actual == expected else "fail"
    elif isinstance(expected, (float, int)) and isinstance(actual, (float, int)):
        result = "pass" if abs(actual - expected) <= tolerance else "fail"
    else:
        result = "pass" if actual == expected else "fail"
    entry = {"name": name, "expected": expected, "actual": actual, "result": result}
    if tolerance:
        entry["tolerance"] = tolerance
    report["requirements"].append(entry)


def extract_samples(ffmpeg, source, out, index, duration, count, display, timeout):
    if not count:
        return {"status": "skipped", "frames": [], "contact_sheet": None}
    directory = out / "samples"
    directory.mkdir()
    # Centers of equal segments avoid potentially blank first/last boundaries.
    # If duration is unknown, try a single frame near the start.
    times = [duration * (i + 0.5) / count for i in range(count)] if duration and duration > 0 else [0.0]
    frames, errors = [], []
    if len(times) < count:
        errors.append("Duration unavailable; only the first frame could be requested.")
    for time in times:
        pos = len(frames) + 1
        filename = directory / f"frame-{pos:02d}.jpg"
        rc, _, err = run(ffmpeg, [*MEDIA_HEAD, "-v", "error", "-ss", f"{time:.6f}",
                                  "-i", str(source), "-map", f"0:{index}", "-an", "-sn", "-dn",
                                  "-frames:v", "1", "-vf",
                                  "scale=w='max(2,trunc(min(480,480*dar)/2)*2)':h='max(2,trunc(min(480,480/dar)/2)*2)',setsar=1",
                                  "-q:v", "2", "-update", "1", str(filename)], timeout)
        if rc == 0 and filename.is_file() and filename.stat().st_size > 0:
            frames.append({"file": f"samples/{filename.name}", "requested_seek_seconds": round(time, 6)})
        else:
            if filename.is_file():
                filename.unlink()
            errors.append(diagnostic(err, source, out) or f"No frame returned near {time:.3f}s")
    sheet = None
    if frames:
        portrait = display[0] is not None and display[1] is not None and display[1] > display[0]
        count_ok = len(frames)
        cols = min(4 if portrait else 3, count_ok)
        if count_ok == 4:
            cols = 2
        elif count_ok >= 6 and count_ok % 3 == 0:
            cols = 3
        rows = math.ceil(len(frames) / cols)
        output = out / "contact-sheet.jpg"
        # Sequence includes only successfully extracted frames; no labels/overlays.
        rc, _, err = run(ffmpeg, [*FFMPEG_HEAD, "-v", "error", "-framerate", "1",
                                  "-start_number", "1", "-i", str(Path(str(directory).replace("%", "%%")) / "frame-%02d.jpg"),
                                  "-vf", f"tile={cols}x{rows}:nb_frames={len(frames)}:padding=8:margin=8:color=0x141920",
                                  "-frames:v", "1", "-q:v", "2", "-update", "1", str(output)], timeout)
        if rc == 0 and output.is_file() and output.stat().st_size > 0:
            sheet = output.name
        else:
            errors.append(diagnostic(err, source, out) or "Contact sheet generation failed")
            if output.is_file():
                output.unlink()
    return {"status": "complete" if frames and len(frames) == count and sheet else
            ("partial" if frames else "failed"),
            "frames": frames, "contact_sheet": sheet,
            "requested_count": count, "attempted_count": len(times),
            "error": "\n".join(errors)[-2000:] if errors else None}


def build_parser():
    parser = argparse.ArgumentParser(description="Inspect video export offline and write a local QA report.")
    parser.add_argument("video", help="path to a single self-contained local video file")
    parser.add_argument("--out", type=Path, help="new report directory (default: <video-stem>.qa beside source)")
    parser.add_argument("--samples", type=int, choices=range(0, 17), default=6,
                        metavar="N", help="0–16 evenly spaced samples (default 6, 0 disables)")
    parser.add_argument("--freeze-seconds", type=positive, default=2.0, help="minimum near-static length in seconds")
    parser.add_argument("--freeze-db", type=negative_db, default=-50.0, help="freezedetect noise threshold in dB")
    parser.add_argument("--silence-seconds", type=positive, default=1.2, help="minimum quiet interval in seconds")
    parser.add_argument("--silence-db", type=negative_db, default=-45.0, help="silencedetect threshold in dB")
    parser.add_argument("--expect-width", type=int, help="expected display raster width (rotation-aware)")
    parser.add_argument("--expect-height", type=int, help="expected display raster height (rotation-aware)")
    parser.add_argument("--expect-fps", type=expected_fps, help="expected average FPS, e.g. 24 or 24000/1001")
    parser.add_argument("--fps-tolerance", type=positive, default=0.02, help="allowed FPS difference")
    parser.add_argument("--expect-duration", type=positive, help="expected container duration in seconds")
    parser.add_argument("--duration-tolerance", type=positive, default=0.15, help="allowed duration difference in seconds")
    parser.add_argument("--require-audio", action="store_true", help="treat missing audio stream as a requirement failure")
    parser.add_argument("--metadata-only", action="store_true", help="skip decode, scans and samples; label report incomplete")
    parser.add_argument("--timeout", type=positive, default=1800.0, help="timeout per subprocess in seconds")
    parser.add_argument("--version", action="version", version=VERSION)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    for name in ("expect_width", "expect_height"):
        value = getattr(args, name)
        if value is not None and value <= 0:
            parser.error("--" + name.replace("_", "-") + " must be positive")
    try:
        source = Path(args.video).expanduser().resolve(strict=True)
    except (OSError, RuntimeError):
        print("Error: input does not exist or cannot be resolved.", file=sys.stderr)
        return 2
    if not source.is_file() or source.suffix.lower() in BLOCKED_SUFFIXES:
        print("Error: use one self-contained local video, not a folder or playlist.", file=sys.stderr)
        return 2
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        print("Error: install FFmpeg including ffprobe and add both to PATH.", file=sys.stderr)
        return 2
    out = (args.out.expanduser() if args.out else source.with_name(source.stem + ".qa")).resolve()
    try:
        out.mkdir(parents=True, exist_ok=False)
    except OSError:
        print("Error: output directory must be new and writable.", file=sys.stderr)
        return 2
    report = {"schema_version": 1, "tool_version": VERSION, "file": source.name,
              "status": "incomplete", "media": None, "requirements": [], "checks": {},
              "findings": ["Only one selected video track is inspected; audio presence counts all audio tracks.",
                           "Average FPS is metadata, not proof of constant-frame-rate timing.",
                           "Filter times are relative to the selected track's first decoded timestamp.",
                           "Sample times are approximate requested seeks; evenly spaced images may miss brief glitches.",
                           "No timestamps or labels are drawn on exported images; use report.json for the mapping."]}
    code, output, err = run(ffprobe, ["-v", "error", "-protocol_whitelist", "file,pipe",
                                    "-format_whitelist", MEDIA_FORMATS, "-show_format", "-show_streams", "-of", "json",
                                    str(source)], args.timeout)
    if code:
        report["status"] = "probe_failed"
        report["probe_error"] = diagnostic(err, source, out) or f"ffprobe returned {code}"
        return finish(report, out, 2)
    try:
        metadata = json.loads(output)
        streams = metadata["streams"]
        fmt = metadata["format"]
    except (ValueError, KeyError, TypeError):
        report["status"] = "probe_failed"
        report["probe_error"] = "ffprobe did not return usable metadata"
        return finish(report, out, 2)
    video, videos = choose(streams, "video")
    audio, audios = choose(streams, "audio")
    if video is None:
        report["status"] = "no_video_stream"
        report["probe_error"] = "No non-cover-art video track found"
        return finish(report, out, 2)
    info = stream_summary(video, audios, audio)
    info.update({"container": fmt.get("format_name"), "size_bytes": source.stat().st_size,
                 "duration_seconds": number(fmt.get("duration")), "video_stream_count": len(videos)})
    report["media"] = info
    v = info["video"]
    if len(videos) > 1:
        report["findings"].append(f"Multiple video tracks ({len(videos)}); selected stream {v['index']}.")
    if len(audios) > 1:
        report["findings"].append(f"Multiple audio tracks ({len(audios)}); silence scan uses stream {audio['index']}.")
    if not audios:
        report["findings"].append("No audio track; acceptable for intentionally silent deliverables.")
    if v["display_width"] is None or v["display_height"] is None:
        report["findings"].append("Non-quarter-turn or unknown display rotation; confirm in an actual player.")
    if v["sample_aspect_ratio"] not in (None, "1:1", "0:1", "N/A"):
        report["findings"].append("Non-square sample aspect ratio noted; display raster is rotation-aware, not pixel-aspect-corrected.")
    if args.expect_width is not None:
        add_requirement(report, "display_width", args.expect_width, v["display_width"])
    if args.expect_height is not None:
        add_requirement(report, "display_height", args.expect_height, v["display_height"])
    if args.expect_fps is not None:
        add_requirement(report, "average_fps", args.expect_fps, v["average_fps"], args.fps_tolerance)
    if args.expect_duration is not None:
        add_requirement(report, "container_duration_seconds", args.expect_duration,
                        info["duration_seconds"], args.duration_tolerance)
    if args.require_audio:
        add_requirement(report, "audio_stream_present", True, info["audio"]["present"])
    req_fail = any(x["result"] == "fail" for x in report["requirements"])
    req_unknown = any(x["result"] == "unknown" for x in report["requirements"])
    checks = report["checks"]
    if args.metadata_only:
        for k in ("decode", "freezes", "silence", "samples"):
            checks[k] = {"status": "skipped_metadata_only"}
        report["status"] = "requirements_failed" if req_fail else "metadata_only"
        return finish(report, out, 1 if req_fail else (2 if req_unknown else 0))

    rc, progress, err = run(ffmpeg, [*MEDIA_HEAD, "-v", "error", "-xerror", "-i", str(source),
                              "-map", f"0:{v['index']}", "-map", "0:a?", "-sn", "-dn",
                              "-progress", "pipe:1", "-f", "null", "-"], args.timeout)
    frames = re.findall(r"(?m)^frame=\s*(\d+)\s*$", progress)
    count = int(frames[-1]) if frames else None
    if rc == 0 and (count is None or "progress=end" not in progress):
        rc = 125
        err = "FFmpeg exited but did not confirm final frame progress."
    elif rc == 0 and count == 0:
        rc = 1
        err = "FFmpeg completed without reporting any video output frame."
    checks["decode"] = {"status": "pass" if rc == 0 else
                        ("timeout" if rc == 124 else ("incomplete" if rc == 125 else "failed")),
                        "scope": "selected video stream and all audio streams",
                        "video_frames_reported": count,
                        "error": diagnostic(err, source, out) or (f"ffmpeg returned {rc}" if rc else None)}
    if rc:
        for k in ("freezes", "silence", "samples"):
            checks[k] = {"status": "skipped_decode_failed"}
        report["status"] = "incomplete" if rc in (124, 125) else "decode_failed"
        return finish(report, out, 2 if rc in (124, 125) else 1)

    video_duration = v["duration_seconds"] if v["duration_seconds"] and v["duration_seconds"] > 0 else None
    scan_code, _, scan_err = run(ffmpeg, [*MEDIA_HEAD, "-loglevel", "info", "-i", str(source),
                                         "-map", f"0:{v['index']}", "-an", "-sn", "-dn", "-vf",
                                         f"setpts=PTS-STARTPTS,freezedetect=n={args.freeze_db:g}dB:d={args.freeze_seconds:g}",
                                         "-f", "null", "-"], args.timeout)
    freezes = parse_segments(scan_err, "freeze", video_duration) if not scan_code else []
    checks["freezes"] = {"status": "complete" if not scan_code else "failed", "segments": freezes,
                         "threshold_db": args.freeze_db, "minimum_seconds": args.freeze_seconds,
                         "error": (diagnostic(scan_err, source, out) or f"FFmpeg returned {scan_code}") if scan_code else None}
    if audio:
        audio_duration = number(audio.get("duration"))
        scan_code, _, scan_err = run(ffmpeg, [*MEDIA_HEAD, "-loglevel", "info", "-i", str(source),
                                             "-map", f"0:{audio['index']}", "-vn", "-sn", "-dn", "-af",
                                             f"asetpts=PTS-STARTPTS,silencedetect=n={args.silence_db:g}dB:d={args.silence_seconds:g}",
                                             "-f", "null", "-"], args.timeout)
        silence = parse_segments(scan_err, "silence", audio_duration) if not scan_code else []
        checks["silence"] = {"status": "complete" if not scan_code else "failed", "segments": silence,
                             "threshold_db": args.silence_db, "minimum_seconds": args.silence_seconds,
                             "error": (diagnostic(scan_err, source, out) or f"FFmpeg returned {scan_code}") if scan_code else None}
    else:
        checks["silence"] = {"status": "not_applicable_no_audio", "segments": []}

    # Prefer the selected video duration when available. Use container metadata
    # only for seeks, not for a claimed exact segment endpoint.
    sample_duration = video_duration or info["duration_seconds"]
    checks["samples"] = extract_samples(ffmpeg, source, out, v["index"], sample_duration, args.samples,
                                       (v["display_width"], v["display_height"]), args.timeout)
    if freezes:
        report["findings"].append("Near-static intervals can be intended holds, still art, title cards, or subtle motion.")
    if checks["silence"].get("segments"):
        report["findings"].append("Quiet intervals can be intended pauses/fades or sound design; listen before editing.")
    failed_scan = checks["freezes"]["status"] == "failed" or checks["silence"]["status"] == "failed"
    failed_samples = checks["samples"]["status"] in {"partial", "failed"}
    if req_fail:
        report["status"] = "requirements_failed"
        code = 1
    elif req_unknown or failed_scan or failed_samples:
        report["status"] = "incomplete"
        code = 2
    elif freezes or checks["silence"].get("segments") or not audios:
        report["status"] = "review_hints"
        code = 0
    else:
        report["status"] = "checked"
        code = 0
    return finish(report, out, code)


if __name__ == "__main__":
    sys.exit(main())
