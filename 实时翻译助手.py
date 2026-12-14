# -*- coding: utf-8 -*-
"""Windows 11 system-audio speech translator."""
import os, tempfile, threading, time, asyncio, tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
import soundcard as sc
from faster_whisper import WhisperModel
from deep_translator import GoogleTranslator, MyMemoryTranslator
import edge_tts
import pygame

RATE = 16000
CHUNK_SECONDS = 5

class App:
    def __init__(self, root):
        self.root = root
        root.title("Windows 11 实时翻译助手")
        root.geometry("760x570")
        root.minsize(660, 500)
        self.running = False
        self.speaking = threading.Event()
        self.lang = tk.StringVar(value="自动识别")
        self.model_size = tk.StringVar(value="small")
        self.voice = tk.StringVar(value="晓晓（普通话女声）")
        self.status = tk.StringVar(value="就绪。首次启动会下载语音识别模型。")
        self.build_ui()
        root.protocol("WM_DELETE_WINDOW", self.close)

    def build_ui(self):
        pad = {"padx": 12, "pady": 5}
        ttk.Label(self.root, text="实时语音翻译", font=("Microsoft YaHei UI", 19, "bold")).pack(anchor="w", padx=14, pady=(12, 2))
        ttk.Label(self.root, text="电脑播放外语 → 自动识别 → 翻译成中文 → 扬声器播报").pack(anchor="w", padx=14)
        box = ttk.LabelFrame(self.root, text="设置", padding=10)
        box.pack(fill="x", **pad)
        ttk.Label(box, text="原语言").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        ttk.Combobox(box, textvariable=self.lang, state="readonly", width=14,
                     values=["自动识别", "英语", "日语", "韩语", "法语", "德语", "西班牙语"]).grid(row=0, column=1, padx=5)
        ttk.Label(box, text="识别模型").grid(row=0, column=2, padx=5)
        ttk.Combobox(box, textvariable=self.model_size, state="readonly", width=10,
                     values=["base", "small", "medium"]).grid(row=0, column=3, padx=5)
        ttk.Label(box, text="中文语音").grid(row=1, column=0, sticky="w", padx=5, pady=5)
        ttk.Combobox(box, textvariable=self.voice, state="readonly", width=18,
                     values=["晓晓（普通话女声）", "云希（普通话男声）"]).grid(row=1, column=1, padx=5)
        bar = ttk.Frame(self.root)
        bar.pack(fill="x", padx=14, pady=5)
        self.start_btn = ttk.Button(bar, text="▶ 开始翻译", command=self.start)
        self.start_btn.pack(side="left", padx=(0, 8))
        self.stop_btn = ttk.Button(bar, text="■ 停止", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left")
        ttk.Label(self.root, textvariable=self.status, foreground="#176b3a").pack(anchor="w", padx=14, pady=5)
        panel = ttk.LabelFrame(self.root, text="识别与翻译结果", padding=8)
        panel.pack(fill="both", expand=True, padx=12, pady=7)
        self.output = tk.Text(panel, wrap="word", font=("Microsoft YaHei UI", 11))
        self.output.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(panel, command=self.output.yview)
        scroll.pack(side="right", fill="y")
        self.output.configure(yscrollcommand=scroll.set)
        self.output.tag_configure("zh", foreground="#1459a6", font=("Microsoft YaHei UI", 12, "bold"))
        ttk.Label(self.root, text="提示：本程序捕获 Windows 默认播放设备的系统声音。识别在本机运行，翻译和语音播报需要网络。", wraplength=720).pack(anchor="w", padx=14, pady=(0, 10))

    def ui(self, fn, *args):
        self.root.after(0, lambda: fn(*args))

    def log(self, text, tag=None):
        self.output.insert("end", text + "\n", tag or ())
        self.output.see("end")

    def set_status(self, text):
        self.status.set(text)

    def start(self):
        if self.running:
            return
        self.running = True
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        threading.Thread(target=self.worker, daemon=True).start()

    def stop(self):
        self.running = False
        self.set_status("正在停止……")
        self.stop_btn.configure(state="disabled")

    def worker(self):
        try:
            size = self.model_size.get()
            self.ui(self.set_status, f"正在加载 Whisper {size} 模型……首次运行需要下载。")
            model = WhisperModel(size, device="cpu", compute_type="int8")
            speaker = sc.default_speaker()
            if speaker is None:
                raise RuntimeError("没有找到默认播放设备，请先设置 Windows 默认扬声器。")
            self.ui(self.set_status, f"正在监听：{speaker.name}")
            mapping = {"英语":"en", "日语":"ja", "韩语":"ko", "法语":"fr", "德语":"de", "西班牙语":"es"}
            language = mapping.get(self.lang.get())
            # Capture system playback via the loopback microphone for the default speaker.
            loopback_mic = sc.get_microphone(id=speaker.name, include_loopback=True)
            if loopback_mic is None:
                raise RuntimeError("无法找到默认扬声器对应的系统声音采集设备。")
            with loopback_mic.recorder(samplerate=RATE, channels=1) as recorder:
                while self.running:
                    if self.speaking.is_set():
                        time.sleep(0.15)
                        continue
                    audio = recorder.record(numframes=RATE * CHUNK_SECONDS)
                    mono = np.asarray(audio, dtype=np.float32).reshape(-1)
                    if mono.size == 0 or np.max(np.abs(mono)) < 0.008:
                        continue
                    segments, info = model.transcribe(mono, beam_size=3, vad_filter=True, language=language)
                    source = "".join(s.text for s in segments).strip()
                    if not source:
                        continue
                    self.ui(self.log, f"原文（{info.language}）：{source}")
                    # 中文原文无需翻译，避免重复调用在线翻译服务。
                    if info.language == "zh":
                        continue
                    translated = None
                    errors = []
                    # 首选 Google；失败时自动切换 MyMemory 备用翻译服务。
                    for translator_name, translator in (
                        ("Google", lambda: GoogleTranslator(source=info.language or "auto", target="zh-CN").translate(source)),
                        ("备用", lambda: MyMemoryTranslator(source=info.language or "en", target="zh-CN").translate(source)),
                    ):
                        try:
                            translated = translator()
                            if translated:
                                if translator_name == "备用":
                                    self.ui(self.set_status, "Google 翻译不可用，已切换备用翻译服务。")
                                break
                        except Exception as e:
                            errors.append(f"{translator_name}: {e}")
                    if not translated:
                        self.ui(self.set_status, "翻译暂不可用；Google 和备用翻译服务均连接失败。")
                        continue
                    if translated:
                        self.ui(self.log, f"中文：{translated}", "zh")
                        self.speak(translated)
            self.ui(self.set_status, "已停止。")
        except Exception as e:
            self.ui(self.set_status, f"运行出错：{e}")
            self.ui(messagebox.showerror, "运行错误", str(e))
        finally:
            self.running = False
            self.ui(self.start_btn.configure, state="normal")
            self.ui(self.stop_btn.configure, state="disabled")

    def speak(self, text):
        self.speaking.set()
        path = None
        try:
            voice = "zh-CN-XiaoxiaoNeural" if self.voice.get().startswith("晓晓") else "zh-CN-YunxiNeural"
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                path = f.name
            async def make_audio():
                await edge_tts.Communicate(text, voice).save(path)
            asyncio.run(make_audio())
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy() and self.running:
                time.sleep(0.1)
            pygame.mixer.music.stop()
        except Exception as e:
            self.ui(self.set_status, f"语音播报失败：{e}")
        finally:
            self.speaking.clear()
            if path:
                try: os.remove(path)
                except OSError: pass

    def close(self):
        self.running = False
        try: pygame.mixer.quit()
        except Exception: pass
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    try:
        if "vista" in ttk.Style().theme_names():
            ttk.Style().theme_use("vista")
    except Exception:
        pass
    App(root)
    root.mainloop()
