# YT Downloader by Dr. Mkr
# Unified YouTube Downloader (Audio + Video) — GUI + Multi-URL + Green Progress + Toast + Modern UI
#
# Requirements:
#   pip install yt-dlp
# Optional (recommended for conversions/merging):
#   Install FFmpeg and add to PATH: https://ffmpeg.org/download.html
#
# Highlights:
# - Mode: Audio (MP3/M4A) or Video (MP4) with resolution selector
# - Multi-URL input + Load from .txt
# - Base folder with auto subfolders: /Audio or /Video
# - GREEN progress bar, per-item + overall queue progress
# - Success toast (auto-close in 3s) with "Open Folder" button
# - Auto-clear log after each success
# - Colorful modern UI (custom ttk theme tweaks)
# - Extras: Paste from clipboard, Clear URLs, Clear Log, Copy Errors, Open Base Folder
# - Optional: Save thumbnails; Retry/Timeout; Update yt-dlp button
#
# NOTE: EXE packaging intentionally skipped for now.

import os
import sys
import threading
import queue
import time
import platform
import subprocess
from tkinter import (
    Tk, Text, Button, Label, Entry, END, filedialog, StringVar, Scrollbar, RIGHT, Y, BOTH,
    DISABLED, NORMAL, Toplevel
)
from tkinter import ttk

# --- Auto-detect local FFmpeg (for setup.bat portability) ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOCAL_FFMPEG = os.path.join(BASE_DIR, "tools", "ffmpeg")

if os.path.isdir(LOCAL_FFMPEG):
    os.environ["PATH"] = LOCAL_FFMPEG + os.pathsep + os.environ.get("PATH", "")


APP_TITLE = "YT Downloader by Dr. Mkr"
DEFAULT_BASE_DIR = os.path.join(os.getcwd(), "YouTube_Downloads")

# --- Check for required library ---
try:
    import yt_dlp
except ImportError:
    import tkinter.messagebox as mbox
    mbox.showerror(
        "Missing dependency",
        "The 'yt-dlp' library is not installed.\n\nInstall it with:\n\n    pip install yt-dlp"
    )
    sys.exit(1)


def open_folder(path: str):
    if not os.path.isdir(path):
        return
    if platform.system() == "Windows":
        os.startfile(path)  # type: ignore
    elif platform.system() == "Darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


