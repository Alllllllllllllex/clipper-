import subprocess
import sys
import os
import threading
import re

# ── Auto-install dependencies ──────────────────────────────────────────────
def pip_install(pkg):
    subprocess.check_call([sys.executable, "-m", "pip", "install", pkg, "--quiet"])

for dep in ["yt-dlp", "customtkinter", "Pillow", "requests"]:
    try:
        __import__(dep.replace("-", "_").split("[")[0])
    except ImportError:
        print(f"Installiere {dep}...")
        pip_install(dep)

import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
import yt_dlp
import requests
from PIL import Image, ImageTk
from io import BytesIO

# ── Config ─────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

DOWNLOAD_DIR = os.path.join(os.path.expanduser("~"), "Downloads", "YT-Downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

ACCENT = "#ff3c3c"
ACCENT2 = "#ff7043"
BG = "#0f0f0f"
SURFACE = "#1a1a1a"
SURFACE2 = "#242424"
BORDER = "#2e2e2e"
TEXT = "#f0f0f0"
MUTED = "#888888"
SUCCESS = "#4caf50"

# ── Check ffmpeg ───────────────────────────────────────────────────────────
def has_ffmpeg():
    try:
        r = subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=3)
        return r.returncode == 0
    except Exception:
        return False

FFMPEG = has_ffmpeg()

