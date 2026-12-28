from PIL import Image, ImageDraw, ImageFont
import pathlib,math,hashlib
P=pathlib.Path('/usr/share/fonts/truetype/artifacts')
sans=P/'manrope/Manrope_800ExtraBold.ttf'
if not sans.exists():
 sans=next((P/'manrope').glob('*Bold*'))
reg=next((P/'manrope').glob('*Regular*'))
ser=next((P/'playfair-display').glob('*Bold*'))
im=Image.new('RGB',(1280,720),(7,8,17))
src=Image.open('010_actual_t2_final.jpg').convert('RGB')
crop=src.crop((473,45,1447,1020)).resize((656,656),Image.Resampling.LANCZOS)
# Actual decoded art, no generated substitute. Soft edge mask preserves seamless background.
mask=Image.new('L',(656,656)); m=mask.load()
for y in range(656):
 for x in range(656):
  d=math.hypot(x-327.5,y-327.5);m[x,y]=int(255*max(0,min(1,(328-d)/12)))
im.paste(crop,(605,35),mask)
d=ImageDraw.Draw(im)
def txt(t,x,y,n,font,col):
 d.text((x,y),t,font=ImageFont.truetype(str(font),n),fill=col)
gold=(247,217,158);white=(235,237,239);muted=(182,193,218)
txt('BINURAL BEATS',45,36,26,sans,muted)
txt('ASTRAL MEDITATION',45,68,26,sans,muted)
txt('432 Hz',41,143,109,sans,gold)
d.rounded_rectangle((44,279,549,283),2,fill=(126,104,65))
txt('Evening Unwind',45,315,51,ser,white)
txt('Equal-channel pure tone',47,388,28,reg,muted)
txt('FINE-GRAIN CYMATICS',47,436,28,sans,white)
d.rounded_rectangle((43,505,262,588),17,fill=(33,40,57),outline=(134,118,83),width=2)
txt('11:11',58,512,56,sans,gold)
txt('NO ADS ADDED',45,632,30,sans,white)
im.save('010_432Hz_11m11s_V4_cover.jpg',quality=96,subsampling=0)
