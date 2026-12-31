"""Convergence of evidence within one explicitly supplied game scenario."""
from engine.gematria import normalize_text


def group_convergences(milestone_rows, temporal_rows):
    """Group shared numerical and textual anchors; do not estimate probabilities."""
    groups = {}
    for family, rows in (("milestone", milestone_rows), ("temporal", temporal_rows)):
        for row in rows:
            key = (normalize_text(row["expression"]), row["value"])
            group = groups.setdefault(key, {"expression": row["expression"],
                "value": row["value"], "evidence": [], "origins": set(),
                "families": set(), "conditions": set()})
            if family == "milestone":
                # Different statistical scopes may describe the same underlying event.
                origin = (family, row["counter"])
            else:
                origin = (family, row["start_date"], row["end_date"])
            group["origins"].add(origin)
            group["families"].add(family)
            if row.get("condition"):
                group["conditions"].add(row["condition"])
            item = {"family": family, **row}
            if item not in group["evidence"]:
                group["evidence"].append(item)
    result = []
    for group in groups.values():
        if len(group["origins"]) < 2:
            continue
        group["distinct_origins"] = len(group.pop("origins"))
        group["families"] = sorted(group["families"])
        group["conditions"] = sorted(group["conditions"])
        group["cross_domain"] = len(group["families"]) > 1
        result.append(group)
    return sorted(result, key=lambda g: (-int(g["cross_domain"]),
        -g["distinct_origins"], g["value"], g["expression"]))


def expression_chains(milestone_rows, temporal_rows):
    """Connect distinct values of one expression within one game scenario.

    Count underlying origins conservatively; different ciphers or transforms
    of one counter or interval do not constitute independent evidence.
    """
    groups = {}
    for family, rows in (("milestone", milestone_rows), ("temporal", temporal_rows)):
        for row in rows:
            key = normalize_text(row["expression"])
            group = groups.setdefault(key, {"expression": row["expression"],
                "values": set(), "origins": set(), "families": set(), "evidence": []})
            group["values"].add(row["value"])
            group["families"].add(family)
            origin = ((family, row["counter"]) if family == "milestone"
                      else (family, row["start_date"], row["end_date"]))
            group["origins"].add(origin)
            item = {"family": family, **row}
            if item not in group["evidence"]:
                group["evidence"].append(item)
    result = []
    for group in groups.values():
        if len(group["values"]) < 2 or len(group["origins"]) < 2:
            continue
        group["values"] = sorted(group["values"])
        group["distinct_origins"] = len(group.pop("origins"))
        group["families"] = sorted(group["families"])
        group["cross_domain"] = len(group["families"]) > 1
        result.append(group)
    return sorted(result, key=lambda g: (-int(g["cross_domain"]),
        -g["distinct_origins"], -len(g["values"]), g["expression"]))


def numerical_bridges(milestone_rows, temporal_rows):
    """Shared values across expressions, with conservative origin accounting.

    Distinct origins are structural, not statistically independent evidence.
    """
    groups = {}
    for family, rows in (("milestone", milestone_rows), ("temporal", temporal_rows)):
        for row in rows:
            value = row["value"]
            g = groups.setdefault(value, {"value":value,"expressions":set(),
                "origins":set(),"families":set(),"evidence":[],"roles":set()})
            g["expressions"].add(normalize_text(row["expression"]))
            g["families"].add(family)
            g["roles"].add(row["expression_role"])
            origin = ((family,row["counter"]) if family=="milestone"
                      else (family,row["start_date"],row["end_date"]))
            g["origins"].add(origin)
            item={"family":family,**row}
            if item not in g["evidence"]:
                g["evidence"].append(item)
    result=[]
    for g in groups.values():
        if len(g["expressions"])<2 or len(g["origins"])<2:
            continue
        g["distinct_origins"]=len(g.pop("origins"))
        g["expressions"]=sorted(g["expressions"])
        g["families"]=sorted(g["families"])
        g["roles"]=sorted(g["roles"])
        g["cross_domain"]=len(g["families"])>1
        g["dd_milestone_anchor"]=any(r.get("counter")=="dd" and r.get("condition")=="PLAYS_DD" for r in g["evidence"])
        g["interpretation"]="STRUCTURAL_CONVERGENCE_NOT_PROBABILITY"
        result.append(g)
    return sorted(result,key=lambda g:(-int(g["dd_milestone_anchor"]),-int(g["cross_domain"]),-g["distinct_origins"],g["value"]))