# ── Main App ───────────────────────────────────────────────────────────────
class YTDLApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("ytdl — YouTube Downloader")
        self.geometry("620x680")
        self.minsize(560, 580)
        self.configure(fg_color=BG)

        self.video_info = None
        self.quality_var = ctk.StringVar(value="720")
        self.thumb_image = None
        self._download_thread = None

        self._build_ui()

    def _build_ui(self):
        # ── Header ──
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(28, 8))

        title_lbl = ctk.CTkLabel(
            header, text="▶  ytdl",
            font=ctk.CTkFont(family="Segoe UI", size=30, weight="bold"),
            text_color=ACCENT
        )
        title_lbl.pack(side="left")

        self.ffmpeg_badge = ctk.CTkLabel(
            header,
            text="✓ ffmpeg" if FFMPEG else "⚠ kein ffmpeg",
            font=ctk.CTkFont(size=11),
            text_color=SUCCESS if FFMPEG else MUTED,
            fg_color=SURFACE2, corner_radius=6
        )
        self.ffmpeg_badge.pack(side="right", padx=4, pady=8, ipady=3, ipadx=8)

        # ── URL Card ──
        url_card = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=14)
        url_card.pack(fill="x", padx=24, pady=6)

        ctk.CTkLabel(url_card, text="YouTube URL",
                     font=ctk.CTkFont(size=11), text_color=MUTED).pack(anchor="w", padx=16, pady=(14, 0))

        row = ctk.CTkFrame(url_card, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(4, 14))

        self.url_entry = ctk.CTkEntry(
            row, placeholder_text="https://youtube.com/watch?v=...",
            fg_color=SURFACE2, border_color=BORDER, border_width=1,
            font=ctk.CTkFont(family="Consolas", size=13),
            height=42, corner_radius=10
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.url_entry.bind("<Return>", lambda e: self.fetch_info())

        self.info_btn = ctk.CTkButton(
            row, text="Info", width=80, height=42,
            fg_color=SURFACE2, hover_color=BORDER, border_color=BORDER, border_width=1,
            text_color=TEXT, corner_radius=10,
            command=self.fetch_info
        )
        self.info_btn.pack(side="right")

        # ── Preview Card ──
        self.preview_card = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=14)
        self.preview_card.pack(fill="x", padx=24, pady=6)
        self.preview_card.pack_forget()  # hidden initially

        preview_inner = ctk.CTkFrame(self.preview_card, fg_color="transparent")
        preview_inner.pack(fill="x", padx=14, pady=14)

        self.thumb_label = ctk.CTkLabel(preview_inner, text="", width=112, height=63, corner_radius=8)
        self.thumb_label.pack(side="left", padx=(0, 12))

        info_col = ctk.CTkFrame(preview_inner, fg_color="transparent")
        info_col.pack(side="left", fill="both", expand=True)

        self.vtitle_lbl = ctk.CTkLabel(
            info_col, text="", font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT, anchor="w", wraplength=360, justify="left"
        )
        self.vtitle_lbl.pack(anchor="w")

        self.vmeta_lbl = ctk.CTkLabel(
            info_col, text="", font=ctk.CTkFont(family="Consolas", size=11),
            text_color=MUTED, anchor="w"
        )
        self.vmeta_lbl.pack(anchor="w", pady=(4, 0))

        # ── Quality Card ──
        q_card = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=14)
        q_card.pack(fill="x", padx=24, pady=6)

        ctk.CTkLabel(q_card, text="Qualität",
                     font=ctk.CTkFont(size=11), text_color=MUTED).pack(anchor="w", padx=16, pady=(14, 6))

        q_row = ctk.CTkFrame(q_card, fg_color="transparent")
        q_row.pack(fill="x", padx=12, pady=(0, 14))

        qualities = [("Beste", "best"), ("1080p", "1080"), ("720p", "720"), ("480p", "480"), ("MP3", "audio")]
        for label, val in qualities:
            btn = ctk.CTkRadioButton(
                q_row, text=label, variable=self.quality_var, value=val,
                font=ctk.CTkFont(size=13),
                fg_color=ACCENT, hover_color=ACCENT2,
                border_color=BORDER
            )
            btn.pack(side="left", padx=10)

        # ── Download Button ──
        self.dl_btn = ctk.CTkButton(
            self, text="⬇  Download starten",
            height=52, corner_radius=14,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color=ACCENT, hover_color=ACCENT2, text_color="white",
            command=self.start_download
        )
        self.dl_btn.pack(fill="x", padx=24, pady=10)

        # ── Progress Bar ──
        self.progress_bar = ctk.CTkProgressBar(self, height=6, corner_radius=4,
                                                fg_color=SURFACE2, progress_color=ACCENT)
        self.progress_bar.pack(fill="x", padx=24, pady=(0, 4))
        self.progress_bar.set(0)

        # ── Log Box ──
        log_frame = ctk.CTkFrame(self, fg_color=SURFACE2, corner_radius=12)
        log_frame.pack(fill="both", expand=True, padx=24, pady=(0, 8))

        self.log_box = ctk.CTkTextbox(
            log_frame, font=ctk.CTkFont(family="Consolas", size=12),
            fg_color="transparent", text_color=MUTED,
            activate_scrollbars=True, wrap="word"
        )
        self.log_box.pack(fill="both", expand=True, padx=8, pady=8)
        self.log_box.configure(state="disabled")

        # ── Footer ──
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=24, pady=(0, 16))

        ctk.CTkLabel(footer, text=f"📁  {DOWNLOAD_DIR}",
                     font=ctk.CTkFont(family="Consolas", size=10),
                     text_color=MUTED).pack(side="left")

        open_btn = ctk.CTkButton(
            footer, text="Ordner öffnen", width=110, height=28,
            fg_color=SURFACE2, hover_color=BORDER, text_color=MUTED,
            corner_radius=8, font=ctk.CTkFont(size=11),
            command=self.open_folder
        )
        open_btn.pack(side="right")

    # ── Helpers ────────────────────────────────────────────────────────────
    def log(self, msg, color=None):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", "> " + msg + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def clear_log(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def set_progress(self, v):
        self.progress_bar.set(max(0.0, min(1.0, v)))

    def open_folder(self):
        os.startfile(DOWNLOAD_DIR)

    def fmt_duration(self, s):
        if not s: return ""
        m, sec = divmod(int(s), 60)
        return f"{m}:{sec:02d}"

    def fmt_views(self, n):
        if not n: return ""
        if n >= 1_000_000: return f"{n/1e6:.1f}M Aufrufe"
        if n >= 1_000: return f"{n/1e3:.0f}K Aufrufe"
        return f"{n} Aufrufe"

    def load_thumbnail(self, url):
        try:
            r = requests.get(url, timeout=5)
            img = Image.open(BytesIO(r.content)).resize((112, 63), Image.LANCZOS)
            self.thumb_image = ctk.CTkImage(light_image=img, dark_image=img, size=(112, 63))
            self.thumb_label.configure(image=self.thumb_image, text="")
        except Exception:
            self.thumb_label.configure(text="🎬", font=ctk.CTkFont(size=28))

    # ── Fetch Info ─────────────────────────────────────────────────────────
    def fetch_info(self):
        url = self.url_entry.get().strip()
        if not url:
            return
        self.clear_log()
        self.preview_card.pack_forget()
        self.info_btn.configure(state="disabled", text="...")
        self.log("Lade Videoinfo...")

        def run():
            try:
                with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
                    info = ydl.extract_info(url, download=False)
                self.video_info = info
                self.after(0, self._show_preview, info)
            except Exception as e:
                self.after(0, self.log, f"Fehler: {e}")
            finally:
                self.after(0, lambda: self.info_btn.configure(state="normal", text="Info"))

        threading.Thread(target=run, daemon=True).start()

    def _show_preview(self, info):
        self.vtitle_lbl.configure(text=info.get("title", "Unbekannt"))
        meta = " · ".join(filter(None, [
            info.get("uploader", ""),
            self.fmt_duration(info.get("duration")),
            self.fmt_views(info.get("view_count"))
        ]))
        self.vmeta_lbl.configure(text=meta)
        self.preview_card.pack(fill="x", padx=24, pady=6, before=self.dl_btn)

        thumb = info.get("thumbnail", "")
        if thumb:
            threading.Thread(target=self.load_thumbnail, args=(thumb,), daemon=True).start()

        self.log(f"✓ Gefunden: {info.get('title', '?')}", "success")

    # ── Download ───────────────────────────────────────────────────────────
    def start_download(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Fehler", "Bitte URL eingeben!")
            return

        self.clear_log()
        self.set_progress(0)
        self.dl_btn.configure(state="disabled", text="⏳  Lädt herunter...")
        quality = self.quality_var.get()
        self.log(f"Starte Download ({quality})...")
        if not FFMPEG:
            self.log("⚠ ffmpeg nicht gefunden — lade pre-merged Format")

        def progress_hook(d):
            if d["status"] == "downloading":
                pct_str = d.get("_percent_str", "").strip().replace("\x1b[0;94m", "").replace("\x1b[0m", "")
                try:
                    pct = float(re.sub(r"[^\d.]", "", pct_str)) / 100
                    self.after(0, self.set_progress, pct)
                    self.after(0, self.dl_btn.configure, {"text": f"⏳  {pct_str}..."})
                except Exception:
                    pass
            elif d["status"] == "finished":
                self.after(0, self.set_progress, 1.0)

        def build_opts(quality):
            if quality == "audio":
                if FFMPEG:
                    return {
                        "format": "bestaudio/best",
                        "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s"),
                        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}],
                        "quiet": True, "no_warnings": True,
                    }
                else:
                    return {
                        "format": "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio",
                        "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s"),
                        "quiet": True, "no_warnings": True,
                    }
            else:
                if FFMPEG:
                    fmt = {
                        "1080": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best[height<=1080]",
                        "720":  "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=720]+bestaudio/best[height<=720]",
                        "480":  "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=480]+bestaudio/best[height<=480]",
                        "best": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best",
                    }.get(quality, "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best")
                    return {
                        "format": fmt,
                        "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s"),
                        "merge_output_format": "mp4",
                        "quiet": True, "no_warnings": True,
                    }
                else:
                    fmt = {
                        "1080": "best[height<=1080][ext=mp4]/best[height<=1080]/best[ext=mp4]/best",
                        "720":  "best[height<=720][ext=mp4]/best[height<=720]/best[ext=mp4]/best",
                        "480":  "best[height<=480][ext=mp4]/best[height<=480]/best[ext=mp4]/best",
                        "best": "best[ext=mp4]/best",
                    }.get(quality, "best[ext=mp4]/best")
                    return {
                        "format": fmt,
                        "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s"),
                        "quiet": True, "no_warnings": True,
                    }

        def run():
            try:
                opts = build_opts(quality)
                opts["progress_hooks"] = [progress_hook]
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download([url])
                self.after(0, self._on_success)
            except Exception as e:
                self.after(0, self.log, f"Fehler: {e}")
                self.after(0, self.set_progress, 0)
            finally:
                self.after(0, lambda: self.dl_btn.configure(state="normal", text="⬇  Download starten"))

        threading.Thread(target=run, daemon=True).start()

    def _on_success(self):
        self.log(f"✅ Fertig! Gespeichert in:\n   {DOWNLOAD_DIR}")
        self.set_progress(1.0)

# ── Run ────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = YTDLApp()
    app.mainloop()
