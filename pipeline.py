"""Local BrushBeats video pipeline. Visuals are generated independently of audio."""
import argparse, hashlib, json, math, os, shutil, subprocess, sys, time, uuid
from pathlib import Path
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parent
JOBS=ROOT/"jobs"
MUSIC=ROOT.parent/"music.gen.01"/"MiniMax-Music3"/"outputs"
TEMPLATES=ROOT.parent/"BrushBeats"/"brushbeats-lyrics"/"templates"
MODEL="stable-diffusion-v1-5/stable-diffusion-v1-5"
def now(): return datetime.now(timezone.utc).isoformat()
def load(p): return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def save(p,obj):
    p=Path(p); p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+".tmp"); tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding="utf-8"); tmp.replace(p)
def run(args):
    return subprocess.run([str(a) for a in args],check=True,capture_output=True,text=True).stdout
def probe(p):
    return json.loads(run(["ffprobe","-v","error","-show_format","-show_streams","-of","json",p]))
def digest(p):
    with open(p,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def find_template(meta):
    tid=meta.get("brushbeats",{}).get("template_id") or meta.get("template_id")
    if tid and TEMPLATES.exists():
        for p in TEMPLATES.glob("*/*.json"):
            if load(p).get("template_id")==tid: return p
    return None
def queue(wav,meta_path=None,template_path=None,style="",preview=False):
    wav=Path(wav).resolve()
    if not wav.is_file(): raise ValueError("Choose an existing WAV.")
    mp=Path(meta_path) if meta_path else wav.with_suffix(".json")
    meta=load(mp) if mp.is_file() else {}
    tp=Path(template_path) if template_path else find_template(meta)
    template=load(tp) if tp and tp.is_file() else {}
    bb=meta.get("brushbeats",{})
    age=template.get("age_range") or bb.get("age_range") or "adult/general"
    brush=template.get("toothbrush_type") or bb.get("type") or "unspecified"
    actual=float(probe(wav)["format"]["duration"])
    if actual<=0: raise ValueError("Audio has no duration")
    duration=min(actual,10) if preview else actual
    title=meta.get("title") or template.get("title") or wav.stem
    young=template.get("age_min",99)<=4 or str(age).startswith(("0","3"))
    style=style.strip() or ("soft watercolor storybook, friendly moon and little star mascot, pastel blue and peach, gentle rounded shapes" if young else "warm modern illustrated music video, vibrant clean colors, cinematic lighting, consistent friendly star mascot")
    subject="caregiver and tiny child in a cozy home, caregiver holds a "+brush+" toothbrush away from mouth" if young else "age-appropriate person with a "+brush+" toothbrush held at the bathroom sink, no mouth contact"
    if brush=="unspecified": subject="friendly mascot next to a toothbrush cup"
    motifs=[subject+", preparing for a calm routine","little star mascot floating among soft bubbles, gentle curved shapes","friendly moon and stars reflected in a bathroom mirror","colorful abstract rhythmic circles and soft flowing shapes","toothbrush resting beside a cup with a smiling star mascot","clean sink and cozy warm light, star and moon saying goodbye"]
    sections=template.get("timing") or []
    if not sections: sections=[{"section":s,"phase":"illustration","start_seconds":i,"end_seconds":i+1} for i,s in enumerate(["Intro","Verse","Chorus","Verse","Bridge","Outro"])]
    span=max(float(s["end_seconds"]) for s in sections)
    scenes=[]
    for i,s in enumerate(sections):
        start=float(s["start_seconds"])/span*duration; end=float(s["end_seconds"])/span*duration
        if end<=start: continue
        scenes.append({"id":i+1,"start":round(start,6),"end":round(end,6),"section":s.get("section",""),"phase":s.get("phase",""),"prompt":f"{style}, {motifs[i%len(motifs)]}, age audience {age}, {brush} toothbrush, widescreen composition, no writing, no letters, no dental close-up","seed":int(meta.get("generation",{}).get("seed") or 7)+i})
    warnings=["Storyboard timing is estimated from template sections; not lyric-aligned or clinically validated. Visuals must be reviewed for age and dental safety. No demonstrated brushing technique."]
    if template.get("requires_device_age_verification") or bb.get("requires_device_age_verification"): warnings.append("Conditional electric template: caregiver must verify device age suitability before any instructional or public use.")
    if template.get("explicit_clinician_approval_required_for_selection") or bb.get("requires_clinician_clearance"): warnings.append("Conditional template: clinician clearance is required before use as guidance.")
    requested=template.get("target_song_duration_seconds") or meta.get("generation",{}).get("requested_duration_seconds")
    if requested and abs(actual-float(requested))>2: warnings.append(f"Actual audio {actual:.2f}s differs from requested {requested}s. Do not use as a timed brushing guide without review.")
    if not tp: warnings.append("No matching BrushBeats template; generic visual plan.")
    if preview: warnings.append("10-second draft preview only; not a full routine.")
    jid=datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]
    job={"id":jid,"created":now(),"status":"queued","stage":"awaiting approval","title":title,"wav":str(wav),"wav_sha256":digest(wav),"metadata":str(mp) if mp.is_file() else None,"template":str(tp) if tp else None,"age":age,"brush":brush,"duration":duration,"audio_duration":actual,"requested_duration":requested,"style":style,"model":MODEL,"width":768,"height":432,"fps":24,"preview":preview,"warnings":warnings,"scenes":scenes,"lyrics":meta.get("lyrics") or template.get("lyrics"),"approved":False}
    save(JOBS/jid/"job.json",job); return JOBS/jid/"job.json"
