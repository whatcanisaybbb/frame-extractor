#!/usr/bin/env python3
"""
高清视频帧提取工具 - 简洁 GUI 版
支持：精确时间跳转、场景预览、一键保存高清 PNG
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import subprocess
import os
import threading
from pathlib import Path

class FrameExtractor:
    def __init__(self, root):
        self.root = root
        self.root.title("高清帧提取器")
        self.root.geometry("900x550")
        self.root.minsize(800, 500)
        
        self.video_path = None
        self.duration = 0
        self.preview_path = None
        
        self.setup_ui()
        
    def setup_ui(self):
        # 顶部：文件选择
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill=tk.X)
        
        ttk.Label(top, text="视频文件:").pack(side=tk.LEFT)
        self.file_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.file_var, width=60).pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        ttk.Button(top, text="选择", command=self.select_file).pack(side=tk.LEFT, padx=5)
        
        # 中部：预览区 + 控制
        mid = ttk.Frame(self.root, padding=10)
        mid.pack(fill=tk.BOTH, expand=True)
        
        # 左侧：预览
        left = ttk.LabelFrame(mid, text="预览", padding=5)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0,5))
        
        self.canvas = tk.Canvas(left, bg="#1a1a1a", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", self.on_canvas_resize)
        
        # 右侧：控制面板
        right = ttk.LabelFrame(mid, text="控制", padding=10)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(5,0))
        
        # 时间轴
        ttk.Label(right, text="时间位置").pack(anchor=tk.W)
        self.time_var = tk.StringVar(value="00:00:00")
        time_entry = ttk.Entry(right, textvariable=self.time_var, width=12)
        time_entry.pack(fill=tk.X, pady=(0,5))
        time_entry.bind("<Return>", lambda e: self.seek_time())
        
        self.seek_scale = ttk.Scale(right, from_=0, to=100, orient=tk.HORIZONTAL, command=self.on_scale)
        self.seek_scale.pack(fill=tk.X, pady=5)
        
        # 快捷跳转
        ttk.Label(right, text="快捷跳转").pack(anchor=tk.W, pady=(10,0))
        btn_frame = ttk.Frame(right)
        btn_frame.pack(fill=tk.X, pady=2)
        for label, sec in [("开头", 0), ("10%", 0.1), ("25%", 0.25), ("50%", 0.5), ("75%", 0.75), ("90%", 0.9)]:
            ttk.Button(btn_frame, text=label, width=8, 
                      command=lambda s=sec: self.jump_percent(s)).pack(side=tk.LEFT, padx=1)
        
        # 帧步进
        step_frame = ttk.Frame(right)
        step_frame.pack(fill=tk.X, pady=(10,0))
        ttk.Button(step_frame, text="◀◀ -1s", command=lambda: self.step(-1)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        ttk.Button(step_frame, text="-1帧", command=lambda: self.step_frame(-1)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        ttk.Button(step_frame, text="+1帧", command=lambda: self.step_frame(1)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        ttk.Button(step_frame, text="+1s ▶▶", command=lambda: self.step(1)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        
        # 画质选项
        ttk.Separator(right).pack(fill=tk.X, pady=10)
        ttk.Label(right, text="输出设置").pack(anchor=tk.W)
        
        self.enhance_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(right, text="亮度/对比度/饱和度增强", variable=self.enhance_var).pack(anchor=tk.W)
        
        self.format_var = tk.StringVar(value="png")
        fmt_frame = ttk.Frame(right)
        fmt_frame.pack(fill=tk.X, pady=2)
        ttk.Radiobutton(fmt_frame, text="PNG (无损)", variable=self.format_var, value="png").pack(side=tk.LEFT)
        ttk.Radiobutton(fmt_frame, text="JPG (高质量)", variable=self.format_var, value="jpg").pack(side=tk.LEFT)
        
        # 保存按钮
        ttk.Separator(right).pack(fill=tk.X, pady=10)
        self.save_btn = ttk.Button(right, text="💾 保存当前帧 (高清)", command=self.save_frame, style="Accent.TButton")
        self.save_btn.pack(fill=tk.X, ipady=8)
        
        self.batch_btn = ttk.Button(right, text="📦 批量导出当前时间±5秒", command=self.batch_export)
        self.batch_btn.pack(fill=tk.X, ipady=5, pady=(5,0))
        
        # 状态栏
        self.status_var = tk.StringVar(value="请选择视频文件")
        ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W, padding=5).pack(fill=tk.X, side=tk.BOTTOM)
        
        # 样式
        style = ttk.Style()
        style.configure("Accent.TButton", font=("", 10, "bold"))
        
    def select_file(self):
        path = filedialog.askopenfilename(
            title="选择视频文件",
            filetypes=[("视频文件", "*.mkv *.mp4 *.avi *.mov *.flv *.wmv"), ("所有文件", "*.*")]
        )
        if path:
            self.load_video(path)
            
    def load_video(self, path):
        self.video_path = path
        self.file_var.set(path)
        self.status_var.set(f"正在分析: {os.path.basename(path)}")
        self.root.update()
        
        # 获取时长
        try:
            result = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", 
                 "-of", "default=noprint_wrappers=1:nokey=1", path],
                capture_output=True, text=True, timeout=30
            )
            self.duration = float(result.stdout.strip())
        except:
            self.duration = 0
            
        # 提取首帧预览
        self.extract_preview(0)
        self.seek_scale.config(to=self.duration if self.duration > 0 else 100)
        self.status_var.set(f"已加载: {os.path.basename(path)} | 时长: {self.format_time(self.duration)}")
        
    def extract_preview(self, timestamp):
        """提取指定时间帧用于预览"""
        if not self.video_path:
            return
            
        ts = self.format_time(timestamp)
        preview_file = f"{os.path.splitext(self.video_path)[0]}_preview_{int(timestamp)}.jpg"
        
        # 用 ffmpeg 提取缩略图（快速）
        vf = "scale=640:-1"
        if self.enhance_var.get():
            vf += ",eq=brightness=0.12:contrast=1.2:saturation=1.3"
            
        cmd = [
            "ffmpeg", "-ss", ts, "-i", self.video_path,
            "-vf", vf,
            "-frames:v", "1", "-q:v", "2",
            "-y", preview_file
        ]
        
        try:
            subprocess.run(cmd, capture_output=True, timeout=30)
            self.show_preview(preview_file)
            self.preview_path = preview_file
        except Exception as e:
            self.status_var.set(f"预览失败: {e}")
            
    def show_preview(self, img_path):
        """在 Canvas 显示预览图"""
        try:
            from PIL import Image, ImageTk
            img = Image.open(img_path)
            # 适应 canvas
            cw = self.canvas.winfo_width()
            ch = self.canvas.winfo_height()
            if cw > 1 and ch > 1:
                img.thumbnail((cw, ch), Image.Resampling.LANCZOS)
            self.tk_img = ImageTk.PhotoImage(img)
            self.canvas.delete("all")
            self.canvas.create_image(cw//2, ch//2, image=self.tk_img, anchor=tk.CENTER)
        except Exception as e:
            self.status_var.set(f"显示预览失败: {e}")
            
    def on_canvas_resize(self, event):
        if self.preview_path and os.path.exists(self.preview_path):
            self.show_preview(self.preview_path)
            
    def format_time(self, seconds):
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        return f"{h:02d}:{m:02d}:{s:02d}"
        
    def parse_time(self, time_str):
        parts = time_str.split(":")
        if len(parts) == 3:
            return int(parts[0])*3600 + int(parts[1])*60 + int(parts[2])
        return 0
        
    def seek_time(self):
        ts = self.parse_time(self.time_var.get())
        if 0 <= ts <= self.duration:
            self.seek_scale.set(ts * 100 / self.duration if self.duration else 0)
            self.extract_preview(ts)
            
    def on_scale(self, val):
        if self.duration > 0:
            ts = float(val) * self.duration / 100
            self.time_var.set(self.format_time(ts))
            # 防抖：延迟提取预览
            if hasattr(self, '_preview_timer'):
                self.root.after_cancel(self._preview_timer)
            self._preview_timer = self.root.after(300, lambda: self.extract_preview(ts))
            
    def jump_percent(self, percent):
        if self.duration > 0:
            ts = self.duration * percent
            self.time_var.set(self.format_time(ts))
            self.seek_scale.set(percent * 100)
            self.extract_preview(ts)
            
    def step(self, seconds):
        current = self.parse_time(self.time_var.get())
        new_ts = max(0, min(self.duration, current + seconds))
        self.time_var.set(self.format_time(new_ts))
        self.seek_scale.set(new_ts * 100 / self.duration if self.duration else 0)
        self.extract_preview(new_ts)
        
    def step_frame(self, frames):
        # 近似 24fps
        self.step(frames / 24.0)
        
    def save_frame(self):
        if not self.video_path:
            return
            
        ts = self.parse_time(self.time_var.get())
        out_dir = filedialog.askdirectory(title="选择保存目录")
        if not out_dir:
            return
            
        base_name = os.path.splitext(os.path.basename(self.video_path))[0]
        ts_str = self.format_time(ts).replace(":", "-")
        ext = self.format_var.get()
        out_file = os.path.join(out_dir, f"{base_name}_{ts_str}.{ext}")
        
        self.status_var.set("正在保存高清帧...")
        self.root.update()
        
        vf = ""
        if self.enhance_var.get():
            vf = "eq=brightness=0.12:contrast=1.2:saturation=1.3"
            
        cmd = [
            "ffmpeg", "-ss", self.format_time(ts), "-i", self.video_path,
        ]
        if vf:
            cmd += ["-vf", vf]
        cmd += [
            "-frames:v", "1", "-q:v", "1",
            "-pix_fmt", "rgb24" if ext == "png" else "yuvj420p",
            "-y", out_file
        ]
        
        def do_save():
            try:
                result = subprocess.run(cmd, capture_output=True, timeout=60)
                if result.returncode == 0:
                    size = os.path.getsize(out_file) / 1024 / 1024
                    self.root.after(0, lambda: self.status_var.set(f"✅ 已保存: {os.path.basename(out_file)} ({size:.1f} MB)"))
                    self.root.after(0, lambda: messagebox.showinfo("完成", f"高清帧已保存到:\n{out_file}"))
                else:
                    self.root.after(0, lambda: self.status_var.set("❌ 保存失败"))
                    self.root.after(0, lambda: messagebox.showerror("错误", result.stderr.decode()[:500]))
            except Exception as e:
                self.root.after(0, lambda: self.status_var.set(f"❌ 错误: {e}"))
                
        threading.Thread(target=do_save, daemon=True).start()
        
    def batch_export(self):
        if not self.video_path:
            return
            
        ts = self.parse_time(self.time_var.get())
        out_dir = filedialog.askdirectory(title="选择保存目录")
        if not out_dir:
            return
            
        base_name = os.path.splitext(os.path.basename(self.video_path))[0]
        ext = self.format_var.get()
        
        self.status_var.set("正在批量导出...")
        self.root.update()
        
        vf = ""
        if self.enhance_var.get():
            vf = "eq=brightness=0.12:contrast=1.2:saturation=1.3"
            
        def do_batch():
            try:
                for i, offset in enumerate([-5, -3, -2, -1, -0.5, 0, 0.5, 1, 2, 3, 5]):
                    frame_ts = max(0, min(self.duration, ts + offset))
                    ts_str = self.format_time(frame_ts).replace(":", "-")
                    out_file = os.path.join(out_dir, f"{base_name}_{ts_str}_{i+1:02d}.{ext}")
                    
                    cmd = [
                        "ffmpeg", "-ss", self.format_time(frame_ts), "-i", self.video_path,
                    ]
                    if vf:
                        cmd += ["-vf", vf]
                    cmd += [
                        "-frames:v", "1", "-q:v", "1",
                        "-pix_fmt", "rgb24" if ext == "png" else "yuvj420p",
                        "-y", out_file
                    ]
                    subprocess.run(cmd, capture_output=True, timeout=30)
                    
                self.root.after(0, lambda: self.status_var.set("✅ 批量导出完成 (11帧)"))
                self.root.after(0, lambda: messagebox.showinfo("完成", f"已导出 11 帧到:\n{out_dir}"))
            except Exception as e:
                self.root.after(0, lambda: self.status_var.set(f"❌ 批量失败: {e}"))
                
        threading.Thread(target=do_batch, daemon=True).start()


def main():
    root = tk.Tk()
    # 尝试设置深色主题
    try:
        root.tk.call("source", "azure.tcl")
        root.tk.call("set_theme", "dark")
    except:
        pass
    app = FrameExtractor(root)
    root.mainloop()


if __name__ == "__main__":
    main()