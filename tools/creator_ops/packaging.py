"""Independent local creative QA only; never accepts YouTube API metrics."""
import argparse,json,pathlib,re
from creator_ops import validate_metadata,require
def review(meta,cover,*,allowed_hashtags,verified_creator_no_ads=False,preview=None):
    from PIL import Image,ImageOps
    validate_metadata(meta)
    require(isinstance(allowed_hashtags,list) and all(isinstance(t,str) and t.startswith("#") for t in allowed_hashtags),"provide source-relevant hashtag vocabulary")
    allowed={s.casefold() for s in allowed_hashtags}
    tags=re.findall(r"#[\w]+",meta["title"]+" "+meta["description"])
    issues=[]
    if any(t.casefold() not in allowed for t in tags):issues.append("unsupported hashtag; review source relevance")
    if len(tags)>30:issues.append("too many hashtags for this local editorial rubric")
    if len({t.casefold() for t in tags})!=len(tags):issues.append("duplicate hashtags")
    if meta["frequency"].casefold() not in meta["title"].casefold():issues.append("frequency missing from title")
    if meta["mode"]=="equal-channel" and re.search(r"\bbinaural\s+(?:beat|difference)",meta["title"],re.I):issues.append("pure tone should not be represented as binaural beat")
    if re.search(r"\b(?:cure|guaranteed|heal(?:s|ing)? disease|treat(?:s|ment)? cancer)\b",meta["title"]+" "+meta["description"],re.I):issues.append("unsupported health claim")
    if re.search(r"\bno ads\b",meta["title"],re.I):
        if not re.search(r"\bno ads added\b",meta["title"],re.I) or verified_creator_no_ads is not True:issues.append("ad claim needs verified creator-only setting; platform ads possible")
    if meta["kind"]=="long" and "#" in meta["title"]:issues.append("long title should not contain hashtags")
    p=pathlib.Path(cover);require(p.is_file() and not p.is_symlink(),"cover required")
    with Image.open(p) as im:
        im.verify()
    with Image.open(p) as im:
        im=ImageOps.exif_transpose(im).convert("RGB");w,h=im.size
        if meta["kind"]=="long":
            if w<1280 or h<720 or abs(w/h-16/9)>.02:issues.append("long cover needs 1280x720 or greater 16:9")
            if p.stat().st_size>2*1024**2:issues.append("local long cover exceeds 2MiB budget")
        else:
            if w<1080 or h<1920 or abs(w/h-9/16)>.02:issues.append("short opening frame requires 1080x1920 or greater 9:16")
        if preview:
            dest=pathlib.Path(preview);require(dest.resolve()!=p.resolve() and not dest.exists(),"preview must be new file")
            im.thumbnail((320,320),Image.Resampling.LANCZOS);im.save(dest,format="PNG")
    return {"source":"OpenSync independent local editorial rubric; not YouTube analytics or predicted performance",
            "issues":issues,"image_size":[w,h],"preview_requires_human_review":True,
            "manual_checks":["text legibility at small size","safe focal framing","actual rendered frame and accurate audio mode","contrast/readability","rights and distinct content"]}
def main():
    p=argparse.ArgumentParser();p.add_argument("metadata");p.add_argument("cover");p.add_argument("vocabulary");p.add_argument("--preview")
    a=p.parse_args();print(json.dumps(review(json.loads(pathlib.Path(a.metadata).read_text()),a.cover,allowed_hashtags=json.loads(pathlib.Path(a.vocabulary).read_text()),preview=a.preview),indent=2))
if __name__=="__main__":main()
