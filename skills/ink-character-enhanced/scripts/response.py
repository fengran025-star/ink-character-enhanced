"""Compare observable facial changes on matched stills. No rig channels are read."""
from math import isfinite
from camera_match import compatible
from landmarks import point, xy


def observation(view, label):
    # An explicit null means occluded. Do not fall back to a stale marker.
    samples = view.get("observations", {})
    if label in samples:
        p = samples[label]
    else:
        mark = view.get("marks", {}).get(label, {})
        p = mark.get("shot") if mark.get("confidence", 1) else None
    return point(p, view["size"], label) if p is not None else None


def reading(view, edges, probe, minimum):
    p = [observation(view, name) for name in edges + probe]
    if any(v is None for v in p):
        return None, "occluded_or_missing"
    origin, end, *targets = p
    axis = end - origin
    if abs(axis) < minimum or axis.real <= 0:
        return None, "check_left_to_right_axis"
    local = [(v-origin)/axis for v in targets]
    # The imaginary component is the signed distance perpendicular to the axis.
    # Image coordinates grow downwards. Keep inverted landmarks visible as errors.
    value = local[0].real if len(targets)==1 else (local[1]-local[0]).imag
    if len(targets)==2 and value < -1.e-7:
        return None, "check_upper_lower_order"
    return {"value":value,"span":abs(axis),"centre":xy(sum(targets)/len(targets))}, None


def compare(spec, views, hashes, minimum):
    kind = spec["kind"]
    before, after = spec["rest"], spec["active"]
    if kind not in ("blink","open","look") or before == after:
        raise ValueError("Use two distinct views and kind blink, open or look")
    a,b = views[before],views[after]
    labels,probe = spec["edge"],spec["probe"]
    wanted = 1 if kind=="look" else 2
    if (not isinstance(labels,list) or not isinstance(probe,list) or len(labels)!=2 or len(probe)!=wanted
        or not all(isinstance(x,str) and x for x in labels+probe) or len(set(labels+probe))!=2+wanted):
        raise ValueError("Supply distinct labels for the two anchors and each probe")
    sign = spec["direction"] if kind=="look" else (-1 if kind=="blink" else 1)
    low = spec["min_change"]
    if (type(sign) not in (int,float) or sign not in (-1,1) or type(low) not in (int,float)
            or not isfinite(low) or low<=0):
        raise ValueError("Need a positive min_change and look direction -1 or 1")
    info={k:spec[k] for k in ("id","kind","rest","active")}
    info.update(min_change=low, direction=sign)
    def skip(reason):
        return dict(info,status="unknown",reason=reason)
    if not a.get("pose") or not a.get("camera"):
        return skip("missing_pose_or_camera")
    if ("clip_from_world" in a or "clip_from_world" in b) and not compatible(a.get("clip_from_world"),b.get("clip_from_world")):
        return skip("different_projection")
    for name in ("camera","pose","size","lens","angle","pitch","projection","mirror"):
        if a.get(name)!=b.get(name):
            return skip("different_"+name)
    if not all(k in a and a[k] is not None for k in ("angle","pitch")):
        return skip("missing_angles")
    if hashes.get(before) and hashes[before]==hashes.get(after):
        return skip("identical_frame")
    for v in (a,b):
        for name in ("angle","pitch","lens"):
            if name in v and (type(v[name]) not in (float,int) or not isfinite(v[name])):
                return skip("invalid_"+name)
    start, why=reading(a,labels,probe,minimum)
    if why:
        return skip("rest_"+why)
    stop, why=reading(b,labels,probe,minimum)
    if why:
        return skip("active_"+why)
    change=(stop["value"]-start["value"])*sign
    if kind=="blink" and start["value"]<1.e-6:
        return skip("rest_already_closed")
    return dict(info,rest_value=start["value"],active_value=stop["value"],centre=stop["centre"],
                span_px=[start["span"],stop["span"]],change=change,
                images_available=all(hashes.get(v)for v in (before,after)),
                status="observed" if change>=low else "inspect")
