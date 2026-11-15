import os,re,time,glob
pat=re.compile(rb'(?<![0-9])(?:7|8|9)[0-9]{5}(?![0-9])')
files=glob.glob('results/*.json')+glob.glob('results/*/*.json')[:400]
t0=time.time();nb=0;n=0
for f in files:
    try: b=open(f,'rb').read()
    except OSError: continue
    nb+=len(b); n+=1; pat.findall(b)
    if nb>1_200_000_000: break
dt=time.time()-t0
print(f"files={n} bytes={nb/1e6:.0f}MB secs={dt:.1f} MBps={nb/1e6/max(dt,1e-9):.0f}")
