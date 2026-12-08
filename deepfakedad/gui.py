"""Tk desktop client; all decoding, downloads and inference run off the UI thread."""
import csv
import os
import queue
import shutil
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
from PIL import Image, ImageTk
from . import __version__
from .adapters import make_adapter
from .model_manager import Cancelled, model_downloaded
from .pipeline import analyse_video
from .result_folders import open_folder, result_folder
from .settings import REGISTRY, RESULTS, DATA, init_dirs, default_video, bundled_sample, save_default_video, public_model_ids

BG="#111722"; PANEL="#192230"; FIELD="#253345"; TEXT="#edf2f8"; MUTED="#9aabbe"; ACCENT="#5cc8d0"; ORANGE="#f4ac59"; BLUE="#58c3ee"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        init_dirs()
        self.title(f"DeepfakeDAD | Detection Demonstrator {__version__}")
        self.geometry("1220x830"); self.minsize(1000,690); self.configure(bg=BG)
        self.events=queue.Queue(); self.preview_lock=threading.Lock(); self.latest=None
        self.stop_event=threading.Event(); self.pause_event=threading.Event(); self.busy=False
        self.adapter=None; self.adapter_key=None; self.result=None; self.input_path=None
        self.history=[]; self.duration=0; self.chart_time=0; self.current_image=None
        self.cap=None; self.playing=False; self.play_token=0; self.setting_slider=False
        self.ids=public_model_ids(); self.names=[REGISTRY[i]["name"] for i in self.ids]
        self.model_var=tk.StringVar(value=self.names[0]); self.device_var=tk.StringVar(value="Auto")
        self.mode_var=tk.StringVar(value="Every frame"); self.path_var=tk.StringVar(value="No video selected")
        self.status_var=tk.StringVar(value="Select a video and prepare a model."); self.progress_text=tk.StringVar(value="Ready")
        self.frame_value=tk.StringVar(value="--"); self.cum_value=tk.StringVar(value="--")
        self.overall_state=tk.StringVar(value="Waiting for analysis"); self.frame_state=tk.StringVar(value="No frame analysed yet"); self.run_simulation=False
        self.info_var=tk.StringVar()
        self._style(); self._build(); self.protocol("WM_DELETE_WINDOW",self.close)
        self.load_default_video()
        self.model_changed()
        self.after(40,self.poll)

    def _style(self):
        s=ttk.Style(self); s.theme_use("clam")
        s.configure("TFrame",background=BG); s.configure("Panel.TFrame",background=PANEL)
        s.configure("TLabel",background=BG,foreground=TEXT,font=("Segoe UI",10))
        s.configure("Panel.TLabel",background=PANEL,foreground=TEXT,font=("Segoe UI",10))
        s.configure("Muted.TLabel",background=PANEL,foreground=MUTED,font=("Segoe UI",9))
        s.configure("Title.TLabel",background=BG,foreground=TEXT,font=("Segoe UI",21,"bold"))
        s.configure("Sub.TLabel",background=BG,foreground=MUTED,font=("Segoe UI",10))
        s.configure("KPI.TLabel",background=PANEL,foreground=ORANGE,font=("Segoe UI",22,"bold"))
        s.configure("Overall.TLabel",background=PANEL,foreground=BLUE,font=("Segoe UI",29,"bold"))
        s.configure("Score.Horizontal.TProgressbar",background=BLUE,troughcolor=FIELD,borderwidth=0,lightcolor=BLUE,darkcolor=BLUE)
        s.configure("TButton",background=FIELD,foreground=TEXT,padding=(11,8),borderwidth=0,font=("Segoe UI",10))
        s.map("TButton",background=[("disabled",PANEL),("active","#3a4b60")],foreground=[("disabled","#66768b")])
        s.configure("Accent.TButton",background=ACCENT,foreground="#10222b",font=("Segoe UI",10,"bold"))
        s.configure("Side.TButton",padding=(8,5))
        s.configure("Side.Accent.TButton",padding=(8,5))
        s.map("Accent.TButton",background=[("disabled",FIELD),("active","#8de1e7")],foreground=[("disabled",MUTED)])
        s.configure("TCombobox",fieldbackground=FIELD,background=FIELD,foreground=TEXT,arrowcolor=TEXT,padding=5)
        s.map("TCombobox",fieldbackground=[("readonly",FIELD)],foreground=[("readonly",TEXT)])
        self.option_add("*TCombobox*Listbox.background",FIELD); self.option_add("*TCombobox*Listbox.foreground",TEXT)
        s.configure("Horizontal.TProgressbar",background=ACCENT,troughcolor=FIELD,borderwidth=0,lightcolor=ACCENT,darkcolor=ACCENT)
        s.configure("TScale",background=PANEL,troughcolor=FIELD)

    def _build(self):
        header=ttk.Frame(self,padding=(20,15,20,10)); header.pack(fill="x")
        ttk.Label(header,text="DeepfakeDAD",style="Title.TLabel").pack(side="left")
        ttk.Label(header,text="  /  Detection demonstrator",style="Sub.TLabel").pack(side="left",pady=(9,0))
        ttk.Label(header,text=f"v{__version__}  |  LOCAL PROCESSING",style="Sub.TLabel").pack(side="right",pady=(9,0))
        body=ttk.Frame(self,padding=(20,0,20,12)); body.pack(fill="both",expand=True)
        body.columnconfigure(1,weight=1); body.rowconfigure(0,weight=1)
        sidebar=ttk.Frame(body,style="Panel.TFrame",padding=15,width=295); sidebar.grid(row=0,column=0,sticky="ns",padx=(0,12)); sidebar.grid_propagate(False); sidebar.columnconfigure(0,weight=1); sidebar.rowconfigure(16,weight=1)
        def label(text,row): ttk.Label(sidebar,text=text,style="Muted.TLabel").grid(row=row,column=0,sticky="w",pady=(6,2))
        ttk.Label(sidebar,text="ANALYSIS SETUP",style="Panel.TLabel",font=("Segoe UI",11,"bold")).grid(row=0,column=0,sticky="w",pady=(0,6))
        label("Detection model",1)
        self.model_combo=ttk.Combobox(sidebar,textvariable=self.model_var,values=self.names,state="readonly"); self.model_combo.grid(row=2,column=0,sticky="ew"); self.model_combo.bind("<<ComboboxSelected>>",self.model_changed)
        model_setup=ttk.Frame(sidebar,style="Panel.TFrame"); model_setup.grid(row=3,column=0,sticky="ew",pady=(5,3)); model_setup.columnconfigure(0,weight=1)
        ttk.Label(model_setup,textvariable=self.info_var,style="Muted.TLabel",wraplength=260,justify="left").grid(row=0,column=0,sticky="ew",pady=(0,5))
        self.prepare_btn=ttk.Button(model_setup,text="Download model",style="Side.Accent.TButton",command=lambda:self.launch(False)); self.prepare_btn.grid(row=1,column=0,sticky="ew")
        device_hint = os.environ.get("DEEPFAKEDAD_INSTALLED_DEVICE", "")
        label("Processing device" + {"cuda": " (GPU available)", "cpu": " (CPU available)"}.get(device_hint, " (automatic)"),4)
        self.device_combo=ttk.Combobox(sidebar,textvariable=self.device_var,values=["Auto","CPU","CUDA"],state="readonly"); self.device_combo.grid(row=5,column=0,sticky="ew"); self.device_combo.bind("<<ComboboxSelected>>",self.model_changed)
        label("Frame sampling",6)
        self.mode_combo=ttk.Combobox(sidebar,textvariable=self.mode_var,values=["Every frame","Every 5th frame","Research (32 frames)"],state="readonly"); self.mode_combo.grid(row=7,column=0,sticky="ew")
        label("Input video",8)
        ttk.Label(sidebar,textvariable=self.path_var,style="Panel.TLabel",wraplength=255).grid(row=9,column=0,sticky="ew",pady=(0,5))
        files=ttk.Frame(sidebar,style="Panel.TFrame"); files.grid(row=10,column=0,sticky="ew"); files.columnconfigure((0,1),weight=1)
        self.browse=ttk.Button(files,text="Browse...",style="Side.TButton",command=self.browse_video); self.browse.grid(row=0,column=0,sticky="ew",padx=(0,4))
        self.sample=ttk.Button(files,text="Default clip",style="Side.TButton",command=self.load_default_video); self.sample.grid(row=0,column=1,sticky="ew",padx=(4,0))
        self.save_default_btn=ttk.Button(files,text="Set as default",style="Side.TButton",command=self.remember_default); self.save_default_btn.grid(row=1,column=0,sticky="ew",padx=(0,4),pady=(4,0))
        self.reset_default_btn=ttk.Button(files,text="Reset default",style="Side.TButton",command=self.restore_default); self.reset_default_btn.grid(row=1,column=1,sticky="ew",padx=(4,0),pady=(4,0))
        self.start_btn=ttk.Button(sidebar,text="Start analysis",style="Side.Accent.TButton",command=lambda:self.launch(True)); self.start_btn.grid(row=12,column=0,sticky="ew",pady=(10,5))
        controls=ttk.Frame(sidebar,style="Panel.TFrame"); controls.grid(row=13,column=0,sticky="ew"); controls.columnconfigure((0,1),weight=1)
        self.pause_btn=ttk.Button(controls,text="Pause",style="Side.TButton",command=self.toggle_pause,state="disabled"); self.pause_btn.grid(row=0,column=0,sticky="ew",padx=(0,4))
        self.stop_btn=ttk.Button(controls,text="Stop",style="Side.TButton",command=self.stop,state="disabled"); self.stop_btn.grid(row=0,column=1,sticky="ew",padx=(4,0))
        ttk.Label(sidebar,text="Activity log",style="Muted.TLabel").grid(row=14,column=0,sticky="w",pady=(8,3))
        self.log_box=tk.Text(sidebar,height=2,wrap="word",bg="#111923",fg=MUTED,bd=0,highlightthickness=0,padx=7,pady=7,font=("Consolas",9),state="disabled"); self.log_box.grid(row=15,column=0,rowspan=2,sticky="nsew")
        ttk.Label(sidebar,text="Scores indicate model evidence (not calibrated probabilities).",style="Muted.TLabel",wraplength=260).grid(row=17,column=0,sticky="ew",pady=(9,0))
        right=ttk.Frame(body); right.grid(row=0,column=1,sticky="nsew"); right.columnconfigure(0,weight=1); right.rowconfigure(0,weight=1)
        video=ttk.Frame(right,style="Panel.TFrame",padding=8); video.grid(row=0,column=0,sticky="nsew"); video.columnconfigure(0,weight=1); video.rowconfigure(0,weight=1)
        self.canvas=tk.Canvas(video,bg="#0a1019",bd=0,highlightthickness=0); self.canvas.grid(row=0,column=0,sticky="nsew"); self.canvas.bind("<Configure>",lambda e:self.draw_image()); self.canvas.create_text(300,140,text="Select a video",fill=MUTED,tags="placeholder")
        playback=ttk.Frame(video,style="Panel.TFrame"); playback.grid(row=1,column=0,sticky="ew",pady=(7,0)); playback.columnconfigure(1,weight=1)
        self.play_btn=ttk.Button(playback,text="Play result",command=self.toggle_play,state="disabled"); self.play_btn.grid(row=0,column=0,sticky="w")
        self.slider=ttk.Scale(playback,from_=0,to=1,orient="horizontal",command=self.seek,state="disabled"); self.slider.grid(row=0,column=1,sticky="ew",padx=10)
        self.time_label=ttk.Label(playback,text="00:00 / 00:00",style="Muted.TLabel"); self.time_label.grid(row=0,column=2)
        metrics=ttk.Frame(right); metrics.grid(row=1,column=0,sticky="ew",pady=8)
        metrics.columnconfigure(0,weight=3); metrics.columnconfigure(1,weight=2)
        overall=ttk.Frame(metrics,style="Panel.TFrame",padding=(12,8)); overall.grid(row=0,column=0,sticky="nsew",padx=(0,5))
        ttk.Label(overall,text="OVERALL DEEPFAKE SCORE",style="Muted.TLabel",font=("Segoe UI",10,"bold")).pack(anchor="w")
        ttk.Label(overall,textvariable=self.cum_value,style="Overall.TLabel").pack(anchor="w")
        self.score_bar=ttk.Progressbar(overall,style="Score.Horizontal.TProgressbar",maximum=100); self.score_bar.pack(fill="x",pady=(0,4))
        ttk.Label(overall,textvariable=self.overall_state,style="Muted.TLabel",wraplength=310).pack(anchor="w")
        frame_card=ttk.Frame(metrics,style="Panel.TFrame",padding=(12,8)); frame_card.grid(row=0,column=1,sticky="nsew",padx=(5,0))
        ttk.Label(frame_card,text="CURRENT FRAME SCORE",style="Muted.TLabel").pack(anchor="w")
        ttk.Label(frame_card,textvariable=self.frame_value,style="KPI.TLabel").pack(anchor="w",pady=(4,7))
        ttk.Label(frame_card,textvariable=self.frame_state,style="Muted.TLabel",wraplength=220).pack(anchor="w")
        chart=ttk.Frame(right,style="Panel.TFrame",padding=(10,6)); chart.grid(row=2,column=0,sticky="ew"); chart.columnconfigure(0,weight=1)
        ttl=ttk.Frame(chart,style="Panel.TFrame"); ttl.grid(row=0,column=0,sticky="ew")
        ttk.Label(ttl,text="DEEPFAKE SCORE OVER TIME",style="Panel.TLabel",font=("Segoe UI",10,"bold")).pack(side="left")
        tk.Label(ttl,text="● Current frame",fg=ORANGE,bg=PANEL,font=("Segoe UI",9)).pack(side="right",padx=8)
        tk.Label(ttl,text="● Overall video",fg=BLUE,bg=PANEL,font=("Segoe UI",9)).pack(side="right",padx=8)
        self.chart=tk.Canvas(chart,bg=PANEL,height=154,bd=0,highlightthickness=0); self.chart.grid(row=1,column=0,sticky="ew"); self.chart.bind("<Configure>",lambda e:self.draw_chart())
        footer=ttk.Frame(right,style="Panel.TFrame",padding=(10,8)); footer.grid(row=3,column=0,sticky="ew",pady=(8,0)); footer.columnconfigure(0,weight=1)
        ttk.Label(footer,textvariable=self.progress_text,style="Muted.TLabel").grid(row=0,column=0,sticky="w")
        self.progress=ttk.Progressbar(footer,maximum=100); self.progress.grid(row=1,column=0,sticky="ew",pady=(6,0))
        self.open_btn=ttk.Button(footer,text="Open results",command=self.open_results,state="disabled"); self.open_btn.grid(row=0,column=1,rowspan=2,padx=(12,4))
        self.export_btn=ttk.Button(footer,text="Save MP4 as...",command=self.export_video,state="disabled"); self.export_btn.grid(row=0,column=2,rowspan=2)
        ttk.Label(self,textvariable=self.status_var,style="Sub.TLabel",wraplength=1100,padding=(20,0,20,9)).pack(fill="x")

    def log(self,text):
        self.status_var.set(text)
        self.log_box.configure(state="normal"); self.log_box.insert("end",f"[{time.strftime('%H:%M:%S')}] {text}\n"); self.log_box.see("end"); self.log_box.configure(state="disabled")

    def model_id(self): return self.ids[self.names.index(self.model_var.get())]

    def refresh_model_controls(self):
        if self.busy:
            return
        model_id=self.model_id()
        ready=self.adapter is not None and self.adapter_key==(model_id,self.device_var.get())
        downloaded=ready or model_downloaded(model_id)
        if ready:
            info,button="Model ready for analysis.","Model ready"
        elif downloaded:
            info,button="Model downloaded. Load it or start analysis.","Load model"
        else:
            info,button="First use: download the model to enable analysis.","Download model"
        self.info_var.set(info)
        self.prepare_btn.configure(text=button,style="Side.TButton" if downloaded else "Side.Accent.TButton",state="disabled" if ready else "normal")
        self.start_btn.configure(state="normal" if downloaded else "disabled")
        return downloaded,ready

    def model_changed(self,event=None):
        if self.busy:
            return
        downloaded,ready=self.refresh_model_controls()
        self.status_var.set("Model ready." if ready else "Model downloaded. Start analysis or load the model." if downloaded else "Click Download model to get started.")

    def browse_video(self):
        p=filedialog.askopenfilename(title="Select input video",filetypes=[("Video files","*.mp4 *.avi *.mov *.mkv *.webm *.m4v"),("All files","*.*")])
        if p: self.set_video(Path(p))

    def load_default_video(self):
        if self.busy: return
        p=default_video()
        if p.is_file() and not self.set_video(p) and p != bundled_sample():
            self.set_video(bundled_sample())

    def remember_default(self):
        if self.busy or self.input_path is None: return
        try:
            save_default_video(self.input_path)
            self.log(f"Default startup clip saved: {self.input_path.name}")
        except OSError as exc:
            messagebox.showerror("Default clip",str(exc))

    def restore_default(self):
        if self.busy: return
        try:
            save_default_video(None)
            self.load_default_video()
        except OSError as exc:
            messagebox.showerror("Default clip",str(exc))

    def set_video(self,p):
        if self.busy: return
        self.stop_playback()
        p=Path(p)
        cap=cv2.VideoCapture(str(p)); ok,frame=cap.read(); fps=cap.get(cv2.CAP_PROP_FPS); n=cap.get(cv2.CAP_PROP_FRAME_COUNT); cap.release()
        if not ok:
            messagebox.showerror("Video error",f"Could not decode {p}"); return False
        self.input_path=p; self.path_var.set(p.name); self.result=None
        self.reset_scores(); self.disable_result(); self.duration=n/fps if fps>0 else 0
        self.current_image=frame; self.draw_image(); self.draw_chart(); self.log(f"Video selected: {p.name}")
        return True

    def reset_scores(self):
        self.frame_value.set("--"); self.cum_value.set("--"); self.score_bar["value"]=0
        self.overall_state.set("Waiting for analysis"); self.frame_state.set("No frame analysed yet")
        self.history=[]; self.chart_time=0; self.progress["value"]=0; self.progress_text.set("Ready"); self.draw_chart()

    def disable_result(self):
        for btn in (self.play_btn,self.open_btn,self.export_btn,self.slider): btn.configure(state="disabled")
        self.play_btn.configure(text="Play result"); self.time_label.configure(text="00:00 / 00:00")

    def set_busy(self,busy,analysing=False):
        self.busy=busy
        for w in (self.browse,self.sample,self.save_default_btn,self.reset_default_btn,self.prepare_btn,self.start_btn): w.configure(state="disabled" if busy else "normal")
        for w in (self.model_combo,self.device_combo,self.mode_combo): w.configure(state="disabled" if busy else "readonly")
        self.stop_btn.configure(state="normal" if busy else "disabled")
        self.pause_btn.configure(state="normal" if busy and analysing else "disabled",text="Pause")
        if busy:
            self.info_var.set("Preparing model..." if not analysing else "Model preparation / analysis in progress.")
        else:
            self.refresh_model_controls()

    def launch(self,run):
        if self.busy: return
        if run:
            downloaded,_=self.refresh_model_controls()
            if not downloaded:
                messagebox.showinfo("Model required","Click Download model before starting analysis.",parent=self); return
            if self.input_path is None:
                messagebox.showinfo("Input required","Select a video first."); return
        self.stop_playback(); self.stop_event.clear(); self.pause_event.clear()
        model_id,device,mode,source=self.model_id(),self.device_var.get(),self.mode_var.get(),self.input_path
        if run:
            self.result=None; self.disable_result(); self.reset_scores()
        if run:
            self.run_simulation=(model_id=="demo")
            self.overall_state.set("SIMULATION - waiting for analysis" if self.run_simulation else "Waiting for first scored frame")
        self.set_busy(True,run); self.progress_text.set("Preparing model..."); self.log(f"Preparing {REGISTRY[model_id]['name']}...")
        def notify(s): self.events.put(("log",s))
        def update(item):
            with self.preview_lock: self.latest=item
        def work():
            try:
                key=(model_id,device)
                if self.adapter_key!=key:
                    self.adapter=None; self.adapter_key=None
                    self.adapter=make_adapter(model_id,device,notify,self.stop_event.is_set); self.adapter_key=key
                else: notify("Using already loaded model.")
                if self.stop_event.is_set(): raise Cancelled()
                if run:
                    notify("Processing video locally...")
                    out=RESULTS / (datetime.now().strftime("%Y%m%d_%H%M%S_%f") + "_" + model_id)
                    res=analyse_video(source,self.adapter,mode,out,notify,update,self.stop_event.is_set,self.pause_event.is_set,pace=self.adapter.simulation)
                    self.events.put(("result",res))
                else: self.events.put(("prepared",None))
            except Cancelled: self.events.put(("cancelled",None))
            except Exception as exc:
                trace=traceback.format_exc()
                (DATA/"last_error.log").write_text(trace,encoding="utf-8")
                self.events.put(("error",str(exc)))
            finally: self.events.put(("done",None))
        threading.Thread(target=work,daemon=True).start()

    def toggle_pause(self):
        if self.pause_event.is_set(): self.pause_event.clear(); self.pause_btn.configure(text="Pause"); self.log("Resumed.")
        else: self.pause_event.set(); self.pause_btn.configure(text="Resume"); self.log("Pause requested; current frame will finish first.")

    def stop(self):
        self.stop_event.set(); self.pause_event.clear(); self.stop_btn.configure(state="disabled"); self.log("Stopping after the current operation...")

    def poll(self):
        with self.preview_lock: item=self.latest; self.latest=None
        if item: self.show_update(item)
        while True:
            try: kind,value=self.events.get_nowait()
            except queue.Empty: break
            if kind=="log": self.log(value)
            elif kind=="result": self.finish_result(value)
            elif kind=="prepared": self.progress_text.set("Model ready"); self.log("Model is ready. Click Start analysis to analyse your video.")
            elif kind=="cancelled": self.progress_text.set("Stopped"); self.log("Preparation stopped.")
            elif kind=="error":
                self.progress_text.set("Error — see activity log"); self.log(value); messagebox.showerror("Analysis error",f"{value}\n\nFull traceback: {DATA / 'last_error.log'}")
            elif kind=="done": self.set_busy(False)
        self.after(40,self.poll)

    def show_update(self,x):
        self.current_image=x["image"]; self.draw_image(); self.history=x["history"]; self.duration=x["duration"]; self.chart_time=x["time"]; self.draw_chart()
        self.show_scores(x["frame_display"],x["cumulative_display"],x["valid"],"Live",x["state"],x["simulation"])
        self.progress["value"]=min(100,100*x["frame"]/x["total"]) if x["total"] else 0
        self.progress_text.set(f"Frame {x['frame']:,}/{x['total'] or '?'}  |  valid {x['valid']}/{x['selected']}  |  {x['processing_fps']:.1f} fps  |  {x['state']}")
        self.time_label.configure(text=f"{self.clock(x['time'])} / {self.clock(x['duration'])}")

    @staticmethod
    def percent(v): return "--" if v is None else f"{100*v:.1f}%"
    def show_scores(self,frame,overall,valid,phase,frame_status,simulation=False):
        prefix="SIMULATION | " if simulation else ""
        self.frame_value.set(self.percent(frame)); self.cum_value.set(self.percent(overall))
        self.score_bar["value"]=100*overall if overall is not None else 0
        self.overall_state.set(prefix + (f"{phase} | {valid:,} scored frames" if overall is not None else ("No scored faces" if phase.startswith(("Final", "Partial")) else "No scored faces yet")))
        self.frame_state.set(prefix + ("Highest scoring face" if frame is not None else frame_status))

    @staticmethod
    def clock(v): return f"{int(v)//60:02d}:{int(v)%60:02d}"

    def draw_image(self):
        if self.current_image is None: return
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        if w<5 or h<5: return
        a=self.current_image; ih,iw=a.shape[:2]; ratio=min(w/iw,h/ih)
        im=cv2.resize(a,(max(1,int(iw*ratio)),max(1,int(ih*ratio))),interpolation=cv2.INTER_AREA if ratio<1 else cv2.INTER_LINEAR)
        self.photo=ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB)))
        self.canvas.delete("all"); self.canvas.create_image(w//2,h//2,image=self.photo)

    def draw_chart(self):
        c=self.chart; c.delete("all"); w,h=c.winfo_width(),c.winfo_height()
        if w<100 or h<40: return
        l,r,t,b=46,w-16,10,h-24; duration=max(self.duration,self.chart_time,.001)
        for v in (0,.25,.5,.75,1):
            y=b-(b-t)*v; c.create_line(l,y,r,y,fill="#364557"); c.create_text(l-7,y,text=f"{int(v*100)}%",fill=MUTED,anchor="e",font=("Segoe UI",8))
        for frac in (0,.25,.5,.75,1):
            x=l+(r-l)*frac; c.create_text(x,b+12,text=f"{duration*frac:.1f}s",fill=MUTED,font=("Segoe UI",8))
        for k,col in ((1,ORANGE),(2,BLUE)):
            prev=None
            for row in self.history:
                v=row[k]
                if v is None: prev=None; continue
                xy=(l+(r-l)*min(1,row[0]/duration),b-(b-t)*v)
                if prev: c.create_line(*prev,*xy,fill=col,width=3 if k==2 else 1.5)
                else: c.create_oval(xy[0]-2,xy[1]-2,xy[0]+2,xy[1]+2,fill=col,outline="")
                prev=xy
        x=l+(r-l)*min(1,self.chart_time/duration); c.create_line(x,t,x,b,fill="#c4d2e0",dash=(3,4))

    def finish_result(self,result):
        self.result=result; s=result.summary
        phase="Final video score" if s["status"]=="completed" else "Partial video score"
        # Use the actual last processed frame, even if its preview was skipped.
        self.show_scores(s["last_frame_display"],s["final_display_score"],s["valid_frames"],phase,s["last_frame_state"],s["simulation"])
        self.progress_text.set(f"{s['status'].upper()}  |  {s['processed_frames']} frames  |  {s['valid_frames']}/{s['sampled_frames']} valid samples" + ("  |  SIMULATION" if s["simulation"] else ""))
        if s["status"]=="completed": self.progress["value"]=100
        self.duration=s["duration_s"]; self.chart_time=self.duration; self.draw_chart()
        self.open_btn.configure(state="normal")
        if result.video.exists() and s["processed_frames"]:
            for btn in (self.play_btn,self.export_btn,self.slider): btn.configure(state="normal")
            self.slider.configure(to=max(0,s["processed_frames"]-1)); self.setting_slider=True; self.slider.set(max(0,s["processed_frames"]-1)); self.setting_slider=False
        self.log(f"Results: {result.directory}")
        if not s["valid_frames"]: self.log("No valid face scores: no forensic conclusion available.")

    def toggle_play(self):
        if not self.result or self.busy: return
        if self.playing:
            self.playing=False; self.play_token+=1; self.play_btn.configure(text="Play result"); return
        if self.cap is None:
            self.cap=cv2.VideoCapture(str(self.result.video)); position=int(self.slider.get())
            if position>=self.result.summary["processed_frames"]-1: position=0
            self.cap.set(cv2.CAP_PROP_POS_FRAMES,position)
        self.playing=True; self.play_btn.configure(text="Pause result"); self.play_token+=1; self.play_step(self.play_token)

    def play_step(self,token):
        if token!=self.play_token or not self.playing or self.cap is None: return
        ok,frame=self.cap.read()
        if not ok:
            self.stop_playback(); self.setting_slider=True; self.slider.set(0); self.setting_slider=False; return
        idx=max(0,int(self.cap.get(cv2.CAP_PROP_POS_FRAMES))-1); self.show_play_frame(frame,idx)
        self.after(max(1,int(1000/self.result.summary["source_fps"])),lambda:self.play_step(token))

    def show_play_frame(self,frame,idx):
        # The exported MP4 embeds the graph; show its video area here, keeping the interactive overview below.
        height=self.result.summary["video_height"]; self.current_image=frame[:height]; self.draw_image()
        self.setting_slider=True; self.slider.set(idx); self.setting_slider=False
        t=idx/self.result.summary["source_fps"]; self.chart_time=t; self.draw_chart(); self.time_label.configure(text=f"{self.clock(t)} / {self.clock(self.duration)}")
        # Use the per-frame CSV values during replay (loaded lazily on first seek/play).
        if not hasattr(self.result,"rows"):
            with (self.result.directory/"frames.csv").open(encoding="utf-8",newline="") as f: self.result.rows=list(csv.DictReader(f))
        if idx<len(self.result.rows):
            row=self.result.rows[idx]; parse=lambda x:float(x) if x else None
            last=(idx==self.result.summary["processed_frames"]-1)
            phase=("Final video score" if self.result.summary["status"]=="completed" else "Partial video score") if last else "Video score up to this point"
            self.show_scores(parse(row["frame_display"]),parse(row["cumulative_display"]),int(row["valid_frames"]),phase,"No face" if row["analysed"]=="1" else "Frame not sampled",self.result.summary["simulation"])

    def seek(self,value):
        if self.setting_slider or self.busy or not self.result: return
        if self.cap is None: self.cap=cv2.VideoCapture(str(self.result.video))
        idx=int(float(value)); self.cap.set(cv2.CAP_PROP_POS_FRAMES,idx); ok,frame=self.cap.read()
        if ok: self.show_play_frame(frame,idx)

    def stop_playback(self):
        self.playing=False; self.play_token+=1
        if self.cap is not None: self.cap.release(); self.cap=None
        if hasattr(self,"play_btn"): self.play_btn.configure(text="Play result")

    def open_results(self):
        if not self.result: return
        directory=self.result.directory
        try:
            path=open_folder(directory)
        except (FileNotFoundError, NotADirectoryError) as exc:
            self.log(f"Results folder no longer available: {directory}")
            # Do not silently create an empty folder in place of lost results.
            try:
                root=result_folder(RESULTS)
            except OSError:
                messagebox.showwarning("Results unavailable",f"The results folder could not be found:\n{directory}\n\nRun the analysis again to generate new results.",parent=self)
                return
            if messagebox.askyesno("Results unavailable",f"The folder for this analysis could not be found:\n{directory}\n\nOpen the main results folder instead?",parent=self):
                try:
                    open_folder(root)
                except OSError as err:
                    self.show_folder_error(root,err)
        except OSError as exc:
            self.show_folder_error(directory,exc)
        else:
            self.log(f"Opened results: {path}")

    def show_folder_error(self,directory,exc):
        self.log(f"Could not open results: {exc}")
        try:
            self.clipboard_clear(); self.clipboard_append(str(directory))
            detail="The folder path has been copied to the clipboard. Paste it into File Explorer."
        except tk.TclError:
            detail="Open the folder manually using the path above."
        messagebox.showerror("Could not open results",f"{directory}\n\n{exc}\n\n{detail}",parent=self)

    def export_video(self):
        if not self.result: return
        p=filedialog.asksaveasfilename(defaultextension=".mp4",initialfile="deepfakedad_annotated.mp4",filetypes=[("MP4 video","*.mp4")])
        if p:
            try: shutil.copy2(self.result.video,p); self.log(f"Saved video: {p}")
            except OSError as exc: messagebox.showerror("Export failed",str(exc))

    def close(self):
        if self.busy:
            messagebox.showinfo("Analysis running","Click Stop and wait for the current operation to finish before closing."); return
        self.stop_playback(); self.destroy()
