import json,sys,subprocess,soundfile as sf,numpy as np
sys.path.insert(0,'/home/claude/tts')
from kokoro_onnx import Kokoro
k=Kokoro("/home/claude/tts/kokoro-v1.0.onnx","/home/claude/tts/voices-v1.0.bin")
voice=sys.argv[1] if len(sys.argv)>1 else "am_adam"; speed=float(sys.argv[2]) if len(sys.argv)>2 else 1.1
S=json.load(open('scripts.json')); ONLY=sys.argv[3:] ; out=json.load(open('timing.json')) if ONLY else {}
GAP=0.22; START=0.15
for vid,lines in S.items():
    if ONLY and vid not in ONLY: continue
    t=START; segs=[]; audio=[]
    for i,l in enumerate(lines):
        a,sr=k.create(l,voice=voice,speed=speed,lang="en-us")
        # trim leading/trailing silence
        idx=np.where(np.abs(a)>0.01)[0]; a=a[max(0,idx[0]-200):idx[-1]+800] if len(idx) else a
        d=len(a)/sr; sf.write(f'{vid}_{i}.wav',a,sr); segs.append({"text":l,"start":round(t,3),"dur":round(d,3)}); t+=d+GAP
    out[vid]={"lines":segs,"end":round(t,3),"sr":sr}
json.dump(out,open('timing.json','w'),indent=1)
for v in out: print(v, out[v]['end'], [round(s['dur'],2) for s in out[v]['lines']])
