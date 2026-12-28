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
    elif kind=="own_search_terms":
        require(isinstance(video_id,str) and VID.fullmatch(video_id),"owner video ID required")
        fields.update(metrics="views,estimatedMinutesWatched",dimensions="insightTrafficSourceDetail",
                      filters="video=="+video_id+";insightTrafficSourceType==YT_SEARCH",sort="-views",maxResults="25")
    else:raise ValueError("unsupported report kind")
    return {"method":"GET","url":ROOT+"?"+urlencode(fields),
            "required_scopes":["https://www.googleapis.com/auth/youtube.readonly","https://www.googleapis.com/auth/yt-analytics.readonly"],
            "source":"YouTube Analytics API raw report; no derived metrics"}

def authorize_report(adapter,request,channel,video_id=None):
    """Read-only dispatch authorization guard; no HTTP implementation.
    Check actual owner binding before using the request plan.
    """
    require(adapter.verified_channel()==channel,"owner channel mismatch")
    if video_id is not None:
        require(adapter.owns_video(video_id,channel) is True,"exact owner video proof required")
    require(request.get("method")=="GET" and request.get("url","").startswith(ROOT+"?"),"unsupported analytics request")
    from urllib.parse import urlsplit,parse_qs
    q=parse_qs(urlsplit(request["url"]).query)
    require(q.get("ids")==["channel==MINE"],"owner report only")
    filt=q.get("filters",[""])[0]
    declared=[part.split("==",1)[1] for part in filt.split(";") if part.startswith("video==")]
    require(declared==([video_id] if video_id else []),"video scope mismatch")
    return request
