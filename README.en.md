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
- **Quality buttons:** Size (exact or estimated) for every quality, with ⭐ on the highest suitable one. If nothing is picked within 30 seconds, the best video quality starts automatically.
- **Media type:** Video as a playable Telegram video when possible, photos as photos, audio as MP3 where suitable.
- **Progress and cancel:** Percentage while downloading; cancel while queued or running.
- **👀 reaction:** Added to your message the moment a supported link is detected.
- **Single item:** Even playlist or channel links yield only the first item.
- **Concurrency:** At most 2 downloads at a time. No per-user quota.
- **Maintenance mode:** During updates everyone gets an estimated finish time; the new version clears it automatically.
- **Error reporting:** Errors go to `logs/bot.log`; unexpected errors are DM'd only to the paired owner (at most 1 message per minute).
- **Group welcome:** When added to a group the bot sends a card with "DM (Settings)" and "Support" buttons.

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
- **Error alerts:** Send the `/logbagla ...` line from the `.log-owner` file in the project folder to the bot's DM. Once paired, alerts arrive there. Try `/logtest`.

## Caveats

- **50 MB limit:** The Telegram Cloud Bot API does not let bots send files over 50 MB. Bigger files need a [Local Bot API Server](https://github.com/tdlib/telegram-bot-api), which this version does not ship. Qualities above the limit are never listed.
- **Site blocks:** Instagram, X and Facebook sometimes block bot access. Even a public link can fail.
- **Copyright:** You are responsible for how you use downloaded content. This is a technical tool only.
- **Site rules and ban risk:** YouTube, Instagram, TikTok, X and Facebook prohibit automated access and unauthorised downloads in their terms. This tool never uses account cookies, so the risk falls on the machine's IP rather than your account: heavy use can trigger "Sign in to confirm you're not a bot", 403/429 errors or a temporary IP block. Blocks usually last hours to days; a home connection and a slow pace lower the risk.

## Files

| File | Purpose |
| --- | --- |
| `bot.py` | Telegram entry point, quality menu, download flow |
| `media.py` | `yt-dlp` calls, quality/size calculation, download |
| `error_alerts.py` | Log file, owner pairing, DM alerts |
| `maintenance.py` | Maintenance mode responder |
| `group_welcome.py` | Welcome message on group join |
| `baslat.cmd` | One-click launcher for Windows |

## Privacy

No token, API key, user ID or personal data is in this repo. Runtime files (`.env`, `logs/`, `.log-owner`, `.maintenance`) are excluded via `.gitignore`.

---

<p align="center">
  <b>balyiyen</b> · <a href="https://t.me/yeb_dbm">Telegram</a> · <a href="https://github.com/balyiyen?tab=repositories">Other tools</a>
</p>

<p align="center"><sub>Built with vibecoding.</sub></p>
