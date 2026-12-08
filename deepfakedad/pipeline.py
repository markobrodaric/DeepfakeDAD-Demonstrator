"""Shared, model-independent video processing and streaming aggregation."""
from dataclasses import dataclass
from pathlib import Path
import csv
import json
import math
import time
from datetime import datetime
import cv2
import numpy as np
from .model_manager import Cancelled, check_cancel
from .adapters.base import sigmoid
from . import __version__


@dataclass
class RunningScore:
    count: int = 0
    raw: float = 0.0
    @property
    def display(self):
        return sigmoid(self.raw) if self.count else None

    def add(self, scores):
        if not scores:
            return None, None
        if any(not math.isfinite(s.raw) or not math.isfinite(s.display) or not 0 <= s.display <= 1 for s in scores):
            raise ValueError("Model produced invalid scores.")
        raw = max(s.raw for s in scores)
        self.count += 1
        self.raw += (raw - self.raw) / self.count
        return raw, sigmoid(raw)


def select_faces(rgb, boxes, image_size):
    """HCSI reference protocol: 12.5% margin, retain faces >= half largest area."""
    h, w = rgb.shape[:2]
    valid = []
    for box in boxes:
        if len(box) != 4:
            continue
        x0,y0,x1,y1 = map(float, box)
        if not all(map(math.isfinite, (x0,y0,x1,y1))) or x1 <= x0 or y1 <= y0 or x1 <= 0 or y1 <= 0 or x0 >= w or y0 >= h:
            continue
        dx,dy = (x1-x0)*.125, (y1-y0)*.125
        crop = rgb[max(0,int(y0-dy)):min(h,int(y1+dy)+1), max(0,int(x0-dx)):min(w,int(x1+dx)+1)]
        if crop.size:
            valid.append((tuple(map(int, (x0,y0,x1,y1))), (x1-x0)*(y1-y0), crop))
    if not valid:
        return [], []
    largest = max(a for _,a,_ in valid)
    kept = [(box, cv2.resize(crop, (image_size,image_size))) for box,a,crop in valid if a >= largest / 2]
    return [b for b,_ in kept], [c for _,c in kept]


def sample_indices(total, mode):
    if mode == "Research (32 frames)":
        if total <= 0:
            raise ValueError("Research mode requires a video with a known frame count.")
        return set(np.linspace(0,total-1,num=32,endpoint=True,dtype=int).tolist())
    if mode == "Every 5th frame":
        return None
    if mode == "Every frame":
        return None
    raise ValueError(f"Unknown analysis mode: {mode}")


def is_sampled(idx, mode, indices):
    if indices is not None:
        return idx in indices
    return idx % 5 == 0 if mode == "Every 5th frame" else True


def stamp(im, text, xy, color=(235,235,235), size=.62, thickness=1):
    cv2.putText(im,text,xy,cv2.FONT_HERSHEY_SIMPLEX,size,color,thickness,cv2.LINE_AA)


def annotate(frame, all_boxes, kept, scores, model_name, status, idx, fps):
    h,w = frame.shape[:2]
    out = frame.copy()
    scale = max(.45,min(.9,w/1000))
    used = {b:s for b,s in zip(kept,scores)}
    for box in all_boxes:
        if len(box) != 4 or not all(math.isfinite(float(x)) for x in box):
            continue
        b = tuple(map(int,box))
        x0,y0,x1,y1 = b
        if x1 <= x0 or y1 <= y0:
            continue
        s = used.get(b)
        # No threshold-based real/fake assertion: colour only reflects the display score.
        color = (160,160,160) if s is None else (70,180,245) if s.display >= .5 else (220,185,75)
        cv2.rectangle(out,(x0,y0),(x1,y1),color,2,cv2.LINE_AA)
        label = "Excluded (small)" if s is None else f"Fake score {100*s.display:.1f}%"
        (tw,th),_ = cv2.getTextSize(label,cv2.FONT_HERSHEY_SIMPLEX,scale,1)
        xx=max(0,min(w-tw-8,x0)); yy=max(th+7,y0)
        cv2.rectangle(out,(xx,yy-th-7),(xx+tw+8,yy+3),(18,24,33),-1)
        stamp(out,label,(xx+4,yy-3),color,scale)
    cv2.rectangle(out,(0,0),(w,min(37,h)),(19,25,34),-1)
    stamp(out,f"{model_name} | {status} | {idx/fps:.2f} s",(8,min(25,h-2)),(242,245,249),scale)
    return out


