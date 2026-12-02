#!/usr/bin/env python3
"""Cut approved moments from an original video into 1080x1920 Shorts with FFmpeg.

The whole frame is kept (fitted over a blurred background), so nothing important
is cropped. Only black bars are removed. Run with --help for the options.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

WIDTH, HEIGHT, FPS = 1080, 1920, 30
STOPWORDS = set(
    "a an and are as at be been but by can could do does for from had has have how i in into is it its "
    "let like of on or our so than that the their them then there these they this to us use was we were "
    "what when where which who why will with would you your".split()
)
TIMING = re.compile(r"((?:\d+:)?\d{2}:\d{2}[.,]\d{3})\s*-->\s*((?:\d+:)?\d{2}:\d{2}[.,]\d{3})")


class RenderError(Exception):
    pass


def run(args):
    done = subprocess.run(args, capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise RenderError(f"{args[0]} failed:\n{done.stderr[-1500:]}")
    return done


def ffmpeg(*args):
    return run(["ffmpeg", "-hide_banner", "-nostdin", "-y", *args])


def probe(path):
    out = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]).stdout
    data = json.loads(out)
    streams = {s["codec_type"]: s for s in reversed(data.get("streams", []))}
    if "video" not in streams:
        raise RenderError(f"No video stream in {path}")
    return {
        "duration": float(data["format"]["duration"]),
        "video": streams["video"],
        "audio": streams.get("audio"),
    }


def seconds(stamp):
    total = 0.0
    for part in stamp.replace(",", ".").split(":"):
        total = total * 60 + float(part)
    return total


def read_words(srt_text):
    """Turn SRT or VTT cues into words. Times inside a cue are estimated from word length."""
    cues = []
    for block in re.split(r"\n\s*\n", srt_text.replace("\r", "").lstrip("﻿")):
        lines = block.split("\n")
        for index, line in enumerate(lines):
            match = TIMING.search(line)
            if not match:
                continue
            text = re.sub(r"<[^>]*>|\[[^\]]*\]", " ", " ".join(lines[index + 1:]))
            text = " ".join(text.split())
            if text and not (cues and cues[-1][2] == text):
                cues.append((seconds(match[1]), seconds(match[2]), text))
            break
    cues.sort()
    words = []
    for index, (start, end, text) in enumerate(cues):
        # Auto captions overlap on screen, so a cue ends where the next one starts
        if index + 1 < len(cues) and cues[index + 1][0] > start:
            end = min(end, cues[index + 1][0])
        parts = text.split()
        letters = sum(len(p) + 1 for p in parts)
        clock = start
        for part in parts:
            length = (end - start) * (len(part) + 1) / letters
            words.append({"text": part, "start": clock, "end": clock + length})
            clock += length
    return words


def find_silences(source, start, duration, noise_db, min_silence):
    log = ffmpeg(
        "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(source), "-vn",
        "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}", "-f", "null", "-",
    ).stderr
    starts = [float(v) for v in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(v) for v in re.findall(r"silence_end: (-?[\d.]+)", log)]
    ends += [duration] * (len(starts) - len(ends))
    return [(max(0.0, a), min(duration, b)) for a, b in zip(starts, ends)]


def keep_ranges(duration, silences, padding=0.2):
    """Parts of the segment to keep, snapped to frames so audio and video stay in sync."""
    snap = lambda t: round(t * FPS) / FPS
    keep, cursor = [], 0.0
    for start, end in silences:
        # Silence at the very start or end needs padding on the speech side only
        cut_from = start + padding if start > 0.05 else 0.0
        cut_to = end - padding if end < duration - 0.05 else duration
        if cut_to - cut_from < 0.2:
            continue
        if snap(cut_from) > snap(cursor):
            keep.append((snap(cursor), snap(cut_from)))
        cursor = cut_to
    if snap(duration) > snap(cursor):
        keep.append((snap(cursor), snap(duration)))
    return keep


def remap(time, keep):
    """Time in the original segment to time in the shortened clip."""
    passed = 0.0
    for start, end in keep:
        if time < start:
            return passed
        if time <= end:
            return passed + time - start
        passed += end - start
    return passed


def black_bar_crop(source, start, duration, video):
    """Crop filter for black bars only. Returns None unless the bars are clear and modest."""
    log = ffmpeg(
        "-ss", f"{start:.3f}", "-t", f"{min(duration, 20):.3f}", "-i", str(source), "-an",
        "-vf", "fps=2,cropdetect=limit=24:round=2:reset=0", "-f", "null", "-",
    ).stderr
    found = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", log)
    if not found:
        return None
    w, h, x, y = map(int, found[-1])
    full_w, full_h = int(video["width"]), int(video["height"])
    # A dark scene can look like bars, so never remove more than half of either side
    if w < full_w * 0.5 or h < full_h * 0.5 or (w >= full_w - 4 and h >= full_h - 4):
        return None
    return f"crop={w}:{h}:{x}:{y}"


def ass_time(value):
    centi = max(0, round(value * 100))
    return f"{centi // 360000}:{centi // 6000 % 60:02}:{centi // 100 % 60:02}.{centi % 100:02}"


def ass_text(text):
    return text.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def normal(word):
    return re.sub(r"^\W+|\W+$", "", word.lower())


def keywords_for(moment, title):
    if moment.get("keywords"):
        return {normal(k) for k in moment["keywords"]}
    found = {normal(w) for w in f"{title} {moment.get('suggestedHook', '')}".split()}
    return {w for w in found if len(w) > 3 and w not in STOPWORDS}


def group_words(words, max_words=3, max_chars=18):
    groups = []
    for word in words:
        last = groups[-1] if groups else None
        if (
            last
            and len(last) < max_words
            and len(" ".join(w["text"] for w in last + [word])) <= max_chars
            and word["start"] - last[-1]["end"] < 0.6
            and not re.search(r"[.?!।]$", last[-1]["text"])
        ):
            last.append(word)
        else:
            groups.append([word])
    return groups


def build_ass(words, keywords, hook, clip_length, font):
    # ASS colours are &HBBGGRR&
    white, yellow, green = "&HFFFFFF&", "&H00E5FF&", "&H5CFF3C&"
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Word,{font},82,&H00FFFFFF,&H00000000,&H80000000,1,1,6,2,5,70,70,0,1
Style: Hook,{font},62,&H00FFFFFF,&H00000000,&H80000000,1,3,14,0,8,90,90,230,1

[Events]
Format: Layer, Start, End, Style, Text
"""
    events = []
    if hook:
        events.append(f"Dialogue: 0,{ass_time(0)},{ass_time(min(3.5, clip_length))},Hook,{ass_text(hook)}")
    groups = group_words(words)
    for number, group in enumerate(groups):
        group_end = group[-1]["end"] + 0.25
        if number + 1 < len(groups):
            group_end = min(group_end, groups[number + 1][0]["start"])
        for index, word in enumerate(group):
            until = group[index + 1]["start"] if index + 1 < len(group) else group_end
            if until - word["start"] < 0.01:
                continue
            parts = []
            for other, item in enumerate(group):
                key = normal(item["text"]) in keywords or any(c.isdigit() for c in item["text"])
                text = ass_text(item["text"])
                if other == index:
                    parts.append(f"{{\\c{green}\\fscx112\\fscy112}}{text}{{\\r}}")
                elif key:
                    parts.append(f"{{\\c{yellow}}}{text}{{\\c{white}}}")
                else:
                    parts.append(text)
            events.append(
                f"Dialogue: 1,{ass_time(word['start'])},{ass_time(until)},Word,"
                f"{{\\pos({WIDTH // 2},1500)}}{' '.join(parts)}"
            )
    return head + "\n".join(events) + "\n"


