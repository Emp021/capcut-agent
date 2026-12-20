import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import settings as _S
import subprocess, numpy as np, sys
FF=_S.FF
ref,raw=sys.argv[1],sys.argv[2]; N=24
def thumbs(p,crop,fps,ss=0,t=None):
    a=[FF,"-v","error","-ss",str(ss)]+(["-t",str(t)] if t else [])+["-i",p,"-vf",f"fps={fps},crop={crop},scale={N}:{N},format=gray","-f","rawvideo","-"]
    b=subprocess.run(a,capture_output=True).stdout
    x=np.frombuffer(b,np.uint8).reshape(-1,N*N).astype(np.float32)
    x-=x.mean(1,keepdims=True); x/=np.linalg.norm(x,axis=1,keepdims=True)+1e-6; return x
R=thumbs(ref,"720:785:0:493",30)
W=np.load(sys.argv[3]+"\\W.npy")
np.save(sys.argv[3]+"\\R.npy",R); np.save(sys.argv[3]+"\\W.npy",W)
S=R@W.T
for i in range(len(R)):
    j=S[i].argmax(); print(f"{i/30:6.3f} raw {j/30:7.3f} off {j/30-i/30:7.3f} sc {S[i,j]:.2f}")
