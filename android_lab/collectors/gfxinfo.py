import csv, io, re, statistics

def parse_gfxinfo(raw, refresh_hz=None):
    hz=refresh_hz or 60.0; confidence="high" if refresh_hz else "medium"
    text=raw.split("---PROFILEDATA---",1)[1] if "---PROFILEDATA---" in raw else ""
    lines=[x.strip() for x in text.splitlines() if x.strip() and not x.startswith("---")]
    rows=[]
    if lines:
        try:
            reader=csv.DictReader(lines)
            for row in reader:
                def num(k):
                    try:return float(row.get(k,""))
                    except (ValueError,TypeError):return None
                intended=num("IntendedVsync"); completed=num("FrameCompleted")
                if intended is None or completed is None or completed<intended: continue
                dur=(completed-intended)/1e6
                flags=num("Flags") or 0
                rows.append((dur,flags!=0 or dur>1000/hz))
        except csv.Error: pass
    vals=[x[0] for x in rows]; total=len(rows)
    def pct(p):
        if not vals:return None
        ordered=sorted(vals); rank=(len(ordered)-1)*p; lo=int(rank); hi=min(lo+1,len(ordered)-1)
        return round(ordered[lo]+(ordered[hi]-ordered[lo])*(rank-lo),3)
    lim="Rendering frame timing, not display presentation; Perfetto FrameTimeline is the advanced source."
    if not refresh_hz: lim += " Refresh rate unavailable; assumed 60 Hz."
    return {"total_frames":total,"janky_frames":sum(j for _,j in rows),"janky_percentage":round(100*sum(j for _,j in rows)/total,3) if total else None,"p50_ms":pct(.5),"p90_ms":pct(.9),"p95_ms":pct(.95),"p99_ms":pct(.99),"frames_over_16_67_ms":sum(v>16.67 for v in vals),"frames_over_33_33_ms":sum(v>33.33 for v in vals),"frames_over_refresh_budget":sum(v>1000/hz for v in vals),"longest_frame_ms":max(vals) if vals else None,"refresh_hz":hz,"budget_ms":round(1000/hz,3),"status":"measured" if total else "unavailable","confidence":confidence,"limitations":lim}
