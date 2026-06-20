# YouTube Transcript Toolkit

Grab the transcript YouTube **already has** for a video and turn it into clean,
chaptered Markdown — as a desktop app, a one-line CLI, or a Claude Code skill.
No Whisper, no GPU, no audio download. About 99% of YouTube videos already carry
captions, so this is the fast path to "what is this video about."

- **Desktop app** (macOS & Windows): paste a link, click **Save to Downloads** or **Copy to clipboard**.
- **CLI**: `python src/get_transcript.py "URL" --md`
- **Claude Code skill**: ask Claude "save this video's transcript" and it runs the engine.

Output is organized into the video's **chapters** (one timestamp each) with readable
prose under each. Videos without chapters get ~5–10 evenly spaced time markers instead.

---

## Requirements

- **Python 3.9+** (on macOS, the [python.org](https://www.python.org/downloads/) build is recommended — it includes Tkinter).
- Python packages:
  ```
  pip install youtube-transcript-api yt-dlp
  ```
- A **local / residential internet connection.** YouTube blocks datacenter/cloud IPs,
  so this works from your own machine but not from a cloud sandbox. (You can route a
  cloud host through a residential proxy with `--proxy`; see below.)

---

## The desktop app

A small window with a URL field and two buttons. Both buttons build the **same**
chaptered Markdown document — Save writes it to your Downloads, Copy puts it on your
clipboard ready to paste into a chat.

### macOS

```bash
git clone https://github.com/freyjay/youtube-transcript-toolkit.git
cd youtube-transcript-toolkit
pip3 install youtube-transcript-api yt-dlp
bash install/macos/build_mac_app.command
```

This creates **"YouTube Transcript.app"** on your Desktop. Double-click it.
(Building it locally avoids the macOS "unidentified developer" prompt. If the first
save asks for permission to access your Downloads folder, click Allow. A crash log,
if ever needed, is written to `~/Library/Logs/YouTubeTranscript.log`.)

### Windows

```bat
git clone https://github.com/freyjay/youtube-transcript-toolkit.git
cd youtube-transcript-toolkit
pip install youtube-transcript-api yt-dlp
install\windows\install_windows.bat
```

This installs the app to `%LOCALAPPDATA%\YouTubeTranscript` and creates a
**"YouTube Transcript"** shortcut on your Desktop. Double-click it.
(Manual fallback: from `src\`, run `pythonw transcript_app.py`.)

---

## The command line

```bash
python src/get_transcript.py "https://www.youtube.com/watch?v=VIDEO_ID"        # print to screen
python src/get_transcript.py "URL" --md                                       # chaptered .md -> ~/Downloads
python src/get_transcript.py "URL" --md ~/somewhere/                          # choose folder/file
python src/get_transcript.py "URL" --md --timestamps                         # dense per-line timestamps
python src/get_transcript.py VIDEO_ID --lang en,en-US                        # language preference
python src/get_transcript.py "URL" --proxy http://user:pass@host:port        # residential proxy
```

| Flag | What it does |
|------|--------------|
| `--md [PATH]` | Save Markdown instead of printing. No path → `~/Downloads/<video title>.md`. |
| `--timestamps` | Dense, per-caption timestamps (instead of the default chapter layout). |
| `--lang a,b` | Preferred caption language(s), comma-separated. Falls back to any track. |
| `--chunk N` | Split printed output into N-character chunks (rarely needed). |
| `--proxy URL` | Residential proxy for cloud/datacenter hosts (or set `YT_PROXY`). |

---

## The Claude Code skill

Drop the `skill/` folder into your Claude skills directory:

```bash
# macOS / Linux
cp -r skill ~/.claude/skills/youtube-transcript

# Windows
xcopy /E /I skill "%USERPROFILE%\.claude\skills\youtube-transcript"
```

Then in Claude Code: *"summarize this video: <link>"* or *"save this video's transcript: <link>"*.

---

## How it works

The engine asks YouTube for the caption track via
[`youtube-transcript-api`](https://pypi.org/project/youtube-transcript-api/), falling
back to [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) if needed, and uses `yt-dlp` to
fetch the title, channel, and chapter markers for the Markdown header. It then groups
the captions into prose paragraphs under each chapter.

## Limitations

- **Residential connection required** (YouTube blocks datacenter IPs).
- A minority of videos have **no captions** — those need real audio transcription, which this tool does not do.
- Not every video has **chapters**; those fall back to evenly spaced time markers.

## License

MIT — see [LICENSE](LICENSE).
