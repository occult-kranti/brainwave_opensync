"""Bounded native head contrast proof: same-frame baseline, no audio/video."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import shutil,hashlib,math,json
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
from outer_rim_width25 import widen_native_rim,NEW_INNER,NATIVE_OUTER
from loading_rim import loading_rim_state,add_loading_rim_glow,LOCAL_INWARD,SUPPORT_FRACTION
from long_inner_rotation import future_loading_flow
p.V,p.gx,p.gy,p.DETAILS=p.potential(417,424);p.GRADS=np.gradient(p.V,2.1/359)
palette=palette_for(417,424,chakra='sacral');p.PALETTE=palette.sand_colors
bx,by=p.baseline();rx,ry=widen_native_rim(p.RING_X,p.RING_Y)
froot=Path('/usr/share/fonts/truetype/artifacts/jost')
def font(size,b=True):return ImageFont.truetype(str(froot/('Jost_700Bold.ttf' if b else 'Jost_400Regular.ttf')),size)
def make(style,W,H,D,frame):
 guard()
 state=future_loading_flow(bx,by,417,style,p.SEED,p.angle,p.D)
 field=prepare_ambient(H,W,palette,center=(W/2,H/2),plate_radius=D/2)
 sky=neutral_canvas(H,W,field);x,y=(W-D)//2,(H-D)//2
 mask=Image.fromarray(np.uint8(p.edge*255),'L').resize((D,D),Image.Resampling.LANCZOS)
 xs,ys,w=state.positions(frame);assert abs(float(w.sum(dtype='f8'))-state.n)<.0001
 val,prev,inc,reserve=p.pigment_front(xs,ys,0,.35)
 rh=p.kernel(p.splat(xs,ys,w));rq=p.kernel(p.splat(xs,ys,w*val))
 delta=ambient_delta(field,palette,frame,state.c,strength=.30)
 crop=delta[y:y+D,x:x+D]
 if D!=p.D:crop=zoom(crop,(p.D/D,p.D/D,1),order=1,mode='nearest',prefilter=False)
 fill=under_plate_fill(p.fill,crop,p.edge)
 def render(new):
  if new: ring_x,ring_y,g=loading_rim_state(rx,ry,frame,state.c,p.angle)
  else: ring_x,ring_y,g=rx,ry,np.ones(len(rx),'f4')
  h=rh+p.kernel(p.splat(ring_x,ring_y,p.RING_WEIGHT))
  q=rq+p.kernel(p.splat(ring_x,ring_y,p.RING_WEIGHT*reserve))
  pigment=prev+np.clip(q/np.maximum(h,1e-7),0,1)[...,None]*(inc-prev)
  den=np.clip(h*(.84+.15*math.sin(2*math.pi*(frame%1440)/(24*6))+.07),0,1)*p.edge
  plate=np.clip(fill+den[...,None]*pigment,0,1)
  active=g>1
  if active.any():
   emi=p.kernel(p.splat(ring_x[active],ring_y[active],p.RING_WEIGHT[active]*(g[active]-1)))
   ringcolor=prev+(inc-prev)*reserve;plate=add_loading_rim_glow(plate,emi,ringcolor)
  circle=Image.fromarray(np.uint8(plate*255),'RGB').resize((D,D),Image.Resampling.LANCZOS)
  im=Image.fromarray(np.uint8(np.clip(sky+delta,0,1)*255),'RGB');im.paste(circle,(x,y),mask)
  return im
 baseline=render(False);new=render(True)
 # Actual normalized luma measured at realistic thumbnail sizes. Same spatial
 # support one source at actual phase; no labels or artificial markers.
 tw,th=(320,180) if style=='long' else (180,320)
 a=np.asarray(baseline.resize((tw,th),Image.Resampling.LANCZOS),dtype='f4')/255
 b=np.asarray(new.resize((tw,th),Image.Resampling.LANCZOS),dtype='f4')/255
 yy,xx=np.ogrid[:th,:tw];cx,cy=tw/2,th/2
 s=tw/W;R=D*s/2
 r=np.hypot((xx+.5-cx)/R,(yy+.5-cy)/R);theta=np.arctan2(yy+.5-cy,xx+.5-cx)
 ang=(theta-p.angle(frame/24)+np.pi)%(2*np.pi)-np.pi
 # Fixed same-ROI circumferential support, including locally widened width.
 # Use 1 native thumb pixel guard for resampling support.
 roi=(np.abs(ang)<=np.pi*SUPPORT_FRACTION)&(r>=NEW_INNER-LOCAL_INWARD-1/R)&(r<=NATIVE_OUTER+1/R)
 yycc=np.array([.2126,.7152,.0722],dtype='f4')
 la=a@yycc;lb=b@yycc
 mean_a=float(la[roi].mean());mean_b=float(lb[roi].mean())
 wet=float(np.mean(np.abs(lb-la)))
 sat_before=float(np.mean(np.max(a,axis=2)>=1));sat_after=float(np.mean(np.max(b,axis=2)>=1))
 # Also report high-luminance core, and nonhead zone exact in native center.
 core=(np.abs(ang)<=np.pi*SUPPORT_FRACTION*.5)&(r>=NEW_INNER-LOCAL_INWARD)&(r<=NATIVE_OUTER)
 native_a=np.asarray(baseline,dtype='uint8');native_b=np.asarray(new,dtype='uint8')
 native_sat_a=float(np.mean(np.max(native_a,axis=2)==255));native_sat_b=float(np.mean(np.max(native_b,axis=2)==255))
 stats={'style':style,'frame':frame,'seconds':frame/24,'thumbnail':[tw,th],'roi_pixels':int(roi.sum()),'core_pixels':int(core.sum()),'native_saturation_before':native_sat_a,'native_saturation_after':native_sat_b,
        'baseline_luma':mean_a,'new_luma':mean_b,'luma_ratio':mean_b/max(mean_a,1e-12),
        'core_luma_ratio':float(lb[core].mean()/max(float(la[core].mean()),1e-12)) if core.any() else None,
        'full_image_mean_abs_luma_change':wet,'threshold_saturated_fraction_before':sat_before,'threshold_saturated_fraction_after':sat_after}
 angle=p.angle(frame/24);hx=W/2+(D*.985/2)*math.cos(angle);hy=H/2+(D*.985/2)*math.sin(angle)
 # Actual full-frame images are retained, together with cropped inset of source.
 # Keep no independent graphic in actual frame itself.
 print(stats,flush=True)
 return baseline,new,(hx,hy),stats

def main():
 # One mid-phase and one reversal frame, actual 720x1280 Short full screen.
 b1,n1,c1,s1=make('short',720,1280,620,36)
 b2,n2,c2,s2=make('short',720,1280,620,144)
 # Verify actual portrait and landscape packaging at identical mid-phase.
 bl,nl,cl,sl=make('long',1920,1080,960,36)
 for name,im in [('Head_Mid_Phase_Portrait_V2.jpg',n1),('Head_Reversal_Portrait_V2.jpg',n2),('Head_Mid_Phase_Landscape_V2.jpg',nl)]:
  out=P/name;im.save(out,quality=96,subsampling=0,optimize=True)
  print(name,out.stat().st_size,hashlib.sha256(out.read_bytes()).hexdigest(),flush=True)
 # Compare actual same-frame source detail, before/after, plus reversal.
 sheet=Image.new('RGB',(1300,1110),(7,9,19));d=ImageDraw.Draw(sheet)
 d.text((26,13),'ONE BRIGHTER, THICKER INTEGRATED SAND SOURCE',font=font(33),fill=(238,241,249))
 d.text((27,55),'Stationary +25% rail · same grains · 6s CW / 6s CCW',font=font(23,False),fill=(202,216,230))
 for j,(im,label,center) in enumerate([(b1,'MID-PHASE BASELINE',c1),(n1,'MID-PHASE NEW HEAD',c1),(n2,'6s REVERSAL NEW HEAD',c2)]):
  x=26+j*426
  d.text((x,91),label,font=font(25),fill=(236,190,122))
  sheet.paste(im.resize((405,720),Image.Resampling.LANCZOS),(x,127))
  hx,hy=center;cr=im.crop((int(hx)-64,int(hy)-40,int(hx)+64,int(hy)+40))
  d.text((x,857),'ACTUAL SOURCE DETAIL',font=font(16),fill=(175,203,226))
  sheet.paste(cr.resize((320,200),Image.Resampling.NEAREST),(x+42,882))
 out=P/'Head_Thicker_Glow_Proof_V2.jpg';sheet.save(out,quality=95,subsampling=0,optimize=True)
 receipt={'metrics':[s1,s2,sl],'contact_sha256':hashlib.sha256(out.read_bytes()).hexdigest()}
 (P/'Head_Thicker_Glow_Proof_V2_QA.json').write_text(json.dumps(receipt,indent=2)+'\n')
 print(out,out.stat().st_size,receipt,'guard',guard(),flush=True)
if __name__=='__main__':main()
