"""Pure layout metrics for the approved future-only Short typography.
No media loading, writing, publishing or font binaries. Supply local OFL fonts.
"""
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont, features
from fontTools.ttLib import TTFont

REFERENCE=(1080,1920)
SAFE_X=(90,980)
SQUARE_Y=(420,1500)
FONTS={
    'hook':('barlow-condensed','BarlowCondensed_700Bold.ttf'),
    'numeric':('inter','Inter_700Bold.ttf'),
    'body':('dm-sans','DMSans_400Regular.ttf'),
    'body_bold':('dm-sans','DMSans_700Bold.ttf'),
}
HOOKS=('STOP SCROLLING','CAN YOU STOP SCROLLING','ASTRAL MEDITATION','BRAIN RESET','TAKE A MOMENT','RESET YOUR FOCUS')
# Keep the approved legacy specimen as the default for existing callers; new jobs pass hook_for_index(ordinal).
HOOK=HOOKS[1]
TAIL='Please breathe'
APPROVED_BADGES=('11 seconds','22 seconds','33 seconds','44 seconds','55 seconds','1:11 mins','2:22 mins')


def hook_for_index(ordinal):
    """Stable zero-based order for new jobs; persist the ordinal before rendering."""
    if type(ordinal) is not int or ordinal < 0:raise ValueError('nonnegative integer ordinal required')
    return HOOKS[ordinal % len(HOOKS)]


def check_fonts(root):
    assert features.check_feature('raqm'), 'Pillow RAQM shaping required'
    paths={k:Path(root)/a/b for k,(a,b) in FONTS.items()}
    for f in paths.values():
        assert f.is_file(),f'Missing font: {f.name}'
        license_text=(f.parent/'OFL.txt').read_text(encoding='utf-8',errors='replace')
        assert 'SIL Open Font License' in license_text and 'Version 1.1' in license_text
    f=TTFont(paths['numeric'])
    assert 'tnum' in {x.FeatureTag for x in f['GSUB'].table.FeatureList.FeatureRecord}
    return paths


def alpha_at(seconds):
    """Text and its shadow must share this single opacity clock."""
    if not math.isfinite(seconds):raise ValueError('finite time required')
    return max(0.0,min(1.0,(6.0-seconds)/4.0))


def layout(font_root,frequency,preset,duration,width=1080,height=1920,*,hook=HOOK):
    if hook not in HOOKS:raise ValueError('unsupported hook')
    if width*16!=height*9:raise ValueError('native 9:16 adaptation required')
    if width<540:raise ValueError('too small for verified design')
    if duration not in APPROVED_BADGES:raise ValueError('unsupported duration badge')
    if not frequency.strip() or not preset.strip():raise ValueError('empty semantic label')
    paths=check_fonts(font_root);scale=width/1080
    d=ImageDraw.Draw(Image.new('L',(1,1)))
    X=round(530*scale);zones=[]
    def font(role,px):return ImageFont.truetype(str(paths[role]),max(1,round(px*scale)),layout_engine=ImageFont.Layout.RAQM)
    def text(value,y,role,size,maxwidth,minimum,opts=None):
        while True:
            f=font(role,size)
            if d.textlength(value,font=f,features=opts)<=maxwidth*scale:break
            size-=1
            if size<minimum:raise ValueError(f'label too long at legible minimum: {value}')
        xy=(X,round(y*scale));box=d.textbbox(xy,value,font=f,anchor='mm',features=opts)
        if box[0]<SAFE_X[0]*scale-1 or box[2]>SAFE_X[1]*scale+1:raise ValueError('unsafe horizontal layout')
        zones.append({'text':value,'xy':xy,'anchor':'mm','role':role,'font_px':f.size,'box':box,'features':opts})
    text(frequency,239,'numeric',82,840,48,['tnum'])
    text(preset,315,'body_bold',48,840,34)
    text(hook,805,'hook',89,850,62)
    n,unit=duration.split(' ',1);ns=174;us=123;gap=22*scale
    while True:
        nf=font('numeric',ns);uf=font('numeric',us)
        nw=d.textlength(n,font=nf,features=['tnum']);uw=d.textlength(unit,font=uf)
        if nw+gap+uw<=850*scale:break
        ns-=1;us=round(ns*.70)
        if ns<110:raise ValueError('duration cannot fit legible size')
    left=X-(nw+gap+uw)/2;baseline=round(1004*scale)
    for value,pos,f,opts in ((n,left,nf,['tnum']),(unit,left+nw+gap,uf,None)):
        xy=(pos,baseline);box=d.textbbox(xy,value,font=f,anchor='ls',features=opts)
        if box[0]<SAFE_X[0]*scale-1 or box[2]>SAFE_X[1]*scale+1 or box[1]<850*scale-1 or box[3]>1020*scale+1:raise ValueError('unsafe duration layout')
        zones.append({'text':value,'xy':xy,'anchor':'ls','role':'numeric','font_px':f.size,'box':box,'features':opts})
    text(TAIL,1080,'body',78,850,54)
    text('BINURAL BEATS',1492,'body_bold',60,850,40)
    text('ASTRAL MEDITATION',1558,'body',49,850,35)
    # Do not let three-line center group touch itself or leave centered 1:1 crop.
    groups=(zones[2:3],zones[3:5],zones[5:6]);prev=None
    for group in groups:
        top=min(z['box'][1] for z in group);bottom=max(z['box'][3] for z in group)
        if top<SQUARE_Y[0]*scale or bottom>SQUARE_Y[1]*scale or (prev is not None and top-prev<15*scale):raise ValueError('center crop or line spacing')
        prev=bottom
    assert zones[3]['font_px']>zones[2]['font_px'] and zones[3]['font_px']>zones[5]['font_px']
    return zones
