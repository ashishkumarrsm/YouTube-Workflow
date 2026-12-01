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
