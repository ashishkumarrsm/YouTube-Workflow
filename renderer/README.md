# Shorts renderer (Phase 5)

`render_shorts.py` cuts the moments from Phase 4 out of the original video and makes
1080x1920 MP4 Shorts with FFmpeg. n8n Cloud cannot run FFmpeg, so run this on your own
computer, a small server, or a free CI job (see "Where to run").

Needs Python 3.9+ and FFmpeg (with libass).

## Use
1. Put the original video file (you own it) next to the files below.
2. Save the video's captions as `captions.srt` (YouTube Studio, or the Phase 4 transcript file).
3. Make `job.json` from the Phase 4 result:
```json
{"videoId": "abc", "title": "Video title", "durationSeconds": 806,
 "moments": [{"momentId": "abc_12000", "startSeconds": 12.0, "endSeconds": 48.5,
              "suggestedHook": "Short hook line"}]}
```
4. Run:
```
python3 render_shorts.py --source video.mp4 --job job.json --captions captions.srt --out clips
```
Output per moment: `<momentId>.mp4`, `<momentId>_preview.jpg` (3 frames) and `render-report.json`.
Add `"keywords": ["word"]` to a moment to choose the highlighted words.

## What it does
- Keeps the whole picture: fitted over a blurred background. Only black bars are removed.
  No face tracking, so a speaker in a wide shot stays small.
- Word-by-word subtitles: current word green, keywords and numbers yellow. Hook text shows for 3.5 s.
- Audio to -14 LUFS (two pass). Silences over 0.8 s are shortened, cuts are frame-aligned.
- Skips clips that already exist (`--overwrite` to redo). A bad moment does not stop the others.
- Refuses a file whose length differs from `durationSeconds` by more than 3 s.

## Limits
- Subtitle timing is estimated from caption lines, so words can be off by a fraction of a second.
- YouTube auto captions have mistakes. Use a corrected SRT.
- Hindi script needs a font: `--font "Noto Sans Devanagari"` (install it first).
- No transitions, music or face-aware crop.
- Tested only on generated video, not on a real recording yet.

## Tests
`python3 test_render.py` (about 1 minute).

## Where to run
- Your computer: free, simplest.
- GitHub Actions: free for public repos, but never put your video in a public repo.
- Cloud Run, Colab and similar have free limits, but they need a Google Cloud account or
  restrict some uses. Check their terms first.
