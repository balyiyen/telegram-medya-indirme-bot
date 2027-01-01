<p align="right"><a href="README.md">🇹🇷 Türkçe</a> · <b>🇬🇧 English</b></p>

# Yeb downloader

A Telegram bot: analyse any public media link, get quality/size buttons, and receive the selected content in Telegram.

<p align="center">
  <img alt="" src="https://img.shields.io/badge/Python%203.11%2B-3776AB?logo=python&logoColor=white&style=flat-square">
  <img alt="" src="https://img.shields.io/badge/Telegram-bot-26A5E4?logo=telegram&logoColor=white&style=flat-square">
  <img alt="" src="https://img.shields.io/badge/yt--dlp-powered-ff0000?style=flat-square">
  <img alt="" src="https://img.shields.io/badge/license-MIT-green?style=flat-square">
</p>

## Features

- **Link analysis:** YouTube, Instagram, TikTok, X/Twitter, Facebook and PeerTube (as far as `yt-dlp` supports them).
- **Quality buttons:** Size (exact or estimated) for every quality, with ⭐ on the highest suitable one. The best quality starts downloading in the background while the menu is open; if nothing is picked within 30 seconds or ⭐ is pressed, it is sent right away. Picking another quality does not cancel the pre-download: it finishes in the background and stays cached, so a later request for the same link shows the quality menu instantly from cache without re-analysing and reuses the best quality without downloading again. When old media is removed for the 10 GB limit, its link entry is removed as well.
- **Media type:** Video as a playable Telegram video when possible, photos as photos, multiple photos as an album, audio as MP3 where suitable. TikTok photo posts with a song also offer a “🎬 Video” option: the photos are turned into a video with the song via FFmpeg.
- **Progress and cancel:** Percentage while downloading; cancel while queued or running.
- **👀 reaction:** Added to your message the moment a supported link is detected.
- **Single item:** Even playlist or channel links yield only the first item.
- **Concurrency:** At most 2 downloads at a time. No per-user quota.
- **Group settings and TR/EN language:** In DM run `/start ayarlar` to reach your group list; each group's language (Turkish by default) can be changed only by that group's admins or whoever added the bot. All bot messages follow the chosen language.
- **Auto cleanup:** When the temp download folder passes 10 GB the oldest jobs are deleted; the disk never fills up.
- **Maintenance mode:** During updates everyone gets an estimated finish time; the new version clears it automatically.
- **Error reporting:** Errors go to `logs/bot.log`; unexpected errors are DM'd only to the paired owner (at most 1 message per minute).
- **Group welcome:** When added to a group the bot sends a card with "DM (Settings)" and "Support" buttons.
- **Large media (optional):** Files over 50 MB up to 2000 MB via a local Bot API server. See [Local Bot API server](#local-bot-api-server-large-files).

> Public content only. No account cookies or sessions; private or login-only content cannot be downloaded.

## Screenshots

| Quality menu | Delivered in Telegram |
| --- | --- |
| ![](docs/01-kalite.jpg) | ![](docs/02-teslim.jpg) |

## Requirements

- Windows 10/11 (also works on Linux and macOS)
- Python 3.11+
- **FFmpeg** (MP3 and video muxing) — `winget install Gyan.FFmpeg`
- **Node.js** (some YouTube formats) — `winget install OpenJS.NodeJS.LTS`

## Setup

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy the token.
2. **Important:** in BotFather run `/setprivacy` → pick your bot → `Disable`. Without this the bot cannot read group messages. If you added the bot to a group before changing this, remove and re-add it.
3. Download this repo and open a terminal in the folder.
4. Copy `.env.example` to `.env` and put your token in `TELEGRAM_BOT_TOKEN`.
5. Run:

```powershell
.\baslat.cmd
```

The first run creates a virtual environment and installs dependencies; later runs start straight away.

Manual setup:

```powershell
py -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python bot.py
```

## Usage

- **DM:** Send a link, pick a quality. That's it.
- **Group:** Add the bot to a group, send the link in the group. The quality menu appears in the group; the person who sent the link (or a group admin) can pick the quality and cancel. `/start` and `/yardim` work in groups too.
- **Group settings / language:** In DM run `/start ayarlar` (or tap **DM (Settings)** in the welcome card). The menu lets you change your own language and the language of groups you added the bot to. Only a group's admins can change that group's language.
- **Error alerts:** Send the `/logbagla ...` line from the `.log-owner` file in the project folder to the bot's DM. Once paired, alerts arrive there. Try `/logtest`.

## Local Bot API server (large files)

The Telegram Cloud API caps files at 50 MB, so large videos cannot be sent. A **local Bot API server** on your own machine raises that to 2000 MB.

1. You need `botapi\telegram-bot-api.exe`. The binary is not in this repo (excluded via `.gitignore`). Download a Windows x64 build from [SwissCore92/telegram-bot-api-bin](https://github.com/SwissCore92/telegram-bot-api-bin/releases) and unzip it into `botapi\`. **Security:** this is a third-party build; compare the zip's SHA256 with the publisher's value, or compile the official [tdlib/telegram-bot-api](https://github.com/tdlib/telegram-bot-api) source yourself.
2. Get `api_id` and `api_hash` from [my.telegram.org/apps](https://my.telegram.org/apps).
3. Add to `.env`:

```ini
TELEGRAM_API_ID=1234567
TELEGRAM_API_HASH=abcdef0123456789abcdef0123456789
YEB_API_URL=http://127.0.0.1:8081/bot
YEB_FILE_URL=http://127.0.0.1:8081/file/bot
YEB_UPLOAD_LIMIT=2000000000
```

4. Start the server: `botapi-baslat.cmd` (runs in its own window and must stay open).
5. Restart the bot: `baslat.cmd`.

If the server is off while `YEB_API_URL` is set, the bot cannot connect; if you don't need large files, remove those lines and drop `YEB_UPLOAD_LIMIT` (defaults to 50 MB).

## Auto-start on Windows

- `kur-otomatik-baslat.cmd` → creates a Task Scheduler task ("Yeb downloader") that starts the bot at logon.
- `kaldir-otomatik-baslat.cmd` → removes the task.
- To auto-start the local Bot API server too, apply the same approach with a separate task for `botapi-baslat.cmd`.

## Caveats

- **50 MB limit:** The Telegram Cloud Bot API does not let bots send files over 50 MB. For bigger files you can set up a [local Bot API server](#local-bot-api-server-large-files). Qualities above the limit are never listed.
- **Site blocks:** Instagram, X and Facebook sometimes block bot access. Even a public link can fail.
- **Copyright:** You are responsible for how you use downloaded content. This is a technical tool only.
- **Site rules and ban risk:** YouTube, Instagram, TikTok, X and Facebook prohibit automated access and unauthorised downloads in their terms. This tool never uses account cookies, so the risk falls on the machine's IP rather than your account: heavy use can trigger "Sign in to confirm you're not a bot", 403/429 errors or a temporary IP block. Blocks usually last hours to days; a home connection and a slow pace lower the risk.

## Files

| File | Purpose |
| --- | --- |
| `bot.py` | Telegram entry point, quality menu, download flow, settings menu |
| `media.py` | `yt-dlp` / `gallery-dl` calls, quality/size calculation, download |
| `texts.py` | TR/EN text dictionary |
| `settings.py` | Group IDs and language preferences (`.settings.json`) |
| `storage.py` | Temp download folder and 10 GB auto cleanup |
| `error_alerts.py` | Log file, owner pairing, DM alerts |
| `maintenance.py` | Maintenance mode responder |
| `group_welcome.py` | Welcome message on group join |
| `baslat.cmd` | One-click launcher for Windows |
| `kur-otomatik-baslat.cmd` | Logon auto-start task |
| `botapi-baslat.cmd` | Start the local Bot API server |

## Privacy

No token, API key, user ID or personal data is in this repo. Runtime files (`.env`, `logs/`, `.log-owner`, `.maintenance`, `.settings.json`, `cache/`) are excluded via `.gitignore`. Third-party binaries under `botapi/` are not committed either.

---

<p align="center">
  <b>balyiyen</b> · <a href="https://t.me/yeb_dbm">Telegram</a> · <a href="https://github.com/balyiyen?tab=repositories">Other tools</a>
</p>

<p align="center"><sub>Built with vibecoding.</sub></p>
