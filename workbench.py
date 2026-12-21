"""Local desktop interface. Nothing renders until the user starts the queue."""
import os, subprocess, sys, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import pipeline as p

root=tk.Tk();root.title("BrushBeats Video Workbench");root.geometry("1100x760");root.minsize(850,640)
style=ttk.Style();style.theme_use("clam")
style.configure("TFrame",background="#101827");style.configure("TLabel",background="#101827",foreground="#e7eef7",font=("Segoe UI",10));style.configure("Header.TLabel",font=("Segoe UI",23,"bold"),foreground="#8ce7cf");style.configure("TButton",font=("Segoe UI",10),padding=8);style.configure("Treeview",rowheight=31,font=("Segoe UI",10))
root.configure(bg="#101827")
shell=ttk.Frame(root,padding=20);shell.pack(fill="both",expand=True)
ttk.Label(shell,text="BrushBeats  /  Video Workbench",style="Header.TLabel").pack(anchor="w")
ttk.Label(shell,text="Original audio  ·  Age-aware storyboards  ·  Sequential overnight rendering").pack(anchor="w",pady=(2,16))
tabs=ttk.Notebook(shell);tabs.pack(fill="both",expand=True)
create=ttk.Frame(tabs,padding=16);queue=ttk.Frame(tabs,padding=16);tabs.add(create,text="New video");tabs.add(queue,text="Render queue")
wav=tk.StringVar();meta=tk.StringVar();template=tk.StringVar();creative=tk.StringVar();preview=tk.BooleanVar(value=True)
def browse(v,kind):
    file=filedialog.askopenfilename(initialdir=str(p.MUSIC if p.MUSIC.exists() else p.ROOT),filetypes=[(kind,"*.wav" if kind=="WAV" else "*.json"),("All","*.*")])
    if file:
        v.set(file)
        if v is wav:
            side=Path(file).with_suffix(".json")
            meta.set(str(side) if side.exists() else "")
            try:
                t=p.find_template(p.load(side)) if side.exists() else None
                template.set(str(t) if t else "")
            except Exception:template.set("")
for caption,var,kind in [("WAV audio",wav,"WAV"),("Song metadata (optional)",meta,"JSON"),("BrushBeats template (auto-matched if blank)",template,"JSON")]:
    ttk.Label(create,text=caption).pack(anchor="w",pady=(8,2))
    row=ttk.Frame(create);row.pack(fill="x")
    ttk.Entry(row,textvariable=var).pack(side="left",fill="x",expand=True)
    ttk.Button(row,text="Browse",command=lambda v=var,k=kind:browse(v,k)).pack(side="left",padx=(8,0))
ttk.Label(create,text="Illustration style (optional override)").pack(anchor="w",pady=(12,2));ttk.Entry(create,textvariable=creative).pack(fill="x")
ttk.Checkbutton(create,text="10-second draft preview",variable=preview).pack(anchor="w",pady=12)
ttk.Label(create,text="Storyboard is a draft. Timing is estimated, not synchronized to sung words.\nReview all visuals before public use; this is not a clinically validated brushing guide.").pack(anchor="w",pady=6)
def add():
    try:
        path=p.queue(wav.get(),meta.get() or None,template.get() or None,creative.get(),preview.get())
        refresh();tabs.select(queue);tree.selection_set(path.parent.name);details()
    except Exception as e:messagebox.showerror("Cannot plan video",str(e))
ttk.Button(create,text="Create storyboard",command=add).pack(anchor="w",pady=12)
header=ttk.Frame(queue);header.pack(fill="x")
gpu=tk.StringVar()
ttk.Label(header,textvariable=gpu).pack(side="left")
ttk.Button(header,text="Refresh",command=lambda:refresh()).pack(side="right")
cols=("title","age","brush","duration","state","stage");tree=ttk.Treeview(queue,columns=cols,show="headings",height=8)
for k,t,w in zip(cols,["Title","Age","Brush","Seconds","Status","Stage"],[230,80,90,70,95,240]):
    tree.heading(k,text=t);tree.column(k,width=w,minwidth=50)
