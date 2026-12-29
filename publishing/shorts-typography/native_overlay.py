"""Native portrait Option A for newly assigned Just breathe editions."""
from typography_spec import alpha_at,layout,check_fonts
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops
from pathlib import Path
import os
ROOT=Path(os.environ['OPENSYNC_FONT_DIR'])
class Overlay:
 def __init__(self,frequency,preset,badge,accent):
  paths=check_fonts(ROOT)
  self.zones=layout(ROOT,frequency,preset,badge)
  im=Image.new('RGBA',(1080,1920));dr=ImageDraw.Draw(im)
  for i,z in enumerate(self.zones):
   f=ImageFont.truetype(str(paths[z['role']]),z['font_px'],layout_engine=ImageFont.Layout.RAQM)
   dr.text(z['xy'],z['text'],font=f,fill=accent if i in (1,3,4,7) else '#fafbff',anchor=z['anchor'],features=z['features'])
  mask=im.getchannel('A')
  shadow=Image.new('RGBA',im.size,'#030411')
  shadow.putalpha(ImageChops.lighter(*[mask.filter(ImageFilter.GaussianBlur(r)).point(lambda v:min(210,v*3)) for r in (4,15)]))
  self.layer=Image.alpha_composite(shadow,im)
 def apply(self,pic,seconds):
  assert pic.size==(1080,1920) and pic.mode=='RGB'
  a=alpha_at(seconds)
  if a:pic.paste(self.layer,(0,0),self.layer.getchannel('A').point(lambda v:round(v*a)))
  return pic
