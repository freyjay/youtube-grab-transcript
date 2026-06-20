#!/usr/bin/env python3
"""
Fetch a YouTube video's existing transcript (captions) as plain text or Markdown.
No Whisper, no GPU, no audio download — just the caption track YouTube already has.

Setup:  pip install youtube-transcript-api      (and optionally: pip install yt-dlp)
Usage:  python get_transcript.py "https://youtube.com/watch?v=..."
        python get_transcript.py "URL" --md                 # readable .md -> ~/Downloads
        python get_transcript.py "URL" --md ~/somewhere/     # choose folder/file
        python get_transcript.py "URL" --md --timestamps     # dense per-line timestamps
        python get_transcript.py VIDEO_ID --lang en,en-US
        python get_transcript.py "URL" --chunk 12000         # only for very long videos
        python get_transcript.py "URL" --proxy http://user:pass@host:port  # cloud/datacenter

The default --md output is organized into the video's CHAPTERS (each with one
timestamp). Videos without chapters get ~5-10 evenly spaced markers instead.
Add --timestamps for a dense, per-caption timestamped file.

Run on a local/residential connection: YouTube blocks datacenter IPs. To run from
a datacenter host, route through a residential proxy with --proxy or YT_PROXY.
"""
import os
import re
import sys
import json
import glob
import shutil
import argparse
import tempfile
import subprocess

_ID = re.compile(r"(?:v=|youtu\.be/|/shorts/|/embed/|/live/)([\w-]{11})")


def video_id(s: str) -> str:
    m = _ID.search(s)
    return m.group(1) if m else s


def _ytdlp_bin():
    """Locate yt-dlp even when PATH is minimal (Finder-launched .app, or pythonw on Windows).
    Checks Python's script dirs first, then common locations, then PATH. Windows-aware."""
    names = ["yt-dlp.exe", "yt-dlp"] if sys.platform.startswith("win") else ["yt-dlp"]
    dirs = []
    try:
        base = getattr(sys, "base_prefix", sys.prefix)
        dirs += [os.path.join(sys.prefix, "Scripts"), os.path.join(sys.prefix, "bin"),
                 os.path.dirname(sys.executable),
                 os.path.join(base, "Scripts"), os.path.join(base, "bin")]
    except Exception:
        pass
    dirs += ["/usr/local/bin", "/opt/homebrew/bin",
             os.path.expanduser(f"~/Library/Python/{sys.version_info.major}.{sys.version_info.minor}/bin")]
    for d in dirs:
        for nm in names:
            p = os.path.join(d, nm)
            if os.path.exists(p):
                return p
    for nm in names:
        w = shutil.which(nm)
        if w:
            return w
    return None


def _via_api(vid, langs, proxy=None):
    from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound
    kwargs = {}
    if proxy:
        try:
            from youtube_transcript_api.proxies import GenericProxyConfig
            kwargs["proxy_config"] = GenericProxyConfig(http_url=proxy, https_url=proxy)
        except Exception:
            pass
    api = YouTubeTranscriptApi(**kwargs)
    try:
        return api.fetch(vid, languages=list(langs)).to_raw_data()
    except NoTranscriptFound:
        return next(iter(api.list(vid))).fetch().to_raw_data()


def _parse_vtt(text):
    segs, start = [], 0.0
    for line in text.splitlines():
        line = line.strip()
        if "-->" in line:
            head = line.split("-->")[0].strip().split(":")
            try:
                nums = [float(p.replace(",", ".")) for p in head]
                start = sum(n * 60 ** i for i, n in enumerate(reversed(nums)))
            except ValueError:
                start = 0.0
            continue
        if not line or line == "WEBVTT" or line.isdigit() or \
                line.startswith(("Kind:", "Language:", "NOTE")):
            continue
        clean = re.sub(r"<[^>]+>", "", line).strip()
        if not clean:
            continue
        if segs:
            prev = segs[-1]["text"]
            if clean == prev or prev.startswith(clean) or prev.endswith(clean):
                continue
            if clean.startswith(prev):
                segs[-1] = {"text": clean, "start": segs[-1]["start"], "duration": 0}
                continue
        segs.append({"text": clean, "start": start, "duration": 0})
    return segs


