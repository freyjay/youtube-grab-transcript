#!/usr/bin/env python3
"""
YouTube Transcript — tiny cross-platform desktop dashboard (macOS / Windows / Linux).
Paste a YouTube URL, then:
  • Save transcript to Downloads  -> chaptered Markdown (.md) in ~/Downloads
  • Copy to clipboard             -> the same chaptered Markdown, ready to paste in a chat
Reuses the get_transcript.py engine that sits next to this file.
"""
import os
import sys
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox

# --- locate + import the transcript engine (get_transcript.py); never hard-crash on failure ---
gt = None
ENGINE_ERROR = None
try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
    for _cand in (_HERE, os.path.expanduser("~/.claude/skills/youtube-transcript/scripts")):
        if os.path.exists(os.path.join(_cand, "get_transcript.py")):
            sys.path.insert(0, _cand)
            break
    import get_transcript as gt  # noqa: E402
except Exception as _e:  # noqa: BLE001
    ENGINE_ERROR = f"Couldn't load the transcript engine: {_e}"

IS_WIN = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"


def _proxy():
    return os.environ.get("YT_PROXY") or os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")


def set_clipboard(root, text):
    """Cross-platform clipboard copy. Returns True on success."""
    try:
        if IS_MAC:
            subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)
            return True
        if not IS_WIN:  # linux: try xclip / xsel
            for cmd in (["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]):
                try:
                    subprocess.run(cmd, input=text.encode("utf-8"), check=True)
                    return True
                except Exception:
                    continue
    except Exception:
        pass
    # Windows (Tk clipboard persists after exit here) and universal fallback
    try:
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()
        return True
    except Exception:
        return False


def reveal(path):
    """Open the OS file manager with the saved file selected/visible."""
    try:
        if IS_MAC:
            subprocess.run(["open", "-R", path], check=False)
        elif IS_WIN:
            subprocess.run(f'explorer /select,"{os.path.normpath(path)}"', shell=True, check=False)
        else:
            subprocess.run(["xdg-open", os.path.dirname(path) or "."], check=False)
    except Exception:
        pass


def fetch_segments(url):
    """Return (video_id, segments) or raise RuntimeError with a friendly message."""
    vid = gt.video_id(url)
    proxy, err, segs = _proxy(), None, None
    try:
        segs = gt._via_api(vid, ["en"], proxy)
    except ImportError:
        raise RuntimeError("youtube-transcript-api isn't installed.\n"
                           "Open a terminal and run:  pip install youtube-transcript-api yt-dlp")
    except Exception as e:
        err = e
    if not segs:
        segs = gt._via_ytdlp(vid, "en", proxy)
    if not segs:
        raise RuntimeError(gt.diagnose(err, False))
    return vid, segs


class App:
    PAD = 16

    def __init__(self, root):
        self.root = root
        self._q = queue.Queue()
        root.title("YouTube Transcript")
        root.geometry("560x300")
        root.minsize(520, 280)
        try:
            root.tk.call("tk", "scaling", 1.4)
        except Exception:
            pass

        wrap = ttk.Frame(root, padding=self.PAD)
        wrap.pack(fill="both", expand=True)

        ttk.Label(wrap, text="YouTube Transcript",
                  font=("Helvetica", 18, "bold")).pack(anchor="w")
        ttk.Label(wrap, text="Paste a YouTube link (or video ID), then choose an action.",
                  foreground="#666").pack(anchor="w", pady=(2, 14))

        self.var = tk.StringVar()
        self.entry = ttk.Entry(wrap, textvariable=self.var, font=("Helvetica", 13))
        self.entry.pack(fill="x")
        self.entry.focus()
        self.entry.bind("<Return>", lambda e: self.run("save"))

        btns = ttk.Frame(wrap)
        btns.pack(fill="x", pady=14)
        self.save_btn = ttk.Button(btns, text="⬇  Save transcript to Downloads",
                                   command=lambda: self.run("save"))
        self.save_btn.pack(side="left", expand=True, fill="x", padx=(0, 6))
        self.copy_btn = ttk.Button(btns, text="⧉  Copy to clipboard",
                                   command=lambda: self.run("copy"))
        self.copy_btn.pack(side="left", expand=True, fill="x", padx=(6, 0))

        self.status = ttk.Label(wrap, text="Ready.", wraplength=520, foreground="#444",
                                justify="left")
        self.status.pack(anchor="w", fill="x", pady=(6, 0))
        wrap.bind("<Configure>", lambda e: self.status.config(wraplength=max(360, e.width - 8)))

        root.bind("<Escape>", lambda e: root.destroy())
        root.bind("<Command-w>", lambda e: root.destroy())
        root.bind("<Control-w>", lambda e: root.destroy())

        if ENGINE_ERROR:
            self.set_status(ENGINE_ERROR + "\nReinstall to rebuild the app.", "#b00")
            self.save_btn.config(state="disabled")
            self.copy_btn.config(state="disabled")

        self._poll()  # start the main-thread queue poller (thread-safe UI updates)

    # ---- thread-safe plumbing ----
    def _poll(self):
        try:
            while True:
                fn, args = self._q.get_nowait()
                fn(*args)
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    def _post(self, fn, *args):
        self._q.put((fn, args))

    # ---- ui helpers ----
    def set_status(self, text, color="#444"):
        self.status.config(text=text, foreground=color)

    def set_busy(self, busy):
        state = "disabled" if busy else "normal"
        self.save_btn.config(state=state)
        self.copy_btn.config(state=state)
        try:
            self.root.config(cursor="watch" if busy else "")
        except Exception:
            pass

    # ---- actions ----
    def run(self, action):
        if gt is None:
            self.set_status(ENGINE_ERROR or "Transcript engine unavailable.", "#b00")
            return
        url = self.var.get().strip()
        if not url:
            self.set_status("Paste a YouTube URL first.", "#b00")
            return
        self.set_busy(True)
        self.set_status("Fetching transcript… (a few seconds)")
        threading.Thread(target=self._work, args=(action, url), daemon=True).start()

    def _work(self, action, url):
        # Runs OFF the main thread: must not touch Tk here — only post results back.
        try:
            vid, segs = fetch_segments(url)
            title, author, chapters = gt.fetch_info(vid, _proxy())
            md = gt.to_markdown(segs, vid, False, title, author, chapters)
            if action == "save":
                name = (gt._safe_filename(title) if title else f"youtube-transcript-{vid}") + ".md"
                dest = os.path.expanduser(os.path.join("~", "Downloads", name))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, "w", encoding="utf-8") as fh:
                    fh.write(md)
                result = ("save", dest, len(chapters))
            else:
                set_clipboard(self.root, md)
                result = ("copy", md, len(chapters))
        except Exception as e:  # noqa: BLE001
            result = ("error", str(e), 0)
        self._post(self._done, result)

    def _done(self, result):
        self.set_busy(False)
        kind, payload, n = result
        if kind == "save":
            chap = f"{n} chapters" if n else "spaced time markers"
            self.set_status(f"✅ Saved ({chap}):\n{payload}", "#127a2e")
            reveal(payload)
        elif kind == "copy":
            chap = f"{n} chapters" if n else "spaced markers"
            words = len(payload.split())
            self.set_status(f"✅ Copied to clipboard — {chap}, {words:,} words. Paste it into your chat.",
                            "#127a2e")
        else:
            self.set_status(f"⚠️  {payload}", "#b00")


def main():
    try:
        root = tk.Tk()
    except Exception as e:
        sys.stderr.write(f"Fatal: could not start the window: {e}\n")
        sys.exit(1)
    try:
        App(root)
        root.mainloop()
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(f"Fatal: {e}\n")
        try:
            messagebox.showerror("YouTube Transcript", f"Something went wrong:\n\n{e}")
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
