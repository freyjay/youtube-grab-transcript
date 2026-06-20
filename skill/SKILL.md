---
name: youtube-transcript
description: Fetch a YouTube video's existing transcript (captions) as text or Markdown, so Claude can read, summarize, quote, or answer questions about a video — no Whisper, GPU, or audio transcription involved. Use this whenever someone shares a YouTube link or 11-character video ID and wants the video's content, with phrasings like what does this video cover, summarize this talk, pull the transcript, what did they say about X, tldr of this youtube video, or save the transcript. When they want a file, run the script with --md, which writes a chaptered Markdown file (title, channel, one timestamp per chapter) to the Downloads folder. Prefer it over audio transcription whenever a video already has captions (about 99 percent do). It must run on a local or residential connection, not a cloud sandbox, since YouTube blocks datacenter IPs; from a datacenter host pass a residential proxy via --proxy.
---

# YouTube Transcript

Grab the transcript YouTube already generated for a video and bring it into the
conversation, or save it as a clean Markdown file. This is the fast, lightweight
path to "what is this video about" — no model, no GPU, no audio download. Roughly
99% of YouTube videos already carry captions (creator-uploaded or auto-generated),
so reach for this first and only fall back to audio transcription when a video
genuinely has no captions.

## The one constraint that matters

YouTube blocks requests from datacenter / cloud IP ranges. From a home or office
connection the fetch just works; from a cloud sandbox it typically fails or comes
back empty (sometimes silently). So run the script in a **local** execution
environment (the user's own machine), not a cloud sandbox. If a fetch returns
nothing or an "IP blocked" error, this is almost always the cause.

To run from a cloud/datacenter host anyway, route through a **residential proxy**
with `--proxy http://user:pass@host:port` or the `YT_PROXY` / `HTTPS_PROXY`
environment variable. The proxy applies to both the primary path and the yt-dlp
fallback. A residential/rotating proxy service is required; free or datacenter
proxies are blocked the same way. On a local/residential machine no proxy is needed.

## How to use it

The bundled script does the whole job. The script path is relative to this
skill's folder. Two modes:

**Print to screen** (for reading or summarizing in the conversation):

```bash
python scripts/get_transcript.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

It prints the transcript as clean, continuous text. Capture that and do whatever
the user asked — summarize, pull key points, answer a question, find a quote.
Don't dump the raw transcript back to the user unless they explicitly ask for the
full text; usually they want the *content*, not the wall of captions.

**Save as Markdown** (when the user wants a file, a `.md`, or to "save" it):

```bash
python scripts/get_transcript.py "URL" --md
```

This writes a readable, **chaptered** Markdown file to `~/Downloads/` named after
the video title. The file has a header (title, channel, source URL, date), then
the transcript organized into the video's own chapters, each as a `##` section
with a single timestamp — readable prose paragraphs under each. It prints only the
saved path, not the transcript. Title, channel, and chapters are fetched via
yt-dlp; if a video has no chapters, the body instead gets about 5-10 evenly spaced
`[mm:ss]` markers scaled to its length.

Flags:
- `--md [PATH]` — save Markdown. With no path it goes to `~/Downloads/`; pass a
  folder or filename to choose the location.
- `--timestamps` — dense, per-caption timestamps. On its own it prefixes each
  printed line with `[mm:ss]`; combined with `--md` it produces a densely
  timestamped file instead of the chaptered one. Use only when the user wants
  fine-grained, line-by-line timing.
- `--lang en,en-US` — preferred caption language(s), comma-separated (default
  `en`). Falls back to any available track if none match.
- `--chunk 12000` — split *printed* output into N-character chunks. Rarely needed;
  a full transcript fits in context whole.
- `--proxy URL` — residential proxy for datacenter hosts (see above).

## If the script can't get captions

The script prints a specific reason to stderr. Recognize these:

1. **IP blocked** — a cloud/datacenter IP. The script already tried yt-dlp; if you
   still see this, both routes were blocked. Re-run from a local/residential
   connection, or supply a residential `--proxy`. This is the common failure.
2. **Captions disabled / none available** — a minority of videos truly have no
   caption track. Only then does audio transcription (e.g. a Whisper-based tool)
   become necessary. Tell the user rather than silently failing.
3. **Library out of date** — the message suggests `pip install -U
   youtube-transcript-api yt-dlp`. Update and retry.

## Dependencies

```bash
pip install youtube-transcript-api      # required
pip install yt-dlp                       # recommended (title, channel, chapters; fetch fallback)
```
