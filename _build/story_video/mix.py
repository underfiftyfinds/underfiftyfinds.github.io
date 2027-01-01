import json,sys,numpy as np,soundfile as sf,wave
v=sys.argv[1];SR=24000
T=json.load(open('timing.json'))[v];E=json.load(open(f'ev_{v}.json'))
out=np.zeros(int(SR*E['DUR'])+SR)
def add(sig,t,g=1.0):
    i=int(t*SR);m=min(len(sig),len(out)-i)
    if m>0: out[i:i+m]+=g*sig[:m]
tt=lambda d:np.arange(int(SR*d))/SR
def pop(f0=420,f1=1400,d=0.16,vol=0.5):t=tt(d);f=f0+(f1-f0)*np.exp(-t*40);return vol*np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*22)
def thud(d=0.18,vol=0.55):t=tt(d);f=140*np.exp(-t*8)+60;return vol*np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*20)
def chime(fs,d=0.9,vol=0.22,gap=0.07):
    s=np.zeros(int(SR*(d+gap*len(fs))))
    for k,f in enumerate(fs):t=tt(d);x=(np.sin(2*np.pi*f*t)+0.3*np.sin(4*np.pi*f*t))*np.exp(-t*4);i=int(k*gap*SR);s[i:i+len(x)]+=vol*x
    return s
def whoosh(d=0.4,vol=0.1):n=int(SR*d);x=np.random.default_rng(1).standard_normal(n);env=np.sin(np.linspace(0,np.pi,n))**2;return vol*np.convolve(x,np.ones(30)/30,'same')*env*3
def buzzer(d=0.5,vol=0.35):t=tt(d);x=np.sign(np.sin(2*np.pi*110*t))*0.6+np.sign(np.sin(2*np.pi*116*t))*0.4;return vol*x*np.minimum(1,(d-t)*12)
def kaching():return np.concatenate([pop(900,2400,0.08,0.4),chime([1318.5,1568,2093],0.6,0.18,0.04)])
SFX=0.55
for e in E['EV']:
    add(whoosh(0.3,0.08),e['t'],SFX);add(thud(),e['t']+0.18,SFX);add(pop(),e['t']+0.45,SFX)
    if e.get('remove'): add(whoosh(0.4,0.14),e['remove'],SFX)
L=T['lines']
if v=='over': add(buzzer(),L[5]['start']-0.05,SFX); add(kaching(),L[8]['start'],SFX)
if v=='compare': add(kaching(),L[3]['start'],SFX); add(chime([523.25,659.25,783.99]),L[5]['start']+1.0,SFX)
if v=='found': add(chime([523.25,659.25,783.99,1046.5],1.2,0.25),L[6]['start'],SFX)
add(whoosh(0.5,0.1),E['T_END']-0.1,SFX); add(chime([783.99,1046.5],0.8,0.18),E['T_END']+0.25,SFX)
if v=='fixes':
    for key,dt in [('hamper',0.55),('caddy',0.55),('door',0.55)]:
        e=[x for x in E['EV'] if x['key']==key][0]
        for i in range(5): add(pop(500+i*80,1500+i*150,0.1,0.25),e['t']+dt+i*0.09+0.4,SFX)
    e=[x for x in E['EV'] if x['key']=='surge'][0]; add(chime([880,1174.7],0.4,0.15,0.05),e['t']+0.6,SFX)
    add(kaching(),L[7]['start'],SFX)
    # original beat, 100 BPM, quiet under the voice
    bpm=100;beat=60/bpm;start=L[1]['start']
    def kick():t=tt(0.25);return 0.9*np.sin(2*np.pi*np.cumsum(50+90*np.exp(-t*25))/SR)*np.exp(-t*9)
    def snare():t=tt(0.18);x=np.random.default_rng(7).standard_normal(len(t));return 0.45*x*np.exp(-t*22)
    def hat():t=tt(0.05);x=np.random.default_rng(3).standard_normal(len(t));x=np.diff(x,prepend=0);return 0.18*x*np.exp(-t*80)
    def bass(f):t=tt(beat*0.9);return 0.35*np.sin(2*np.pi*f*t)*np.minimum(1,(beat*0.9-t)*8)*np.minimum(1,t*60)
    prog=[55.0,55.0,65.41,49.0]
    n=int((E['T_END']-start)/beat)
    for b in range(n):
        tb=start+b*beat
        if b%4 in (0,2): add(kick(),tb,0.32)
        if b%4 in (1,3): add(snare(),tb,0.28)
        add(hat(),tb,0.3); add(hat(),tb+beat/2,0.22)
        add(bass(prog[(b//4)%4]),tb,0.3)
for i,l in enumerate(L):
    a,sr=sf.read(f'{v}_{i}.wav'); assert sr==SR; add(a,l['start'],1.0)
out=out[:int(SR*E['DUR'])]; out=out/max(1e-9,np.abs(out).max())*0.9; out[-int(SR*0.1):]*=np.linspace(1,0,int(SR*0.1))
sf.write(f'audio_{v}.wav',out,SR); print(v,'audio ok',len(out)/SR)