def _via_ytdlp(vid, lang, proxy=None):
    ytdlp = _ytdlp_bin()
    if not ytdlp:
        return None
    url = f"https://www.youtube.com/watch?v={vid}"
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [ytdlp, "--skip-download", "--write-auto-subs", "--write-subs",
               "--sub-langs", f"{lang}.*,{lang}", "--sub-format", "vtt",
               "-o", os.path.join(tmp, "%(id)s.%(ext)s"), url]
        if proxy:
            cmd[1:1] = ["--proxy", proxy]
        try:
            subprocess.run(cmd, capture_output=True, timeout=120, check=False)
        except (subprocess.SubprocessError, OSError):
            return None
        files = glob.glob(os.path.join(tmp, "*.vtt"))
        if not files:
            return None
        with open(files[0], encoding="utf-8", errors="ignore") as fh:
            return _parse_vtt(fh.read())


def _fmt_time(sec):
    sec = int(sec)
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def render(segments, timestamps):
    if timestamps:
        return "\n".join(f"[{_fmt_time(s.get('start', 0))}] {s['text']}" for s in segments)
    joined = " ".join(s["text"].replace("\n", " ") for s in segments)
    return re.sub(r"\s{2,}", " ", joined).strip()


# ---------- metadata (title, channel, chapters) ----------
def _ssl_ctx():
    """A cert-verifying SSL context using certifi if present (python.org Python often
    has no system CA bundle for raw urllib, which breaks HTTPS)."""
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        try:
            return ssl.create_default_context()
        except Exception:
            return None


def _oembed(vid):
    import urllib.parse
    import urllib.request
    q = urllib.parse.urlencode({"url": f"https://www.youtube.com/watch?v={vid}", "format": "json"})
    try:
        with urllib.request.urlopen("https://www.youtube.com/oembed?" + q,
                                    timeout=10, context=_ssl_ctx()) as r:
            d = json.load(r)
        return d.get("title"), d.get("author_name")
    except Exception:
        return None, None


def fetch_info(vid, proxy=None):
    """Return (title, author, chapters). yt-dlp gives all three; oEmbed backs up title/author."""
    title = author = None
    chapters = []
    ytdlp = _ytdlp_bin()
    if ytdlp:
        cmd = [ytdlp, "--skip-download", "--dump-single-json", "--no-warnings",
               f"https://www.youtube.com/watch?v={vid}"]
        if proxy:
            cmd[1:1] = ["--proxy", proxy]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=60, text=True, check=False)
            if r.returncode == 0 and r.stdout.strip():
                d = json.loads(r.stdout)
                title = d.get("title")
                author = d.get("channel") or d.get("uploader")
                chapters = d.get("chapters") or []
        except Exception:
            pass
    if not title:
        t, a = _oembed(vid)
        title, author = title or t, author or a
    return title, author, chapters


# ---------- markdown bodies ----------
def _paragraphs_timed(segments, max_chars=600):
    paras, cur, cur_start = [], "", None
    for s in segments:
        t = s["text"].replace("\n", " ").strip()
        if not t:
            continue
        if not cur:
            cur_start = s.get("start", 0)
        cur = (cur + " " + t).strip() if cur else t
        if len(cur) >= max_chars:
            paras.append((cur_start, cur))
            cur, cur_start = "", None
    if cur:
        paras.append((cur_start, cur))
    return paras


def _prose(segments):
    return "\n\n".join(text for _, text in _paragraphs_timed(segments))


def _chapter_body(segments, chapters):
    out, n = [], len(chapters)
    for i, ch in enumerate(chapters):
        win_start = 0.0 if i == 0 else float(chapters[i].get("start_time") or 0)
        win_end = (float(chapters[i + 1]["start_time"])
                   if i + 1 < n and chapters[i + 1].get("start_time") is not None
                   else float("inf"))
        chunk = [s for s in segments if win_start <= s.get("start", 0) < win_end]
        if not chunk:
            continue
        shown = float(ch.get("start_time") or 0)
        title = (ch.get("title") or "").strip() or _fmt_time(shown)
        out.append(f"## {title}  ·  {_fmt_time(shown)}")
        out.append("")
        out.append(_prose(chunk))
        out.append("")
    return "\n".join(out).rstrip()


def _anchored_body(segments):
    timed = _paragraphs_timed(segments)
    if not timed:
        return ""
    duration = max((s.get("start", 0) for s in segments), default=timed[-1][0]) or 1
    n = max(5, min(10, round(duration / 240)))
    step = duration / n
    placed, next_at, out = 0, 0.0, []
    for start, text in timed:
        if placed < n and start >= next_at:
            out.append(f"**[{_fmt_time(start)}]**")
            out.append("")
            placed += 1
            next_at = placed * step
        out.append(text)
        out.append("")
    return "\n".join(out).rstrip()


