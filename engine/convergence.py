"""Convergence of evidence within one explicitly supplied game scenario."""

from engine.gematria import normalize_text


def group_convergences(milestone_rows, temporal_rows):
    """Group shared numerical and textual anchors; do not estimate probabilities."""
    groups = {}
    for family, rows in (("milestone", milestone_rows), ("temporal", temporal_rows)):
        for row in rows:
            key = (normalize_text(row["expression"]), row["value"])
            group = groups.setdefault(
                key,
                {
                    "expression": row["expression"],
                    "value": row["value"],
                    "evidence": [],
                    "origins": set(),
                    "families": set(),
                    "conditions": set(),
                },
            )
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
    return sorted(
        result,
        key=lambda g: (
            -int(g["cross_domain"]),
            -g["distinct_origins"],
            g["value"],
            g["expression"],
        ),
    )


def expression_chains(milestone_rows, temporal_rows):
    """Connect distinct values of one expression within one game scenario.

    Count underlying origins conservatively; different ciphers or transforms
    of one counter or interval do not constitute independent evidence.
    """
    groups = {}
    for family, rows in (("milestone", milestone_rows), ("temporal", temporal_rows)):
        for row in rows:
            key = normalize_text(row["expression"])
            group = groups.setdefault(
                key,
                {
                    "expression": row["expression"],
                    "values": set(),
                    "origins": set(),
                    "families": set(),
                    "evidence": [],
                },
            )
            group["values"].add(row["value"])
            group["families"].add(family)
            origin = (
                (family, row["counter"])
                if family == "milestone"
                else (family, row["start_date"], row["end_date"])
            )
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
    return sorted(
        result,
        key=lambda g: (
            -int(g["cross_domain"]),
            -g["distinct_origins"],
            -len(g["values"]),
            g["expression"],
        ),
    )


def expression_family(role):
    if role.startswith(("first_name","last_name","player_")):
        return "player"
    if role.startswith(("team_", "opponent_", "arena_")):
        return role.split("_")[0]
    return role


def ranked_links(milestones, temporal):
    """Una entrada por valor. No inflar la fuerza con alias ni grupos solapados."""
    groups = {}
    for origin, rows in (("milestone", milestones), ("date", temporal)):
        for index, row in enumerate(rows):
            key = row["value"]
            if key < 10:
                continue
            group = groups.setdefault(
                key, dict(value=key, roles=set(), direct=set(), references=[])
            )
            role = row["expression_role"]
            # An identical normalized expression cannot create a second family.
            phrase = normalize_text(row["expression"])
            family = group.setdefault("phrases", {}).setdefault(phrase,expression_family(role))
            direct = (
                row["operation"] == "EXACT_EQUALITY"
                if origin == "milestone"
                else not row["operation"].startswith("CONCAT") and not row.get("path")
            )
            families = {family, origin}
            if origin == "milestone" and direct and row["counter"] == "dd":
                group["direct_dd"] = True
                if role in ("double_double","player_dd"):
                    group["dd_target"]=True
            group["roles"].update(families)
            if direct:
                group["direct"].update(families)
            group["references"].append([origin, index])
    result = []
    for group in groups.values():
        if "milestone" not in group["roles"] or len(group["roles"]) < 3:
            continue
        group.pop("phrases")
        for k in ("roles", "direct"):
            group[k] = sorted(group[k])
        group["primary"] = bool(group.get("direct_dd") and "date" in group["direct"])
        direct=set(group["direct"])
        contextual=bool(direct & {"player","team","opponent","arena"})
        anchor=group.get("dd_target",False)
        group["grade"]=("S" if anchor and contextual and group["primary"] else
                        "A+" if anchor and (contextual or group["primary"]) else
                        "A" if group.get("direct_dd") else
                        "B" if "milestone" in direct else "C")
        result.append(group)
    return sorted(
        result,
        key=lambda g: (
            ("S","A+","A","B","C").index(g["grade"]),
            -int(g["primary"]),
            -int(g.get("direct_dd", False)),
            -int("milestone" in g["direct"]),
            -len(g["direct"]),
            -len(g["roles"]),
            g["value"],
        ),
    )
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
        if len(g["expressions"])<2 or len(g["origins"])<2 or len({expression_family(r) for r in g["roles"]})<2:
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