def cut_graph(keep, has_audio):
    """Filter graph that joins the kept ranges. Short audio fades stop clicks at the cuts."""
    lines, pads = [], []
    count = len(keep)
    lines.append(f"[0:v]fps={FPS},setpts=PTS-STARTPTS,split={count}" + "".join(f"[vs{i}]" for i in range(count)))
    if has_audio:
        lines.append(f"[0:a]asetpts=PTS-STARTPTS,asplit={count}" + "".join(f"[as{i}]" for i in range(count)))
    for i, (start, end) in enumerate(keep):
        lines.append(f"[vs{i}]trim=start={start:.4f}:end={end:.4f},setpts=PTS-STARTPTS[v{i}]")
        pads.append(f"[v{i}]")
        if has_audio:
            fade_out = max(0.0, end - start - 0.02)
            lines.append(
                f"[as{i}]atrim=start={start:.4f}:end={end:.4f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:d=0.02,afade=t=out:st={fade_out:.4f}:d=0.02[a{i}]"
            )
            pads.append(f"[a{i}]")
    audio_out = "[aout]" if has_audio else ""
    lines.append("".join(pads) + f"concat=n={count}:v=1:a={int(has_audio)}[vout]{audio_out}")
    return lines


def loudness_filter(source, start, duration, keep):
    """Two pass EBU R128: measure first, then apply the measured values."""
    target = "loudnorm=I=-14:TP=-1.5:LRA=11"
    graph = cut_graph(keep, True) + [f"[aout]{target}:print_format=json[measured]"]
    log = ffmpeg(
        "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(source),
        "-filter_complex", ";".join(graph), "-map", "[measured]", "-map", "[vout]", "-f", "null", "-",
    ).stderr
    values = json.loads(log[log.rindex("{"):log.rindex("}") + 1])
    if values["input_i"] == "-inf":
        return None
    return (
        f"{target}:measured_I={values['input_i']}:measured_TP={values['input_tp']}"
        f":measured_LRA={values['input_lra']}:measured_thresh={values['input_thresh']}"
        f":offset={values['target_offset']}:linear=true"
    )