def gpu_free():
    try:return int(run(["nvidia-smi","--query-gpu=memory.free","--format=csv,noheader,nounits"]).splitlines()[0])
    except Exception:return 0
def render(path, mock=False):
    path=Path(path); job=load(path); folder=path.parent
    if not job.get("approved"):raise ValueError("Approve storyboard before rendering.")
    if digest(job["wav"])!=job["wav_sha256"]:raise ValueError("WAV changed after planning.")
    scenes=job["scenes"]; duration=float(job["duration"]); cursor=0
    for s in scenes:
        if abs(float(s["start"])-cursor)>0.01 or float(s["end"])<=cursor:raise ValueError("Storyboard gaps or overlaps")
        cursor=float(s["end"])
    if abs(cursor-duration)>0.01:raise ValueError("Storyboard does not cover audio duration")
    def stage(name,status="running"): job.update(stage=name,status=status,updated=now());save(path,job)
    started=time.monotonic(); stage("starting")
    try:
        if not mock:
            while gpu_free()<5500:
                stage("waiting for at least 5500 MiB free GPU memory","waiting");time.sleep(60)
            stage("loading diffusion model")
            os.environ.setdefault("HF_HOME",str(ROOT/"model-cache"))
            import torch
            from diffusers import StableDiffusionPipeline
            pipe=StableDiffusionPipeline.from_pretrained(job["model"],torch_dtype=torch.float16)
            pipe.enable_model_cpu_offload()
            pipe.enable_attention_slicing()
        for i,s in enumerate(scenes):
            image=folder/f"scene-{i+1:02d}.png"; sig=hashlib.sha256(json.dumps([job["model"],job["width"],job["height"],s["prompt"],s["seed"],mock],sort_keys=True).encode()).hexdigest()
            stamp=image.with_suffix(".sha256")
            stage(f"scene {i+1}/{len(scenes)}")
            if not(image.is_file() and stamp.is_file() and stamp.read_text()==sig):
                if mock:
                    colors=["0x182443","0x33556b","0x794e69"]
                    run(["ffmpeg","-y","-f","lavfi","-i",f"color=c={colors[i%3]}:s=768x432","-frames:v","1","-threads","1",image])
                else:
                    result=pipe(s["prompt"],negative_prompt="text, logo, distorted hands, distorted teeth, frightening, medical closeup",width=job["width"],height=job["height"],num_inference_steps=25,guidance_scale=7.0,generator=torch.Generator(device="cpu").manual_seed(s["seed"]))
                    if result.nsfw_content_detected and result.nsfw_content_detected[0]:raise ValueError("Safety filter flagged a generated image; review prompt.")
                    result.images[0].save(image)
                stamp.write_text(sig)
        if not mock:
            del pipe;torch.cuda.empty_cache()
        clips=[]; fps=int(job["fps"]); prior=0
        for i,s in enumerate(scenes):
            stage(f"assembling clip {i+1}/{len(scenes)}")
            endframe=math.ceil(float(s["end"])*fps-1e-7); frames=endframe-prior; prior=endframe
            clip=folder/f"clip-{i+1:02d}.mp4"
            vf=f"scale=1536:864,zoompan=z='min(1.07,1+0.0003*on)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s=1280x720:fps={fps},format=yuv420p"
            run(["ffmpeg","-y","-i",folder/f"scene-{i+1:02d}.png","-vf",vf,"-frames:v",frames,"-c:v","libx264","-preset","fast","-crf","20","-an",clip]);clips.append(clip)
        manifest=folder/"concat.txt"; manifest.write_text("\n".join("file '"+p.name+"'" for p in clips),encoding="utf-8")
        stage("muxing original audio")
        output=folder/("preview-test.mp4" if mock else "video.mp4")
        temp=folder/"rendering.mp4"
        run(["ffmpeg","-y","-f","concat","-safe","0","-i",manifest,"-i",job["wav"],"-map","0:v:0","-map","1:a:0","-t",str(duration),"-c:v","copy","-c:a","aac","-b:a","256k","-movflags","+faststart",temp])
        info=probe(temp); measured=float(info["format"]["duration"])
        if abs(measured-duration)>0.15 or not {"video","audio"}.issubset({s["codec_type"] for s in info["streams"]}):raise RuntimeError("Output failed duration/stream checks")
        temp.replace(output);job.update(output=str(output),output_duration=measured,elapsed_seconds=round(time.monotonic()-started,2),test_only=mock,review_required=True)
        stage("complete - human review required","completed")
    except Exception as e:
        job["error"]=str(e)
        if isinstance(e,subprocess.CalledProcessError):job["error"]+= "\n"+str(e.stderr)[-6000:]
        stage("failed","failed");raise
def worker():
    lock=ROOT/"worker.lock"
    try: fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:raise SystemExit("Worker already running; remove stale lock only after confirming process has exited.")
    try:
        os.write(fd,str(os.getpid()).encode());os.close(fd)
        for p in sorted(JOBS.glob("*/job.json")):
            j=load(p)
            if j["status"] in ("queued","waiting","failed") and j.get("approved"):
                try:render(p)
                except Exception as e:print(e,flush=True)
    finally:lock.unlink(missing_ok=True)
if __name__=="__main__":
    ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest="cmd",required=True)
    q=sub.add_parser("queue");q.add_argument("wav");q.add_argument("--metadata");q.add_argument("--template");q.add_argument("--preview",action="store_true")
    r=sub.add_parser("render");r.add_argument("job");r.add_argument("--mock",action="store_true")
    sub.add_parser("worker");args=ap.parse_args()
    if args.cmd=="queue": print(queue(args.wav,args.metadata,args.template,preview=args.preview))
    elif args.cmd=="render":render(args.job,args.mock)
    else:worker()