tree.pack(fill="both",expand=True,pady=(12,8))
note=tk.Text(queue,height=10,wrap="word",bg="#19283a",fg="#e7eef7",font=("Consolas",10),relief="flat");note.pack(fill="both",expand=True)
def selected():
    ids=tree.selection()
    return p.JOBS/ids[0]/"job.json" if ids else None
def details(*_):
    path=selected();note.delete("1.0","end")
    if not path:return
    j=p.load(path)
    note.insert("end",f'{j["title"]}\nActual audio: {j["audio_duration"]:.2f}s | Planned duration: {j["duration"]:.2f}s | Approved: {j["approved"]}\n')
    for w in j["warnings"]:note.insert("end","! "+w+"\n")
    for s in j["scenes"]:note.insert("end",f'{s["start"]:.1f}–{s["end"]:.1f}s  {s["section"]}: {s["prompt"]}\n')
    if j.get("error"):note.insert("end",j["error"])
def refresh():
    old=tree.selection()
    tree.delete(*tree.get_children())
    for path in sorted(p.JOBS.glob("*/job.json"),reverse=True):
        try:
            j=p.load(path);tree.insert("","end",iid=j["id"],values=(j["title"],j["age"],j["brush"],f'{j["duration"]:.1f}',j["status"],j["stage"]))
        except Exception:pass
    if old and tree.exists(old[0]):tree.selection_set(old[0])
    free=p.gpu_free();gpu.set(f"GPU free: {free} MiB   |   "+("Worker lock present" if (p.ROOT/"worker.lock").exists() else "Worker stopped"))
    details()
def approve():
    path=selected()
    if not path:return
    j=p.load(path)
    if j["status"] in ("running","waiting","completed"):return
    if messagebox.askyesno("Approve storyboard","I reviewed the draft prompts and estimated timing. Permit rendering?"):
        j["approved"]=True;j["status"]="queued";j["stage"]="approved";p.save(path,j);refresh()
def open_folder():
    path=selected()
    if path:os.startfile(path.parent)
def edit():
    path=selected()
    if path:
        j=p.load(path)
        if j["status"] in ("running","waiting","completed"):return
        j["approved"]=False;j["stage"]="review after edits";p.save(path,j)
        subprocess.Popen(["notepad.exe",str(path)])
def start():
    if (p.ROOT/"worker.lock").exists():messagebox.showinfo("Queue","Worker already running. If stale, check the log and process before clearing the lock.");return
    if not any(p.load(x).get("approved") and p.load(x)["status"] in ("queued","waiting","failed") for x in p.JOBS.glob("*/job.json")):messagebox.showinfo("Queue","Approve at least one storyboard first.");return
    try:
        import importlib.util
        if not all(importlib.util.find_spec(x) for x in ("torch","diffusers","accelerate","transformers")):raise RuntimeError("Run setup.cmd to install the AI dependencies first.")
        log=open(p.ROOT/"worker.log","a",encoding="utf-8")
        subprocess.Popen([sys.executable,str(p.ROOT/"pipeline.py"),"worker"],cwd=p.ROOT,stdout=log,stderr=log,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0));log.close()
        root.after(700,refresh)
    except Exception as e:messagebox.showerror("Cannot start queue",str(e))
actions=ttk.Frame(queue);actions.pack(fill="x",pady=10)
for title,fn in [("Edit storyboard JSON",edit),("Approve selected",approve),("Open job folder",open_folder),("Start approved queue",start)]:
    ttk.Button(actions,text=title,command=fn).pack(side="left",padx=(0,8))
tree.bind("<<TreeviewSelect>>",details)
def tick():refresh();root.after(8000,tick)
tick();root.mainloop()
