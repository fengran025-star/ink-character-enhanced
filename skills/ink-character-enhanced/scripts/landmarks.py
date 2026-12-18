"""Deterministic 2-D similarity with disjoint alignment, check and edit marks."""
from itertools import combinations
from math import isfinite, hypot
from statistics import median


def point(v, size, label):
    if not isinstance(v, (tuple, list)) or len(v) != 2 or not all(
        isinstance(x, (int, float)) and isfinite(x) and 0 <= x <= dim
        for x, dim in zip(v, size)
    ):
        raise ValueError(f"{label} is outside its image or incomplete")
    return complex(*v)


def xy(z):
    return [round(z.real, 5), round(z.imag, 5)]


def estimate(marks):
    # Weighted least squares for reference = scale_rotation * shot + translation.
    mass = sum(m[3] for m in marks)
    x = sum(p*w for _, p, _, w in marks)/mass
    y = sum(q*w for _, _, q, w in marks)/mass
    denom = sum(w*abs(p-x)**2 for _, p, _, w in marks)
    if denom < 1.e-9:
        return None
    a = sum(w*(p-x).conjugate()*(q-y) for _, p, q, w in marks)/denom
    if abs(a) < 1.e-8:
        return None
    return a, y-a*x


def solve(shot, policy):
    """Return a JSON-safe report, never award a low score to an empty holdout."""
    all_marks, omitted, anchors = {}, [], []
    for name, spec in sorted(shot["marks"].items()):
        role = spec["role"]
        if role not in ("fit", "check", "edit"):
            raise ValueError(f"{name}: expected fit, check or edit")
        conf = float(spec.get("confidence", 1))
        if not isfinite(conf) or not 0 <= conf <= 1:
            raise ValueError(f"{name}: confidence must be within [0,1]")
        if not conf or spec.get("ref") is None or spec.get("shot") is None:
            omitted.append(name)
            continue
        p = point(spec["shot"], shot["size"], name)
        q = point(spec["ref"], shot["reference_size"], name)
        if shot.get("mirror"):
            q = complex(shot["reference_size"][0]-q.real, q.imag)
        all_marks[name] = (p, q, conf, role)
        if role == "fit":
            anchors.append((name, p, q, conf))
    info = {"missing": omitted, "measurements": {}, "problems": []}
    def stop(reason):
        return dict(info, status="blocked", reason=reason)
    if len(anchors) < 2:
        return stop("need_two_visible_anchors")
    if len(anchors) > 24:
        return stop("choose_up_to_24_stable_anchors")
    spans = [abs(a[2]-b[2]) for a,b in combinations(anchors, 2)]
    base = shot.get("scale_pair")
    if base:
        if len(base) != 2 or any(n not in all_marks or all_marks[n][3] != "fit" for n in base):
            return stop("missing_scale_pair")
        span = abs(all_marks[base[0]][1]-all_marks[base[1]][1])
    else:
        span = median(spans)
    if span < policy["min_span_px"]:
        return stop("anchors_too_close")
    tol = max(1., policy["inlier"]*span)
    proposals = []
    for left, right in combinations(anchors, 2):
        if abs(left[1]-right[1]) < 2 or abs(left[2]-right[2]) < 2:
            continue
        model = estimate([left, right])
        if model is None:
            continue
        a, b = model
        consensus = [m for m in anchors if abs(a*m[1]+b-m[2]) <= tol]
        if len(consensus) < 2:
            continue
        # Evaluate every small sample. A stable order resolves exact ties.
        loss = sum(w*min(1, (abs(a*p+b-q)/tol)**2) for _,p,q,w in anchors)
        proposals.append((sum(m[3] for m in consensus), len(consensus), -loss, consensus))
    if not proposals:
        return stop("singular_fit")
    selected = max(proposals, key=lambda x:x[:3])[3]
    if len(anchors)>2 and (len(selected)<3 or len(selected)*2 <= len(anchors)):
        return stop("inconsistent_anchors")
    # Reject ambiguous consensus sets rather than trusting the first pair.
    winners = {tuple(m[0] for m in group) for weight, count, _, group in proposals
               if count == len(selected) and abs(weight-sum(m[3] for m in selected)) < 1.e-8}
    if len(winners)>1:
        return stop("ambiguous_anchor_sets")
    transform = estimate(selected)
    if not transform:
        return stop("singular_fit")
    a, b = transform
    kept = [m[0] for m in selected]
    if base and not set(base) <= set(kept):
        return stop("scale_pair_outlier")
    if max(abs(a*p+b-q) for _,p,q,_ in selected)>tol:
        return stop("unstable_consensus")
    info.update(span_px=round(span,5), transform=[*xy(a),*xy(b)],
                anchors=kept, rejected=[m[0] for m in anchors if m[0] not in kept])
    check_values = []
    for key,(p,q,w,role) in all_marks.items():
        target = (q-b)/a
        delta = target-p
        err = abs(delta)*abs(a)/span
        record = {"role":role, "confidence":w, "shot":xy(p), "target":xy(target),
                  "delta_px":xy(delta), "error":round(err,7)}
        info["measurements"][key] = record
        if role == "check":
            check_values.append((err,w))
        if role != "fit" and err>policy["point"]:
            info["problems"].append({"point":key, **record})
    info["problems"].sort(key=lambda v:(-v["error"]*v["confidence"],v["point"]))
    info["mean_check"] = (round(sum(e*w for e,w in check_values)/sum(w for _,w in check_values),7)
                          if check_values else None)
    info["status"] = "review" if len(kept)<3 or not check_values or info["rejected"] else "measured"
    return info
