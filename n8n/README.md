# YouTube Clip Uploader (n8n)

Each run uploads one clip from Google Drive to YouTube and picks a different genre
from the previous one when possible. It runs hourly from 07:00 to 22:00 IST.

## Use only permitted clips
Add only videos you made, or that you have clear permission or a licence to publish.
The workflow skips rows without `rightsNote` and `rightsConfirmed`. It cannot verify
that the note is true. Permission alone does not make reused clips eligible for
monetization: add your own commentary or editing.

## Setup
1. Import `youtube-clip-uploader.json` into n8n.
2. Create a data table `youtube_clip_queue` with the columns in `clip-queue-template.csv`.
   Types: `rightsConfirmed` and `madeForKids` are boolean; `claimedAt` and `uploadedAt`
   are date; the rest are string.
3. Select that table in the four data table nodes.
4. Connect a Google Drive credential and a YouTube credential.
5. Upload one test clip while privacy is `private`, then check YouTube Studio.
6. Publish the workflow.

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