def plot_panel(width, history, duration, current, running, simulation):
    # Render a graph into the exported video; graph grows with analysed time.
    height = 226
    p = np.full((height,width,3),(25,31,42),dtype=np.uint8)
    left,right,top,bottom = 55,width-18,55,176
    if right <= left:
        return p
    stamp(p,"DEEPFAKE SCORE OVER TIME  |  " + ("SIMULATION" if simulation else "NOT A PROBABILITY"),(12,23),(230,235,242),.47)
    stamp(p,"Current frame",(55,43),(90,175,250),.44)
    stamp(p,"Overall video",(max(174,width//2),43),(238,194,88),.44)
    for y in (0,.25,.5,.75,1):
        yp = int(bottom-(bottom-top)*y)
        cv2.line(p,(left,yp),(right,yp),(62,72,88),1)
        stamp(p,f"{int(y*100)}%",(8,yp+4),(166,178,195),.38)
    end = max(duration, current, .001)
    for frac in (0,.25,.5,.75,1):
        x = int(left+(right-left)*frac)
        stamp(p,f"{end*frac:.1f}s",(max(0,min(width-45,x-13)),bottom+17),(166,178,195),.36)
    # Bound drawing cost; keep a recent point per horizontal pixel.
    cols = {}
    step = max(1, math.ceil(len(history) / 1600))
    sampled = history[::step]
    if history and sampled[-1] != history[-1]: sampled.append(history[-1])
    for t, f, c in sampled:
        x = int(left+(right-left)*min(1,t/end))
        cols[x] = (f,c)
    for k,color in ((0,(90,175,250)),(1,(238,194,88))):
        prev=None
        for x,vals in cols.items():
            v=vals[k]
            if v is None:
                prev=None
                continue
            y=int(bottom-(bottom-top)*v)
            if prev is None:
                cv2.circle(p,(x,y),2,color,-1)
            else:
                cv2.line(p,prev,(x,y),color,2,cv2.LINE_AA)
            prev=(x,y)
    x=int(left+(right-left)*min(1,current/end))
    cv2.line(p,(x,top),(x,bottom),(125,135,150),1)
    summary = f"Overall deepfake score: {running.display*100:.1f}% | {running.count} scored frames" if running.count else "No scored faces yet"
    stamp(p,summary,(12,215),(228,234,242),.43)
    return p


class AnalysisResult:
    def __init__(self, directory, summary):
        self.directory = Path(directory).resolve()
        self.summary = summary
        self.video = self.directory / "annotated.mp4"


def analyse_video(source, adapter, mode, directory, notify=lambda s:None, update=lambda x:None, cancelled=lambda:False, paused=lambda:False, pace=False):
    source, directory = Path(source), Path(directory).expanduser().resolve()
    directory.mkdir(parents=True,exist_ok=False)
    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        cap.release()
        raise RuntimeError(f"Could not open video: {source}")
    total = max(0,int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    fps_assumed = not math.isfinite(fps) or fps <= 0
    if fps_assumed:
        fps=25.0
    writer=None
    score=RunningScore()
    history=[]
    idx=0; selected=0; faces_total=0; detected_total=0; out_w=out_h=0
    start=time.monotonic(); last_update=0; status="completed"
    error=None
    last_frame_display=None; last_frame_state="No frame analysed"
    try:
        indices=sample_indices(total,mode)
        with (directory/"frames.csv").open("w",newline="",encoding="utf-8") as f:
            fields=["frame","time_s","analysed","detected_faces","scored_faces","frame_raw","frame_display","cumulative_raw","cumulative_display","valid_frames","faces_json"]
            csvout=csv.DictWriter(f,fieldnames=fields); csvout.writeheader()
            while True:
                check_cancel(cancelled)
                while paused():
                    check_cancel(cancelled); time.sleep(.05)
                frame_start=time.monotonic()
                ok,frame=cap.read()
                if not ok or frame is None:
                    if total and idx < total:
                        status="incomplete_decode"
                    break
                sampled=is_sampled(idx,mode,indices)
                all_boxes=[]; kept=[]; scores=[]; raw=None; display=None
                if sampled:
                    selected+=1
                    rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
                    all_boxes=adapter.detect(rgb)
                    kept,crops=select_faces(rgb,all_boxes,adapter.image_size)
                    if crops:
                        scores=adapter.predict(crops,idx)
                        if len(scores)!=len(crops):
                            raise RuntimeError("Adapter returned wrong number of face scores.")
                    raw,display=score.add(scores)
                    faces_total+=len(scores); detected_total+=len(all_boxes)
                    # No valid faces -> gap in frame curve; cumulative is unchanged.
                    history.append((idx/fps,display,score.display if score.count else None))
                state="Analysed" if scores else "No valid face" if sampled else "Not analysed"
                last_frame_display=display; last_frame_state=state
                annotated=annotate(frame,all_boxes,kept,scores,adapter.name,state,idx,fps)
                if writer is None:
                    h,w=annotated.shape[:2]
                    factor=min(1.,1280/w,720/h)
                    # Ensure even dimensions for MP4 and a readable graph.
                    out_w=max(480,int(w*factor)//2*2)
                    out_h=max(2,int(h*out_w/w)//2*2)
                    writer=cv2.VideoWriter(str(directory/"annotated.mp4"),cv2.VideoWriter_fourcc(*"mp4v"),fps,(out_w,out_h+226))
                    if not writer.isOpened():
                        raise RuntimeError("Cannot create MP4 video (OpenCV mp4v codec).")
                view=cv2.resize(annotated,(out_w,out_h))
                panel=plot_panel(out_w,history,total/fps if total else 0,idx/fps,score,adapter.simulation)
                writer.write(np.vstack((view,panel)))
                faces=[{"bbox":b,"raw":s.raw,"display":s.display} for b,s in zip(kept,scores)]
                csvout.writerow(dict(frame=idx,time_s=round(idx/fps,6),analysed=int(sampled),detected_faces=len(all_boxes),scored_faces=len(scores),frame_raw=raw,frame_display=display,cumulative_raw=score.raw if score.count else None,cumulative_display=score.display if score.count else None,valid_frames=score.count,faces_json=json.dumps(faces)))
                now=time.monotonic()
                if now-last_update>=.065 or idx==0 or idx+1==total:
                    # Limit copied history to a bounded chart payload; CSV stores every frame.
                    step=max(1,math.ceil(len(history)/1000))
                    shown=history[::step]
                    if history and shown[-1]!=history[-1]: shown.append(history[-1])
                    update(dict(image=view.copy(),frame=idx+1,total=total,time=idx/fps,duration=total/fps if total else 0,frame_display=display,frame_raw=raw,cumulative_display=score.display if score.count else None,cumulative_raw=score.raw if score.count else None,valid=score.count,selected=selected,faces=len(scores),history=shown,state=state,processing_fps=(idx+1)/max(now-start,.001),simulation=adapter.simulation))
                    last_update=now
                idx+=1
                if pace:
                    time.sleep(max(0,1/fps-(time.monotonic()-frame_start)))
    except Cancelled:
        status="stopped"
    except Exception as exc:
        status="failed"; error=exc
    finally:
        cap.release()
        if writer is not None: writer.release()
    if idx==0 and status=="completed":
        status="failed"; error=RuntimeError("Video contains no decodable frames.")
    summary=dict(app_version=__version__,status=status,source=str(source),model=adapter.name,simulation=adapter.simulation,device=adapter.device,mode=mode,model_metadata=adapter.metadata,source_fps=fps,fps_assumed=fps_assumed,expected_frames=total,processed_frames=idx,sampled_frames=selected,valid_frames=score.count,detected_faces=detected_total,scored_faces=faces_total,final_raw_score=score.raw if score.count else None,final_display_score=score.display if score.count else None,last_frame_display=last_frame_display,last_frame_state=last_frame_state,reference_no_face_fallback=0.5 if not score.count and not adapter.simulation else None,display_mapping="sigmoid_of_mean_raw_score",display_note="Frame display = sigmoid(max face raw score). Overall display = sigmoid(mean of per-frame maximum raw scores), not a calibrated probability. Raw score is retained for evaluation.",duration_s=idx/fps,elapsed_s=time.monotonic()-start,video_width=out_w,video_height=out_h,output_audio=False,error=str(error) if error else None,created_at=datetime.now().isoformat(timespec="seconds"))
    (directory/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False),encoding="utf-8")
    if error:
        raise RuntimeError(f"{error}\nPartial output: {directory}") from error
    notify(f"Analysis {status}: {score.count} valid / {selected} sampled frames.")
    return AnalysisResult(directory,summary)
