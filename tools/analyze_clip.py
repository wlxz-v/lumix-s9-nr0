#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_clip.py - one-shot ffprobe + temporal-noise analyzer for a PANA .MOV clip.
Usage: python analyze_clip.py CLIP.MOV [BASELINE.MOV]
Outputs bitrate/res/dur + temporal block-median std (1024^2 textured window, 20 real frames,
fps passthrough). If BASELINE given, prints temporal-noise ratio vs it.
"""
import sys, os, subprocess, glob, tempfile, hashlib, json
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
FFDIR=os.environ.get("FFMPEG_DIR") or ""  # 留空则自动在 PATH 中查找 ffmpeg/ffprobe
FF=os.path.join(FFDIR,"ffmpeg.exe"); FP=os.path.join(FFDIR,"ffprobe.exe")
CW=1024; stride=128; NF=20
def probe(path):
    out=subprocess.run([FP,"-v","error","-select_streams","v:0","-show_entries",
        "stream=width,height,r_frame_rate,bit_rate,codec_name,pix_fmt:format=duration,bit_rate",
        "-of","json",path],capture_output=True,text=True).stdout
    j=json.loads(out); s=j["streams"][0]; f=j.get("format",{})
    vb=s.get("bit_rate")
    return dict(w=s["width"],h=s["height"],fps=s.get("r_frame_rate"),codec=s.get("codec_name"),
               pix=s.get("pix_fmt"), vbit=int(vb) if vb else None,
               dur=float(f.get("duration",0)), cbit=f.get("bit_rate"))
def best_window(gray):
    H,W=gray.shape; g=gray.astype(np.float64)
    ii=np.pad(g,((1,0),(1,0))).cumsum(0).cumsum(1); ii2=np.pad(g*g,((1,0),(1,0))).cumsum(0).cumsum(1)
    best=None
    for y in range(0,H-CW+1,stride):
        for x in range(0,W-CW+1,stride):
            s=ii[y+CW,x+CW]-ii[y,x+CW]-ii[y+CW,x]+ii[y,x]
            s2=ii2[y+CW,x+CW]-ii2[y,x+CW]-ii2[y+CW,x]+ii2[y,x]
            n=CW*CW; mean=s/n; var=s2/n-mean*mean; std=max(var,0)**0.5
            sub=g[y:y+CW,x:x+CW]; sat=float(((sub>250)|(sub<5)).mean())
            if 50<=mean<=200 and sat<0.05 and (best is None or std>best[0]):
                best=(std,x,y,mean)
    return best
def blockmed(m,bs=32):
    H,W=m.shape; hb=H//bs; wb=W//bs
    bm=m[:hb*bs,:wb*bs].reshape(hb,bs,wb,bs).mean(axis=(1,3))
    return float(np.median(bm)), float(np.percentile(bm,10)), float(np.percentile(bm,90))
def analyze(path,label,force_win=None):
    pr=probe(path)
    tmp=tempfile.mkdtemp(prefix="ac_")
    # still for window picking
    still=os.path.join(tmp,"s.png")
    subprocess.run([FF,"-y","-ss","2.0","-i",path,"-frames:v","1",still],
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
    gray=np.asarray(Image.open(still).convert("L"))
    if force_win is not None:
        x,y=force_win
    else:
        bw=best_window(gray)
        if bw is None:  # fall back to center
            H,W=gray.shape; x=(W-CW)//2; y=(H-CW)//2
        else:
            _,x,y,_=bw
    outd=os.path.join(tmp,"f"); os.makedirs(outd)
    subprocess.run([FF,"-y","-ss","1.0","-i",path,"-vf",f"crop={CW}:{CW}:{x}:{y},format=gray",
                    "-frames:v",str(NF),"-fps_mode","passthrough",os.path.join(outd,"f%03d.png")],
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
    files=sorted(glob.glob(outd+"/*.png"))
    hs=[hashlib.md5(open(f,'rb').read()).hexdigest() for f in files]
    arr=np.stack([np.asarray(Image.open(f).convert("L"),dtype=np.float64) for f in files],0)
    det=arr-arr.mean(axis=(1,2))[:,None,None]
    bm,p10,p90=blockmed(det.std(axis=0))
    r=dict(label=label,file=os.path.basename(path),w=pr["w"],h=pr["h"],fps=pr["fps"],
           codec=pr["codec"],pix=pr["pix"],vbit=pr["vbit"],dur=round(pr["dur"],2),
           frames=len(files),unique=len(set(hs)),win=[x,y],
           tstd_blkmed=round(bm,3),p10=round(p10,3),p90=round(p90,3))
    return r
def main():
    if len(sys.argv)<2:
        print("usage: analyze_clip.py CLIP.MOV [BASELINE.MOV]"); sys.exit(2)
    clip=sys.argv[1]; base=sys.argv[2] if len(sys.argv)>2 else None
    rb=None
    if base:
        rb=analyze(base,"BASELINE")           # baseline first -> its textured window
        rc=analyze(clip,"CLIP",force_win=rb["win"])  # clip measured on SAME window
    else:
        rc=analyze(clip,"CLIP")
    print(json.dumps({k:rc[k] for k in ["label","file","w","h","fps","codec","pix","vbit","dur","frames","unique","win","tstd_blkmed","p10","p90"]},indent=2))
    if rb is not None:
        ratio=rc["tstd_blkmed"]/rb["tstd_blkmed"] if rb["tstd_blkmed"] else float('inf')
        print("BASELINE:",json.dumps({k:rb[k] for k in ["file","vbit","tstd_blkmed","win"]}))
        print("==> temporal-noise ratio CLIP/BASELINE = %.3f  (vbit CLIP/BASE = %.3f)"%(
            ratio, (rc["vbit"]/rb["vbit"]) if (rc["vbit"] and rb["vbit"]) else float('nan')))
        print("    true 0%% NR expects: ratio tstd > 1.0, unique~%.0f, vbit >= baseline" % NF)

if __name__ == "__main__":
    main()