def to_markdown(segments, vid, timestamps, title, author, chapters=None):
    import datetime
    url = f"https://www.youtube.com/watch?v={vid}"
    out = [f"# {title or f'YouTube transcript — {vid}'}", ""]
    meta = [f"**Channel:** {author}"] if author else []
    meta.append(f"**Source:** {url}")
    meta.append(f"**Fetched:** {datetime.date.today().isoformat()}")
    out.append("  \n".join(meta))
    out += ["", "---", ""]
    if timestamps:
        out.append("\n".join(f"`[{_fmt_time(s.get('start', 0))}]` {s['text']}" for s in segments))
    elif chapters:
        out.append(_chapter_body(segments, chapters))
    else:
        out.append(_anchored_body(segments))
    out.append("")
    return "\n".join(out)


def _safe_filename(s, maxlen=80):
    s = re.sub(r"[^\w\s-]", "", s or "").strip()
    s = re.sub(r"\s+", "-", s)
    return s[:maxlen].rstrip("-") or "transcript"


def diagnose(err, lib_missing):
    try:
        from youtube_transcript_api import TranscriptsDisabled, RequestBlocked
    except Exception:
        TranscriptsDisabled = RequestBlocked = ()
    if err and RequestBlocked and isinstance(err, RequestBlocked):
        return ("YouTube is blocking requests from this IP (and yt-dlp couldn't get through "
                "either) — almost always a cloud/datacenter IP. Run from a local/residential "
                "connection, or pass a residential proxy via --proxy / the YT_PROXY env var.")
    if err and TranscriptsDisabled and isinstance(err, TranscriptsDisabled):
        return ("captions are disabled for this video, so there may be no transcript. "
                "Audio transcription would be needed instead.")
    if lib_missing:
        return ("youtube-transcript-api isn't installed. Run: pip install youtube-transcript-api "
                "(optional fallback: pip install yt-dlp).")
    extra = f" ({type(err).__name__})" if err else ""
    return (f"no transcript available{extra}. Try: pip install -U youtube-transcript-api yt-dlp, "
            "or the video may simply have no captions.")


def main():
    p = argparse.ArgumentParser(description="Grab a YouTube transcript as text or Markdown.")
    p.add_argument("url", help="YouTube URL or 11-char video ID")
    p.add_argument("--lang", default="en", help="preferred caption language(s), comma-separated")
    p.add_argument("--timestamps", action="store_true",
                   help="dense per-caption timestamps (default --md uses chapters instead)")
    p.add_argument("--md", nargs="?", const="__DOWNLOADS__", default=None,
                   help="save Markdown instead of printing; optional path (default ~/Downloads/)")
    p.add_argument("--chunk", type=int, default=0, help="split printed output into N-char chunks")
    p.add_argument("--proxy", default=None,
                   help="residential proxy URL for cloud/datacenter hosts (or YT_PROXY env var)")
    args = p.parse_args()

    vid = video_id(args.url)
    langs = [x.strip() for x in args.lang.split(",") if x.strip()] or ["en"]
    proxy = args.proxy or os.environ.get("YT_PROXY") or os.environ.get("HTTPS_PROXY") \
        or os.environ.get("https_proxy")

    err, lib_missing, segments = None, False, None
    try:
        segments = _via_api(vid, langs, proxy)
    except ImportError:
        lib_missing = True
    except Exception as e:
        err = e
    if not segments:
        segments = _via_ytdlp(vid, langs[0], proxy)
    if not segments:
        sys.stderr.write("Could not fetch transcript: " + diagnose(err, lib_missing) + "\n")
        sys.exit(1)

    if args.md is not None:
        title, author, chapters = fetch_info(vid, proxy)
        md = to_markdown(segments, vid, args.timestamps, title, author, chapters)
        name = (_safe_filename(title) if title else f"youtube-transcript-{vid}") + ".md"
        if args.md == "__DOWNLOADS__":
            dest = os.path.expanduser(os.path.join("~/Downloads", name))
        else:
            dest = os.path.expanduser(args.md)
            if dest.endswith(os.sep) or os.path.isdir(dest):
                dest = os.path.join(dest, name)
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        with open(dest, "w", encoding="utf-8") as fh:
            fh.write(md)
        ch_note = f" ({len(chapters)} chapters)" if chapters else " (no chapters; spaced markers)"
        print(f"Saved transcript to: {dest}{ch_note}")
        return

    output = render(segments, args.timestamps)
    if args.chunk and len(output) > args.chunk:
        for i in range(0, len(output), args.chunk):
            print(f"\n--- chunk {i // args.chunk + 1} ---\n{output[i:i + args.chunk]}")
    else:
        print(output)


if __name__ == "__main__":
    main()
