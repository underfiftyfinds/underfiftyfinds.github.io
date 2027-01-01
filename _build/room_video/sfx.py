import numpy as np, wave, sys
n=int(sys.argv[1]); t_end=float(sys.argv[2]); D=float(sys.argv[3]); outp=sys.argv[4]
T0=float(sys.argv[5]) if len(sys.argv)>5 else 1.6
t_rec=float(sys.argv[6]) if len(sys.argv)>6 else None
SR=44100; out=np.zeros(int(SR*D))
def add(sig,t):
    i=int(t*SR); m=min(len(sig),len(out)-i)
    if m>0: out[i:i+m]+=sig[:m]
def pop(f0=420,f1=1400,dur=0.16,vol=0.5):
    t=np.arange(int(SR*dur))/SR; f=f0+(f1-f0)*np.exp(-t*40); ph=2*np.pi*np.cumsum(f)/SR; return vol*np.sin(ph)*np.exp(-t*22)
def thud(dur=0.18,vol=0.55):
    t=np.arange(int(SR*dur))/SR; f=140*np.exp(-t*8)+60; ph=2*np.pi*np.cumsum(f)/SR; return vol*np.sin(ph)*np.exp(-t*20)
def chime(freqs,dur=0.9,vol=0.22,gap=0.07):
    s=np.zeros(int(SR*(dur+gap*len(freqs))))
    for k,f in enumerate(freqs):
        t=np.arange(int(SR*dur))/SR; tone=(np.sin(2*np.pi*f*t)+0.3*np.sin(4*np.pi*f*t))*np.exp(-t*4); i=int(k*gap*SR); s[i:i+len(tone)]+=vol*tone
    return s
def whoosh(dur=0.5,vol=0.12):
    m=int(SR*dur); noise=np.random.default_rng(1).standard_normal(m); env=np.sin(np.linspace(0,np.pi,m))**2; k=np.ones(40)/40; return vol*np.convolve(noise,k,'same')*env*3
STEP=1.75
if T0>1: add(whoosh(),0.05)
for k in range(n):
    s=T0+k*STEP; add(whoosh(0.35,0.08),s); add(thud(),s+0.18); add(pop(),s+0.45); add(pop(700,1900,0.1,0.25),s+0.5)
add(chime([523.25,659.25,783.99,1046.5]),T0+STEP*n+0.2)
add(whoosh(0.5,0.1),t_end-0.1);
if t_rec: add(whoosh(0.4,0.1),t_rec-0.05); add(pop(500,1600,0.14,0.35),t_rec+0.3); add(chime([1046.5,1318.5],0.5,0.14,0.05),t_rec+0.55)
add(chime([783.99,1046.5],0.8,0.18),t_end+0.25)
out=out/max(1e-9,np.abs(out).max())*0.85; out[-int(SR*0.12):]*=np.linspace(1,0,int(SR*0.12))
with wave.open(outp,'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out*32767).astype(np.int16).tobytes())