class YTDownloaderGUI:
    def __init__(self, root):
        self.root = root
        root.title(APP_TITLE)
        root.geometry("980x720")
        root.minsize(900, 640)

        # --- ttk styling (colorful, modern) ---
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        # Color palette
        self.COLOR_BG = "#0f172a"       # slate-900
        self.COLOR_PANEL = "#111827"    # gray-900
        self.COLOR_ACCENT = "#7c3aed"   # violet-600
        self.COLOR_ACCENT_2 = "#06b6d4" # cyan-500
        self.COLOR_TEXT = "#e5e7eb"     # gray-200
        self.COLOR_MUTED = "#9ca3af"    # gray-400
        self.COLOR_GREEN = "#22c55e"    # green-500
        self.COLOR_RED = "#ef4444"      # red-500
        self.COLOR_YELLOW = "#f59e0b"   # amber-500

        # Root background
        root.configure(bg=self.COLOR_BG)

        # ttk base
        style.configure("TLabel", foreground=self.COLOR_TEXT, background=self.COLOR_BG, font=("Segoe UI", 10))
        style.configure("Header.TLabel", foreground=self.COLOR_TEXT, background=self.COLOR_BG, font=("Segoe UI Semibold", 12))
        style.configure("Muted.TLabel", foreground=self.COLOR_MUTED, background=self.COLOR_BG, font=("Segoe UI", 9))

        style.configure("TButton", padding=8, font=("Segoe UI", 10))
        style.map("TButton", background=[("active", self.COLOR_ACCENT_2)])
        style.configure("Accent.TButton", foreground="#ffffff", background=self.COLOR_ACCENT)
        style.map("Accent.TButton", background=[("active", self.COLOR_ACCENT_2)])

        # Panel frame style
        style.configure("Panel.TFrame", background=self.COLOR_PANEL)

        # Progressbar styles
        style.configure("Green.Horizontal.TProgressbar",
                        troughcolor="#1f2937", background=self.COLOR_GREEN, thickness=16)
        style.configure("Cyan.Horizontal.TProgressbar",
                        troughcolor="#1f2937", background=self.COLOR_ACCENT_2, thickness=10)

        # --- State ---
        self.base_dir = StringVar(value=DEFAULT_BASE_DIR)
        self.mode = StringVar(value="Audio (MP3)")   # Audio (MP3), Audio (M4A), Video (MP4)
        self.mp3_quality = StringVar(value="192")    # kbps
        self.video_res = StringVar(value="Best")     # Best/2160p/1440p/1080p/720p/480p
        self.save_thumbs = StringVar(value="No")     # Yes/No
        self.retry_count = StringVar(value="2")
        self.timeout_sec = StringVar(value="30")
        self._stop_flag = False

        # For collecting error messages
        self.error_buffer = []

        # --- Header banner ---
        banner = ttk.Frame(root, style="Panel.TFrame")
        banner.pack(fill="x", padx=0, pady=0)
        ttk.Label(banner, text="YT Downloader by Dr. Mkr", style="Header.TLabel",
                  font=("Segoe UI Semibold", 16)).pack(side="left", padx=16, pady=10)
        ttk.Label(banner, text="Fast • Clean • Powerful", style="Muted.TLabel").pack(side="left", padx=(8, 0))
        ttk.Button(banner, text="Open Base Folder", command=lambda: open_folder(self.base_dir.get()),
                   style="Accent.TButton").pack(side="right", padx=12, pady=8)

        # --- URLs panel ---
        urls_panel = ttk.Frame(root, style="Panel.TFrame")
        urls_panel.pack(fill="x", padx=12, pady=(12, 8))
        ttk.Label(urls_panel, text="Paste one or more YouTube links (one per line):", style="Header.TLabel")\
            .pack(anchor="w", padx=12, pady=(10, 6))
        self.url_text = Text(urls_panel, height=8, wrap="word", font=("Consolas", 10),
                             bg="#0b1220", fg=self.COLOR_TEXT, insertbackground=self.COLOR_TEXT, relief="flat")
        self.url_text.pack(fill=BOTH, expand=True, padx=12, pady=(0, 12))

        urls_btns = ttk.Frame(urls_panel, style="Panel.TFrame")
        urls_btns.pack(fill="x", padx=12, pady=(0, 12))
        ttk.Button(urls_btns, text="Load from .txt", command=self.load_urls_file).pack(side="left")
        ttk.Button(urls_btns, text="Paste Clipboard", command=self.paste_clipboard).pack(side="left", padx=(8, 0))
        ttk.Button(urls_btns, text="Clear URLs", command=lambda: self.url_text.delete("1.0", END)).pack(side="left", padx=(8, 0))

        # --- Controls panel ---
        controls = ttk.Frame(root, style="Panel.TFrame")
        controls.pack(fill="x", padx=12, pady=(0, 8))

        # Base folder row
        row_folder = ttk.Frame(controls, style="Panel.TFrame")
        row_folder.pack(fill="x", padx=12, pady=(12, 8))
        ttk.Button(row_folder, text="Choose Base Folder", command=self.choose_base_dir).pack(side="left")
        ttk.Label(row_folder, textvariable=self.base_dir, style="Muted.TLabel").pack(side="left", padx=(10, 0))

        # Mode row
        row_mode = ttk.Frame(controls, style="Panel.TFrame")
        row_mode.pack(fill="x", padx=12, pady=(0, 8))
        ttk.Label(row_mode, text="Mode:").pack(side="left", padx=(0, 6))
        self.mode_combo = ttk.Combobox(row_mode, textvariable=self.mode, state="readonly",
                                       values=["Audio (MP3)", "Audio (M4A)", "Video (MP4)"], width=16)
        self.mode_combo.pack(side="left")
        self.mode_combo.bind("<<ComboboxSelected>>", self._on_mode_change)

        self.mp3_quality_label = ttk.Label(row_mode, text="MP3 kbps:")
        self.mp3_quality_entry = ttk.Entry(row_mode, textvariable=self.mp3_quality, width=6)

        ttk.Label(row_mode, text="Video Resolution:").pack(side="left", padx=(16, 6))
        self.res_combo = ttk.Combobox(row_mode, textvariable=self.video_res, state="readonly",
                                      values=["Best", "2160p", "1440p", "1080p", "720p", "480p"], width=8)
        self.res_combo.pack(side="left")

        ttk.Label(row_mode, text="Save Thumbnails:").pack(side="left", padx=(16, 6))
        self.thumb_combo = ttk.Combobox(row_mode, textvariable=self.save_thumbs, state="readonly",
                                        values=["No", "Yes"], width=6)
        self.thumb_combo.pack(side="left")

        # Network row
        row_net = ttk.Frame(controls, style="Panel.TFrame")
        row_net.pack(fill="x", padx=12, pady=(0, 8))
        ttk.Label(row_net, text="Retries:").pack(side="left", padx=(0, 6))
        ttk.Entry(row_net, textvariable=self.retry_count, width=4).pack(side="left")
        ttk.Label(row_net, text="Timeout (s):").pack(side="left", padx=(16, 6))
        ttk.Entry(row_net, textvariable=self.timeout_sec, width=6).pack(side="left")
        ttk.Button(row_net, text="Update yt-dlp", command=self.update_ytdlp).pack(side="left", padx=(16, 0))

        # Progress section (overall + per item)
        prog_panel = ttk.Frame(root, style="Panel.TFrame")
        prog_panel.pack(fill="x", padx=12, pady=(8, 8))
        ttk.Label(prog_panel, text="Queue Progress", style="Header.TLabel").pack(anchor="w", padx=12, pady=(10, 6))
        self.queue_progress = ttk.Progressbar(prog_panel, orient="horizontal", mode="determinate",
                                              maximum=100, style="Cyan.Horizontal.TProgressbar")
        self.queue_progress.pack(fill="x", padx=12)
        self.queue_label = ttk.Label(prog_panel, text="0/0 completed")
        self.queue_label.pack(anchor="w", padx=12, pady=(4, 8))

        ttk.Label(prog_panel, text="Current Item", style="Header.TLabel").pack(anchor="w", padx=12)
        self.progress = ttk.Progressbar(prog_panel, orient="horizontal", mode="determinate",
                                        maximum=100, style="Green.Horizontal.TProgressbar")
        self.progress.pack(fill="x", padx=12, pady=(4, 2))
        self.progress_label = ttk.Label(prog_panel, text="Idle")
        self.progress_label.pack(anchor="w", padx=12, pady=(0, 8))

        # Actions row
        actions = ttk.Frame(root, style="Panel.TFrame")
        actions.pack(fill="x", padx=12, pady=(6, 8))
        self.btn_download = ttk.Button(actions, text="Start Download", command=self.start_downloads, style="Accent.TButton")
        self.btn_download.pack(side="left", padx=(12, 0), pady=8)
        self.btn_stop = ttk.Button(actions, text="Stop", command=self.stop_downloads, state=DISABLED)
        self.btn_stop.pack(side="left", padx=(8, 0), pady=8)
        ttk.Button(actions, text="Clear Log", command=self.clear_log).pack(side="left", padx=(8, 0), pady=8)
        ttk.Button(actions, text="Copy Errors", command=self.copy_errors).pack(side="left", padx=(8, 0), pady=8)

        # Log area
        log_panel = ttk.Frame(root, style="Panel.TFrame")
        log_panel.pack(fill=BOTH, expand=True, padx=12, pady=(0, 12))
        ttk.Label(log_panel, text="Log", style="Header.TLabel").pack(anchor="w", padx=12, pady=(10, 6))
        self.log = Text(log_panel, height=12, wrap="word", state=DISABLED, font=("Consolas", 10),
                        bg="#0b1220", fg=self.COLOR_TEXT, insertbackground=self.COLOR_TEXT, relief="flat")
        scroll = Scrollbar(log_panel, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side="left", fill=BOTH, expand=True, padx=(12, 0), pady=(0, 12))
        scroll.pack(side=RIGHT, fill=Y)

        # Ensure base dir exists
        os.makedirs(self.base_dir.get(), exist_ok=True)

        # Thread queue for UI updates
        self.msg_queue = queue.Queue()
        self.root.after(80, self._drain_queue)

        # Initialize mode-dependent fields
        self._toggle_mp3_quality_fields()

    # ---------- UI helpers ----------
    def paste_clipboard(self):
        try:
            text = self.root.clipboard_get()
        except Exception:
            text = ""
        if not text:
            return
        existing = self.url_text.get("1.0", END).strip()
        combined = (existing + "\n" + text).strip() if existing else text
        self.url_text.delete("1.0", END)
        self.url_text.insert("1.0", combined)

    def clear_log(self):
        self.log.config(state=NORMAL)
        self.log.delete("1.0", END)
        self.log.config(state=DISABLED)

    def copy_errors(self):
        if not self.error_buffer:
            self.toast("No errors to copy.", self.base_dir.get())
            return
        data = "\n".join(self.error_buffer)
        self.root.clipboard_clear()
        self.root.clipboard_append(data)
        self.toast("Errors copied to clipboard.", self.base_dir.get())

    def _on_mode_change(self, _evt=None):
        self._toggle_mp3_quality_fields()

    def _toggle_mp3_quality_fields(self):
        parent = self.mode_combo.master
        if self.mode.get() == "Audio (MP3)":
            self.mp3_quality_label.pack(in_=parent, side="left", padx=(16, 6))
            self.mp3_quality_entry.pack(in_=parent, side="left")
        else:
            self.mp3_quality_label.pack_forget()
            self.mp3_quality_entry.pack_forget()

    def log_write(self, text):
        self.log.config(state=NORMAL)
        self.log.insert(END, text + "\n")
        self.log.see(END)
        self.log.config(state=DISABLED)

    def choose_base_dir(self):
        path = filedialog.askdirectory(initialdir=self.base_dir.get(), title="Choose base folder")
        if path:
            self.base_dir.set(path)
            os.makedirs(path, exist_ok=True)

    def load_urls_file(self):
        path = filedialog.askopenfilename(
            title="Select .txt file with URLs (one per line)",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                lines = [ln.strip() for ln in f.readlines()]
        except Exception as e:
            self.log_write(f"❌ Could not read file: {e}")
            return
        existing = self.url_text.get("1.0", END).strip()
        to_add = "\n".join([ln for ln in lines if ln and not ln.startswith("#")])
        combined = (existing + "\n" + to_add).strip() if existing else to_add
        self.url_text.delete("1.0", END)
        self.url_text.insert("1.0", combined)
        self.log_write(f"📄 Loaded {len([x for x in lines if x and not x.startswith('#')])} URL(s) from file.")

    def stop_downloads(self):
        self._stop_flag = True
        self.log_write("🛑 Stop requested… current item will finish, then stop.")
        self.progress_label.config(text="Stopping after current item…")

    def set_busy(self, busy: bool):
        if busy:
            self.btn_download.config(state=DISABLED)
            self.btn_stop.config(state=NORMAL)
        else:
            self.btn_download.config(state=NORMAL)
            self.btn_stop.config(state=DISABLED)

    # ---------- Toast (success message with Open Folder) ----------
    def toast(self, message: str, folder_to_open: str):
        # Small auto-closing popup with Close + Open Folder
        top = Toplevel(self.root)
        top.overrideredirect(True)
        top.configure(bg="#0b1220")
        top.attributes("-topmost", True)
        # position near bottom-right of main window
        self.root.update_idletasks()
        x = self.root.winfo_x() + self.root.winfo_width() - 380
        y = self.root.winfo_y() + self.root.winfo_height() - 140
        top.geometry(f"360x100+{x}+{y}")

        frm = ttk.Frame(top, style="Panel.TFrame")
        frm.pack(fill="both", expand=True)

        lbl = ttk.Label(frm, text=message, style="Header.TLabel")
        lbl.pack(anchor="w", padx=12, pady=(12, 4))

        btns = ttk.Frame(frm, style="Panel.TFrame")
        btns.pack(fill="x", padx=12, pady=(4, 10))
        ttk.Button(btns, text="Open Folder", command=lambda: open_folder(folder_to_open)).pack(side="left")
        ttk.Button(btns, text="Close", command=top.destroy).pack(side="left", padx=(8, 0))

        # Auto-close in 3 seconds
        top.after(5000, lambda: top.destroy())


    # ---------- yt-dlp update ----------
    def update_ytdlp(self):
        self.log_write("🔄 Updating yt-dlp…")
        try:
            cmd = [sys.executable, "-m", "pip", "install", "-U", "yt-dlp"]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            self.log_write("✅ yt-dlp updated (restart app if necessary).")
            self.toast("yt-dlp updated.", self.base_dir.get())
        except Exception as e:
            self.log_write(f"❌ Update failed: {e}")

    # ---------- Download flow ----------
    def start_downloads(self):
        urls_raw = self.url_text.get("1.0", END).strip()
        urls = [u.strip() for u in urls_raw.splitlines() if u.strip()]
        if not urls:
            self.log_write("⚠️ Please paste at least one valid URL.")
            return

        if self.mode.get() == "Audio (MP3)":
            q = self.mp3_quality.get().strip()
            if not q.isdigit():
                self.log_write("⚠️ MP3 quality must be a number like 128, 192, 256, 320.")
                return

        # Reset state
        self._stop_flag = False
        self.set_busy(True)
        self.progress["value"] = 0
        self.queue_progress["value"] = 0
        self.queue_label.config(text=f"0/{len(urls)} completed")
        self.progress_label.config(text="Starting…")
        self.error_buffer.clear()

        worker = threading.Thread(target=self._download_worker, args=(urls,), daemon=True)
        worker.start()

    def _download_worker(self, urls):
        mode = self.mode.get()
        is_audio = mode.startswith("Audio")
        codec = "mp3" if mode == "Audio (MP3)" else ("m4a" if mode == "Audio (M4A)" else None)
        quality = self.mp3_quality.get().strip() if codec == "mp3" else None
        resolution = self.video_res.get()
        save_thumbs = (self.save_thumbs.get() == "Yes")

        target_dir = os.path.join(self.base_dir.get(), "Audio" if is_audio else "Video")
        os.makedirs(target_dir, exist_ok=True)

        # Network config
        try:
            retries = int(self.retry_count.get())
        except:
            retries = 2
        try:
            timeout = int(self.timeout_sec.get())
        except:
            timeout = 30

        successes = 0
        total = len(urls)

        for idx, url in enumerate(urls, start=1):
            if self._stop_flag:
                self._put(f"⏹️ Stopped. Skipping remaining {total - (idx - 1)} URL(s).")
                break

            # Clear log at the beginning of each item (fresh view)
            self._put(("CLEAR_LOG", None))

            self._put(f"({idx}/{total}) Preparing: {url}")
            self._put(("SET_STATUS", f"({idx}/{total}) Analyzing URL…"))
            self._put(("SET_PROGRESS", 0.0))

            # Build video format for resolution cap
            video_format = "bestvideo[ext=mp4]"
            if resolution != "Best":
                # extract number like 1080 from "1080p"
                try:
                    cap = int(resolution.replace("p", ""))
                    video_format = f"bestvideo[height<={cap}][ext=mp4]"
                except:
                    pass

            # yt-dlp options
            ydl_opts = {
                "outtmpl": os.path.join(target_dir, "%(title)s.%(ext)s"),
                "noplaylist": True,
                "quiet": True,
                "no_warnings": True,
                "progress_hooks": [self._progress_hook_factory(idx, total, url)],
                "retries": retries,
                "socket_timeout": timeout,
                # allow embed thumbnail saving separately (we'll just download thumbs as files if requested)
                "writethumbnail": save_thumbs,
                "skip_download": False,
            }

            if is_audio:
                ydl_opts["format"] = "bestaudio/best"
                pp = []
                if codec == "mp3":
                    pp.append({
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": quality,
                    })
                elif codec == "m4a":
                    pp.append({
                        "key": "FFmpegAudioConvertor",
                        "preferedformat": "m4a"
                    })
                ydl_opts["postprocessors"] = pp
            else:
                # Video (MP4) with resolution cap
                ydl_opts.update({
                    "format": f"{video_format}+bestaudio[ext=m4a]/best[ext=mp4]/best",
                    "merge_output_format": "mp4",
                })

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])

                successes += 1
                self._put(f"✅ Completed: {url}")

                # Update queue progress
                q_percent = (successes / total) * 100.0
                self._put(("SET_QUEUE_PROGRESS", q_percent))
                self._put(("SET_QUEUE_LABEL", f"{successes}/{total} completed"))

                # Success toast + open folder option
                self._put(("TOAST", target_dir))

                # Auto-clear log after success (as requested)
                self._put(("CLEAR_LOG", None))

            except Exception as e:
                msg = f"❌ Failed: {url}\n   → {e}"
                self.error_buffer.append(msg)
                self._put(msg)

            time.sleep(0.05)

        self._put(f"🏁 Finished. {successes}/{total} succeeded.")
        self._put(("SET_STATUS", "Idle"))
        self._put(("DONE", None))

    # ---------- Progress hook / messaging ----------
    def _progress_hook_factory(self, idx, total, url):
        def hook(d):
            status = d.get("status")
            if status == "downloading":
                downloaded = d.get("downloaded_bytes") or 0
                total_bytes = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                percent = 0.0
                if total_bytes:
                    percent = (downloaded / total_bytes) * 100.0
                sp = (d.get("_speed_str") or "").strip()
                eta = (d.get("_eta_str") or "").strip()
                line = f"   ↳ ({idx}/{total}) {url} [{percent:5.1f}% | {sp} | ETA {eta}]"
                self._put(("SET_PROGRESS", percent))
                self._put(("SET_STATUS", f"({idx}/{total}) Downloading… {percent:0.1f}%"))
                self._put(line)
            elif status == "finished":
                self._put(("SET_PROGRESS", 100.0))
                self._put(("SET_STATUS", f"({idx}/{total}) Download complete, processing…"))
                self._put("   ↳ Download complete, processing/merging…")
            elif status == "error":
                self._put(("SET_STATUS", f"({idx}/{total}) Error."))
        return hook

    def _put(self, msg):
        self.msg_queue.put(msg)

    def _drain_queue(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                if isinstance(msg, tuple):
                    kind, payload = msg
                    if kind == "SET_PROGRESS":
                        try:
                            val = float(payload)
                        except Exception:
                            val = 0.0
                        self.progress["value"] = max(0.0, min(100.0, val))
                    elif kind == "SET_QUEUE_PROGRESS":
                        try:
                            val = float(payload)
                        except Exception:
                            val = 0.0
                        self.queue_progress["value"] = max(0.0, min(100.0, val))
                    elif kind == "SET_STATUS":
                        self.progress_label.config(text=str(payload))
                    elif kind == "SET_QUEUE_LABEL":
                        self.queue_label.config(text=str(payload))
                    elif kind == "CLEAR_LOG":
                        self.clear_log()
                    elif kind == "TOAST":
                        self.toast("✅ File downloaded successfully.", payload or self.base_dir.get())
                    elif kind == "DONE":
                        self.set_busy(False)
                else:
                    if msg == "__DONE__":
                        self.set_busy(False)
                    else:
                        self.log_write(msg)
        except queue.Empty:
            pass
        self.root.after(100, self._drain_queue)


def main():
    os.makedirs(DEFAULT_BASE_DIR, exist_ok=True)
    root = Tk()
    app = YTDownloaderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
