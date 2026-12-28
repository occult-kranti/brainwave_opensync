import pathlib,json,hashlib,subprocess as sp,time,shutil,fractions as F
import numpy as np
from PIL import Image,ImageDraw,ImageFont
P=pathlib.Path.cwd();O=P/'dense_om_2012s';D=2012;N=D*24
def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def run(a):return sp.run(a,check=True)
Q=json.load(open(O/'render_QA.json'));A=json.load(open(O/'om_contiguous_native_2012s_QA.json'));audio=O/'om_contiguous_native_2012s.m4a';assert sha(audio)==A['sha256'];assert Q['frames']==N and Q['raw_boundary_exact']
chunks=Q['chunks']
for x in chunks:assert sha(O/x['name'])==x['sha256'] and x['full_decode']
assert shutil.disk_usage(P).free>8_800_000_000
cat=O/'concat.ffconcat';cat.write_text('ffconcat version 1.0\n'+''.join(f"file '{O/x['name']}'\n" for x in chunks))
master=O/'OM_Dense_Cymatics_136p1Hz_33m33s.mp4'
t=time.monotonic();run(['ffmpeg','-v','error','-nostdin','-f','concat','-safe','0','-auto_convert','0','-i',str(cat),'-i',str(audio),'-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart','-n',str(master)])
mux=time.monotonic()-t
def probe(p,s):return json.loads(sp.check_output(['ffprobe','-v','error','-select_streams',s,'-show_streams','-show_packets','-show_data_hash','sha256','-of','json',str(p)]))
v=probe(master,'v:0');vs=v['streams'][0];assert vs['width']==1920 and vs['height']==1080 and vs['avg_frame_rate']=='24/1' and int(vs['nb_frames'])==N and len(v['packets'])==N and float(vs['duration'])==D
tb=F.Fraction(vs['time_base']);pos=0
for x in chunks:
 s=probe(O/x['name'],'v:0');tbi=F.Fraction(s['streams'][0]['time_base'])
 for b in s['packets']:
  a=v['packets'][pos];pos+=1;assert a['size']==b['size'] and a['data_hash']==b['data_hash']
  for key in ['pts','dts','duration']:
   assert int(a[key])*tb==int(b[key])*tbi+(x['start'] if key!='duration' else 0)
assert pos==N
a=probe(master,'a:0');b=probe(audio,'a:0');assert a['streams'][0]['duration_ts']==D*48000 and a['streams'][0]['channels']==2 and a['streams'][0]['sample_rate']=='48000'
assert len(a['packets'])==len(b['packets'])==A['audio_packets']
for x,y in zip(a['packets'],b['packets']):
 for k in ['pts','dts','duration','size','data_hash','side_data_list']:assert x.get(k)==y.get(k)
t=time.monotonic();run(['ffmpeg','-v','error','-threads','2','-xerror','-i',str(master),'-map','0:v','-map','0:a','-f','null','-']);dec=time.monotonic()-t
# Actual final decoded stills, including both reciprocal leg transitions, not source renders.
seconds=[2,6,30,167.67,335.333,503,670.667,1006,1341.333,1676.667,1844.33,2011.9];frames=[]
for t in seconds:
 path=O/f'decoded_t{t:06.2f}.jpg';run(['ffmpeg','-v','error','-threads','1','-ss',str(t),'-i',str(master),'-frames:v','1','-q:v','2','-n',str(path)]);frames.append(path)
# Contact sheet from actual decoded source final.
w,h=384,216;contact=Image.new('RGB',(4*w,3*(h+24)),'#080d16');dd=ImageDraw.Draw(contact)
for i,(t,x) in enumerate(zip(seconds,frames)):
 im=Image.open(x).resize((w,h));xx=(i%4)*w;yy=(i//4)*(h+24);contact.paste(im,(xx,yy+24));dd.text((xx+6,yy+4),f'{t:06.2f}s',fill='white')
contact.save(O/'OM_Actual_Decoded_Contact.jpg',quality=94)
# V4 frequency-first editorial composition from actual decoded middle color frame.
im=Image.open(frames[6]);art=im.crop((480,60,1440,1020)).resize((690,690))
thumb=Image.new('RGB',(1280,720),'#111020');thumb.paste(art,(582,15));dr=ImageDraw.Draw(thumb)
font='/usr/share/fonts/truetype/artifacts/jost/Jost_700Bold.ttf';reg='/usr/share/fonts/truetype/artifacts/jost/Jost_400Regular.ttf'
def txt(x,y,s,size,col,f=font):dr.text((x,y),s,font=ImageFont.truetype(f,size),fill=col)
txt(48,56,'BINURAL BEATS',31,'#9cc5dc');txt(48,94,'ASTRAL MEDITATION',27,'#bbc7e0',reg)
txt(45,169,'136.1 Hz',99,'#f9ce78');txt(51,320,'OM EARTH-YEAR TONE',35,'#fff4de')
txt(51,385,'PURE TONE',28,'#c2e4f7');txt(51,424,'MODELED SAND',29,'#a8c9dd',reg)
dr.rounded_rectangle((48,533,257,610),radius=17,fill='#282940',outline='#bc965a',width=2);txt(68,546,'33:33',42,'#ffe0a1')
txt(51,640,'NO ADS ADDED',24,'#e1c791',reg)
thumb.save(O/'OM_Dense_136p1Hz_33m33s_V4_Thumbnail.jpg',quality=95)
qa=dict(name=master.name,bytes=master.stat().st_size,sha256=sha(master),duration_s=D,display_target='33:33',frames=N,video_packets_exact=True,audio_packets_exact=True,audio_packets=len(a['packets']),audio_logical_ticks=D*48000,full_decode=True,mux_seconds=mux,full_decode_seconds=dec,render_QA_sha256=sha(O/'render_QA.json'),audio_QA_sha256=sha(O/'om_contiguous_native_2012s_QA.json'),contact=sha(O/'OM_Actual_Decoded_Contact.jpg'),thumbnail=sha(O/'OM_Dense_136p1Hz_33m33s_V4_Thumbnail.jpg'),source_sha256=A['native_source_sha256'],source_frequency_hz=[136.1,136.1],source_mode='equal-channel pure tone (not binaural)',color_loops=3,color_legs=6,feeder_period_s=6,geometry_period_s=60,prototype_geometry_approved=True,previous_90_cycle_not_counted=True)
(O/'final_QA.json').write_text(json.dumps(qa,indent=2));print(json.dumps(qa),flush=True)
