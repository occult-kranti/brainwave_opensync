"""Raw owner analytics query builder; no transport, ranking or derived data."""
import datetime as dt
from urllib.parse import urlencode
from creator_ops import require,VID
ROOT="https://youtubeanalytics.googleapis.com/v2/reports"
def build_report(kind,start,end,*,video_id=None):
    a=dt.date.fromisoformat(start);b=dt.date.fromisoformat(end)
    require(a<=b<=dt.date.today(),"report date window")
    fields={"ids":"channel==MINE","startDate":a.isoformat(),"endDate":b.isoformat()}
    if kind=="overview":
        fields.update(metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage",dimensions="day",sort="day")
        if video_id:
            require(VID.fullmatch(video_id),"video ID");fields["filters"]="video=="+video_id
    elif kind=="retention":
        require(isinstance(video_id,str) and VID.fullmatch(video_id),"owner video ID required")
        fields.update(metrics="audienceWatchRatio,relativeRetentionPerformance",dimensions="elapsedVideoTimeRatio",filters="video=="+video_id)
    else:raise ValueError("unsupported report kind")
    return {"method":"GET","url":ROOT+"?"+urlencode(fields),
            "required_scopes":["https://www.googleapis.com/auth/youtube.readonly","https://www.googleapis.com/auth/yt-analytics.readonly"],
            "source":"YouTube Analytics API raw report; no derived metrics"}
