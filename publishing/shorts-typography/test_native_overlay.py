from native_overlay import *
import numpy as np,subprocess as sp
def check(base):
 overlay=Overlay('10 → 9 Hz','ALPHA EASE','11 seconds','#79efff')
 times=[2,4,5.9,6,6.5]
 frames=[overlay.apply(base.copy(),s) for s in times]
 assert frames[-1].tobytes()==frames[-2].tobytes()==base.tobytes()
 cmd=['ffmpeg','-v','error','-threads','2']
 enc=sp.check_output(cmd+['-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-i','-','-threads','2','-pix_fmt','yuv420p','-qp','16','-g','1','-f','h264','-'],input=b''.join(p.tobytes() for p in frames))
 dec=sp.check_output(cmd+['-i','-','-f','rawvideo','-pix_fmt','rgb24','-'],input=enc)
 a=np.frombuffer(dec,np.uint8).reshape(5,1920,1080,3)
 for z in overlay.zones:
  x,y,r,b=map(round,z['box']);e=np.abs(a[:,y:b,x:r].astype('f')-a[-1,y:b,x:r]).mean(axis=(1,2,3))
  assert e[0]>e[1]>e[2]>e[3]==e[4]==0,e
 p=Image.fromarray(a[0]);out=Image.new('RGB',(500,320));out.paste(p.resize((180,320)));out.paste(p.crop((0,420,1080,1500)).resize((320,320)),(180,0));return out
if __name__=='__main__':
 import sys
 base=Image.new('RGB',(1080,1920));base.paste(Image.open(sys.argv[1]),(0,100))
 check(base).save(sys.argv[2])