def render(source, info, moment, words, options, work):
    moment_id = re.sub(r"[^\w-]", "_", str(moment["momentId"]))
    wanted_start, wanted_end = float(moment["startSeconds"]), float(moment["endSeconds"])
    if wanted_start < 0 or wanted_end <= wanted_start or wanted_end > info["duration"] + 0.5:
        raise RenderError(
            f"Moment {wanted_start}-{wanted_end}s is outside the source ({info['duration']:.1f}s). Wrong file?"
        )
    inside = [w for w in words if wanted_start - 0.05 <= (w["start"] + w["end"]) / 2 <= wanted_end + 0.05]
    if not inside:
        raise RenderError("No caption words for this moment. Check the SRT file.")
    # Caption times are estimates, so leave a little room on both sides
    start = max(0.0, wanted_start - 0.15)
    duration = min(info["duration"], wanted_end + 0.3) - start
    has_audio = info["audio"] is not None

    keep = [(0.0, round(duration * FPS) / FPS)]
    if has_audio and options.silence:
        silences = find_silences(source, start, duration, options.noise_db, options.min_silence)
        keep = keep_ranges(duration, silences) or keep
    length = sum(b - a for a, b in keep)

    shifted = []
    for word in inside:
        a, b = remap(word["start"] - start, keep), remap(word["end"] - start, keep)
        shifted.append({"text": word["text"], "start": a, "end": max(b, a + 0.08)})
    subtitles = work / f"{moment_id}.ass"
    hook = moment.get("suggestedHook", "") if options.hook else ""
    subtitles.write_text(
        build_ass(shifted, keywords_for(moment, options.title), hook, length, options.font), encoding="utf-8"
    )

    graph = cut_graph(keep, has_audio)
    bars = black_bar_crop(source, start, duration, info["video"])
    graph.append(f"[vout]{bars + ',' if bars else ''}split=2[bg][fg]")
    graph.append(
        f"[bg]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},"
        "gblur=sigma=30,eq=brightness=-0.18[back]"
    )
    # Fit the frame above the caption area, keeping its aspect ratio
    graph.append(f"[fg]scale={WIDTH}:1000:force_original_aspect_ratio=decrease:force_divisible_by=2[front]")
    graph.append(f"[back][front]overlay=(W-w)/2:(H-h)/2-80,setsar=1,ass={subtitles.name},format=yuv420p[video]")
    maps = ["-map", "[video]"]
    if has_audio:
        loud = loudness_filter(source, start, duration, keep)
        graph.append(f"[aout]{loud + ',' if loud else ''}aresample=48000[audio]")
        maps += ["-map", "[audio]", "-c:a", "aac", "-b:a", "192k"]

    target = (options.out / f"{moment_id}.mp4").resolve()
    partial = target.with_suffix(".part.mp4")
    # Run inside the work folder so the subtitle filter needs no path escaping
    run_in = [
        "ffmpeg", "-hide_banner", "-nostdin", "-y",
        "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(source.resolve()),
        "-filter_complex", ";".join(graph), *maps,
        "-c:v", "libx264", "-preset", options.preset, "-crf", "20", "-r", str(FPS),
        "-movflags", "+faststart", str(partial),
    ]
    done = subprocess.run(run_in, cwd=work, capture_output=True, text=True, errors="replace")
    if done.returncode:
        partial.unlink(missing_ok=True)
        raise RenderError(f"ffmpeg failed:\n{done.stderr[-1500:]}")
    partial.replace(target)

    made = probe(target)
    preview = target.with_name(f"{moment_id}_preview.jpg")
    points = [made["duration"] * p for p in (0.05, 0.5, 0.9)]
    inputs = [arg for point in points for arg in ("-ss", f"{point:.2f}", "-i", str(target))]
    ffmpeg(
        *inputs, "-filter_complex",
        "[0:v]scale=360:-2[a];[1:v]scale=360:-2[b];[2:v]scale=360:-2[c];[a][b][c]hstack=3",
        "-frames:v", "1", "-q:v", "4", str(preview),
    )
    return {
        "momentId": moment["momentId"],
        "status": "rendered",
        "file": str(target),
        "preview": str(preview),
        "width": made["video"]["width"],
        "height": made["video"]["height"],
        "durationSeconds": round(made["duration"], 2),
        "silenceRemovedSeconds": round(max(0.0, round(duration * FPS) / FPS - length), 2),
        "blackBarsRemoved": bool(bars),
        "hasAudio": has_audio,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--source", type=Path, required=True, help="original video file")
    parser.add_argument("--job", type=Path, required=True, help="JSON file with videoId, title and moments")
    parser.add_argument("--captions", type=Path, required=True, help="SRT or VTT file of the whole video")
    parser.add_argument("--out", type=Path, required=True, help="output folder")
    parser.add_argument("--font", default="DejaVu Sans", help="use 'Noto Sans Devanagari' for Hindi script")
    parser.add_argument("--preset", default="medium", help="x264 preset")
    parser.add_argument("--noise-db", type=float, default=-35, help="quieter than this counts as silence")
    parser.add_argument("--min-silence", type=float, default=0.8, help="shortest silence to shorten, seconds")
    parser.add_argument("--keep-silence", dest="silence", action="store_false", help="do not remove silence")
    parser.add_argument("--no-hook", dest="hook", action="store_false", help="no title text at the start")
    parser.add_argument("--overwrite", action="store_true", help="render clips that already exist")
    options = parser.parse_args(argv)

    for path in (options.source, options.job, options.captions):
        if not path.is_file():
            parser.error(f"File not found: {path}")
    job = json.loads(options.job.read_text(encoding="utf-8"))
    options.title = job.get("title", "")
    moments = job.get("moments") or []
    if not moments:
        parser.error("The job file has no moments.")
    info = probe(options.source)
    expected = float(job.get("durationSeconds") or 0)
    if expected and abs(info["duration"] - expected) > 3:
        parser.error(
            f"Source is {info['duration']:.0f}s but the video is {expected:.0f}s. This looks like the wrong file."
        )
    words = read_words(options.captions.read_text(encoding="utf-8-sig"))
    if not words:
        parser.error("No words found in the captions file.")
    options.out.mkdir(parents=True, exist_ok=True)

    results = []
    with tempfile.TemporaryDirectory() as temp:
        for moment in moments:
            name = re.sub(r"[^\w-]", "_", str(moment.get("momentId", "?")))
            target = options.out / f"{name}.mp4"
            try:
                if target.exists() and not options.overwrite:
                    result = {"momentId": moment["momentId"], "status": "already_exists", "file": str(target.resolve())}
                else:
                    result = render(options.source, info, moment, words, options, Path(temp))
            except (RenderError, KeyError, ValueError) as error:
                result = {"momentId": moment.get("momentId"), "status": "failed", "error": str(error)}
            print(f"{result['momentId']}: {result['status']}", result.get("error", ""), flush=True)
            results.append(result)
    report = options.out / "render-report.json"
    report.write_text(json.dumps({"videoId": job.get("videoId"), "clips": results}, indent=2), encoding="utf-8")
    print(f"Report: {report.resolve()}")
    return 1 if any(r["status"] == "failed" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
