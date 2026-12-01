# YouTube automation (n8n)

## Phase 3: source video intake
| File | What it does |
|---|---|
| video-upload-form.json | Login-protected form for a YouTube link and permission |
| process-source-video.json | Validates the link, reads video details, blocks duplicates, saves, sends Telegram notice |

No video is downloaded.

### Setup
1. Create the data table `youtube_source_videos` with the columns in `source-videos-template.csv`
   (`durationSeconds` is number, `publishedAt` is date, the rest are string).
2. Import `process-source-video.json`, select that table in its three data table nodes,
   and select a YouTube credential in both HTTP Request nodes.
3. Optional Telegram: create a bot with @BotFather, send it a message, add a Telegram
   credential, and set `telegramChatId` in the Settings node.
4. Import `video-upload-form.json`, select Process Source Video in **Process Source**,
   and select a Basic Auth credential on the form node.
5. Publish Process Source Video, then Video Upload Form.

### Limits
- Accepts `watch`, `youtu.be`, `live` and `embed` links. Shorts, playlists and channels are rejected.
- Private videos of other channels look the same as deleted ones to the YouTube API.
- The ownership answer is a declaration. Only the "I own" option is checked against your channel.
- To resubmit a video, delete its row or set its status to `failed`.
- The old Drive clip queue form was replaced. It remains in git history.

## Phase 4: viral moment detection
`detect-viral-moments.json` finds the best Shorts moments in a video that Phase 3 accepted.

Transcript (YouTube captions or Drive SRT/VTT) -> sentences -> Gemini -> score and filter ->
`youtube_clip_moments` table -> optional Telegram review.

### Setup
1. Create the data table `youtube_clip_moments` with the columns in `viral-moments-template.csv`
   (`rank`, `startSeconds`, `endSeconds`, `durationSeconds`, `viralScore` are number, the rest string).
2. Import the workflow. Select the tables, then YouTube, Google Drive, Gemini and Basic Auth credentials.
   Gemini on n8n gateway credits uses your n8n credits.
3. Optional Telegram: set `telegramChatId` in Settings and select a Telegram credential.
4. Open the form, enter the video ID, and read the results in the moments table.

### Scoring (1 to 100)
Hook strength 30%, audience interest 25%, emotional impact 15%, clarity 15%, standalone value 15%.
Three points less above 60 seconds. Clips must be 20 to 90 seconds with a score of 55 or more.
Maximum moments: 1 under 2 minutes, 3 under 5 minutes, otherwise 5 to 10 by length.
Gemini gives the part scores. No score guarantees views.

### Limits
- Clip times are estimated inside each caption line. Check cut points before publishing.
- Auto captions can be wrong (symbols are often lost). Correct them in an SRT file for subtitles.
- A transcript with too few words, or mostly `[Music]` or `foreign`, is rejected.
- To run a video again, change its status from `moments_ready` to `received`.
  Older moment rows stay in the table.

## Clip uploader
`youtube-clip-uploader.json` posts clips listed in the `youtube_clip_queue` data table
(columns in `clip-queue-template.csv`) to YouTube, hourly from 07:00 to 22:00 IST.
Add only videos you made or have permission to publish. Connect Google Drive and
YouTube credentials and select the table in its data table nodes.

## Queue fields
| Field | Meaning |
|---|---|
| driveFileId | The ID in the file link: `drive.google.com/file/d/<ID>/view` |
| genre | Any label, such as `tech` or `comedy` |
| categoryId | YouTube category number, such as 27 (Education). Blank means 22 |
| status | Set to `ready` to queue it. Then `uploading`, `uploaded` or `failed` |

## Settings node
- `dailyLimit`: 10 by default. The schedule allows at most 16 runs a day.
  For up to 20, change the cron to `0 4-23 * * *`.
- `privacyStatus`: `private` by default.

## Limits
- YouTube locks API uploads to private if the Google API project is unaudited.
- Channels have their own daily upload limits, separate from API quota.
- Failed or stuck `uploading` rows are not retried. Check YouTube first, to avoid duplicates.
- Large videos may exceed your n8n plan's memory or time limits.
