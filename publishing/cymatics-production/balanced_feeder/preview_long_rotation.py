"""Bounded native visual-only LONG rotation closure proof, no audio/video."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import shutil,hashlib,math
from pathlib import Path
P=Path(__file__).resolve().parent
def guard(first=False):
 m=int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024
 d=shutil.disk_usage(P).free
 if m<(6755580000 if first else 5905580000) or d<15770000000:raise RuntimeError(f'hold visual still: RAM {m} disk {d}')
 return m,d
guard(True)
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import zoom
import periodic_native_440 as p
from ambient_chakra_palette import palette_for,prepare_ambient,neutral_canvas,ambient_delta,under_plate_fill
from outer_rim_width25 import widen_native_rim
from loading_rim import loading_rim_state,add_loading_rim_glow
from long_inner_rotation import future_loading_flow
p.V,p.gx,p.gy,p.DETAILS=p.potential(417,424);p.GRADS=np.gradient(p.V,2.1/359)
palette=palette_for(417,424,chakra='sacral');p.PALETTE=palette.sand_colors
bx,by=p.baseline();rx,ry=widen_native_rim(p.RING_X,p.RING_Y)
froot=Path('/usr/share/fonts/truetype/artifacts/jost')
def font(size,b=True):return ImageFont.truetype(str(froot/('Jost_700Bold.ttf' if b else 'Jost_400Regular.ttf')),size)
def make(style,W,H,D):
 guard()
 state=future_loading_flow(bx,by,417,style,p.SEED,p.angle,p.D)
 field=prepare_ambient(H,W,palette,center=(W/2,H/2),plate_radius=D/2)
 sky=neutral_canvas(H,W,field);x,y=(W-D)//2,(H-D)//2
 mask=Image.fromarray(np.uint8(p.edge*255),'L').resize((D,D),Image.Resampling.LANCZOS)
 stills=[];crops=[];delta_peaks=[]
 for frame in (0,360,720,1080,1440):
  guard()
  xs,ys,w=state.positions(frame);assert abs(float(w.sum(dtype='f8'))-state.n)<.0001
  val,prev,inc,reserve=p.pigment_front(xs,ys,0,.35)
  ring_x,ring_y,gain=loading_rim_state(rx,ry,frame,state.c,p.angle)
  h=p.kernel(p.splat(xs,ys,w))+p.kernel(p.splat(ring_x,ring_y,p.RING_WEIGHT))
  q=p.kernel(p.splat(xs,ys,w*val))+p.kernel(p.splat(ring_x,ring_y,p.RING_WEIGHT*reserve))
  pigment=prev+np.clip(q/np.maximum(h,1e-7),0,1)[...,None]*(inc-prev)
  den=np.clip(h*(.84+.15*math.sin(2*math.pi*(frame%1440)/(24*6))+.07),0,1)*p.edge
  delta=ambient_delta(field,palette,frame,state.c,strength=.30)
  crop=delta[y:y+D,x:x+D]
  if D!=p.D:crop=zoom(crop,(p.D/D,p.D/D,1),order=1,mode='nearest',prefilter=False)
  fill=under_plate_fill(p.fill,crop,p.edge)
  plate=np.clip(fill+den[...,None]*pigment,0,1)
  active=gain>1
  emi=p.kernel(p.splat(ring_x[active],ring_y[active],p.RING_WEIGHT[active]*(gain[active]-1)))
  ringcolor=prev+(inc-prev)*reserve
  updated=add_loading_rim_glow(plate,emi,ringcolor)
  delta_peaks.append(float(np.max(updated-plate)))
  circle=Image.fromarray(np.uint8(updated*255),'RGB').resize((D,D),Image.Resampling.LANCZOS)
  im=Image.fromarray(np.uint8(np.clip(sky+delta,0,1)*255),'RGB');im.paste(circle,(x,y),mask)
  stills.append(im)
  angle=p.angle(frame/24);hx=W/2+(D*.985/2)*math.cos(angle);hy=H/2+(D*.985/2)*math.sin(angle)
  # Actual unaltered pixel region centered at the current emission point.
  cr=im.crop((int(hx)-80,int(hy)-54,int(hx)+80,int(hy)+54))
  crops.append(cr)
 assert stills[0].tobytes()==stills[-1].tobytes()
 print("EXACT raw RGB 0s/60s closure",hashlib.sha256(stills[0].tobytes()).hexdigest(),flush=True)
 tw,th=(460,259) if style=='long' else (300,533)
 sep=12;pad=24;cw=5*tw+4*sep+2*pad;ch=th+305
 sheet=Image.new('RGB',(cw,ch),(7,9,19));d=ImageDraw.Draw(sheet)
 d.text((pad,12),'LONG FORM · ONE CLOCKWISE INNER ROTATION IN 60s',font=font(29),fill=(237,242,249))
 d.text((pad,48),'Fixed outer rail · independent 6s CW / 6s CCW loading source · original grain optics',font=font(19,False),fill=(203,218,229))
 labels=['0s • 0°','15s • 90°','30s • 180°','45s • 270°','60s • 360°']
 for j,(im,cr,label) in enumerate(zip(stills,crops,labels)):
  l=pad+j*(tw+sep)
  d.text((l,78),label,font=font(21),fill=(245,196,124))
  sheet.paste(im.resize((tw,th),Image.Resampling.LANCZOS),(l,108))
  d.text((l,111+th),'ACTUAL SOURCE DETAIL',font=font(14),fill=(174,202,224))
  # 1.2x detail inset in the actual head region; no dot annotations.
  detailw=min(tw,240);detailh=round(detailw*108/160)
  sheet.paste(cr.resize((detailw,detailh),Image.Resampling.NEAREST),(l+(tw-detailw)//2,132+th))
 out=P/'Loading_Rim_LONG_60s_Inner_Turn_Proof.jpg';sheet.save(out,quality=95,subsampling=0,optimize=True)
 print(out,out.stat().st_size,hashlib.sha256(out.read_bytes()).hexdigest(),'actual max RGB additions',delta_peaks,'RAM/disk',guard(),flush=True)
make('long',1920,1080,960)
