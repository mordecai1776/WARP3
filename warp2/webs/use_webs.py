# WARP3/warp2/webs/use_webs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/use_webs.py
#  Used by   : warp2/webs/builder.py.
#  Uses      : warp2/webs/home.py, warp2/webs/settings.py (resolution),
#              warp2/webs/arbiter.py (members set apart by the oracle),
#              warp2/webs/eat_old.py (the old webs' links, given),
#              warp2/webs/web_tags.py (existing web tags keep their names);
#              igraph + leidenalg when they are installed (pip), else the
#              small local-moving version below.
#  Description:
#    The use webs: groups found in the use links' strengths. Leiden is used
#    when it is there, because it proves every group it finds is connected.
#    The fallback moves each thing to the group it is most tied to until
#    nothing moves, then splits every group into its connected pieces, so
#    the same promise holds either way. A web is a group, so one thing alone
#    is not a web. Found again from the links every turn: the same links
#    always give the same webs.
#  User intention (Andrew, 2026-09-24): webs "that continually self assemble
#    from use."
# ============================================================================
from __future__ import annotations


from warp2.webs import settings
from warp2.webs.home import db, tick

USE = "use"


def _graph(pairs) -> dict:
    """Intention: {thing: {neighbour: weight}} from the links."""
    graph: dict = {}
    for a, b, w in pairs:
        graph.setdefault(a, {})[b] = graph.setdefault(a, {}).get(b, 0.0) + w
        graph.setdefault(b, {})[a] = graph.setdefault(b, {}).get(a, 0.0) + w
    return graph


def _leiden(graph: dict, resolution: float):
    """Intention: Leiden's groups, or None when it is not installed."""
    try:
        import igraph
        import leidenalg
    except ImportError:
        return None
    names = sorted(graph)
    index = {n: i for i, n in enumerate(names)}
    edges, weights = [], []
    for a in names:
        for b, w in graph[a].items():
            if index[a] < index[b]:
                edges.append((index[a], index[b]))
                weights.append(w)
    g = igraph.Graph(n=len(names), edges=edges)
    g.es["weight"] = weights
    part = leidenalg.find_partition(g, leidenalg.RBConfigurationVertexPartition, weights="weight",
                                    resolution_parameter=float(resolution), seed=0)
    return [[names[i] for i in group] for group in part]


def _local_moving(graph: dict, resolution: float) -> list:
    """Each thing moved to the group it gains most by joining, until none moves.

    Intention: the modularity gain with a resolution, same as Leiden's
    first phase; in sorted order so it always gives the same groups.
    """
    names = sorted(graph)
    strength = {n: sum(graph[n].values()) for n in names}
    total = sum(strength.values()) or 1.0
    group = {n: n for n in names}
    held = dict(strength)
    moved = True
    while moved:
        moved = False
        for n in names:
            own = group[n]
            held[own] -= strength[n]
            ties: dict = {}
            for m, w in graph[n].items():
                ties[group[m]] = ties.get(group[m], 0.0) + w
            best, gain = own, ties.get(own, 0.0) - resolution * strength[n] * held[own] / total
            for g, w in sorted(ties.items()):
                score = w - resolution * strength[n] * held[g] / total
                if score > gain + 1e-12:
                    best, gain = g, score
            group[n] = best
            held[best] = held.get(best, 0.0) + strength[n]
            moved = moved or best != own
    out: dict = {}
    for n, g in group.items():
        out.setdefault(g, []).append(n)
    return list(out.values())


def connected(graph: dict, members) -> list:
    """Intention: a group split into its connected pieces, using only the links inside it."""
    left, pieces = set(members), []
    while left:
        start = min(left)
        piece, frontier = {start}, [start]
        while frontier:
            n = frontier.pop()
            for m in graph.get(n, {}):
                if m in left and m not in piece:
                    piece.add(m)
                    frontier.append(m)
        left -= piece
        pieces.append(sorted(piece))
    return pieces


def find(pairs, resolution: float) -> list:
    """Intention: the use webs from the links — every one connected, none a single thing."""
    graph = _graph(pairs)
    groups = _leiden(graph, resolution)
    if groups is None:
        groups = _local_moving(graph, resolution)
    webs = []
    for group in groups:
        webs.extend(p for p in connected(graph, group) if len(p) > 1)
    return sorted(webs, key=lambda w: (-len(w), w))



def hub(graph: dict, members) -> str:
    """Intention: the member most tied inside the web — what the web is known by."""
    inside = set(members)
    return max(sorted(members), key=lambda n: sum(w for m, w in graph.get(n, {}).items() if m in inside))


def write(state_dir, pairs) -> dict:
    """Intention: the use webs found again and put in place of the last ones; what was found."""
    from warp2.webs import arbiter, eat_old, order, web_tags
    # Intention: THE OLD WEBS' CONNECTIONS COUNT TOO. What they joined (the
    # same thing named in two webs) is given, so it never fades, and it
    # weighs as much as the learned given_lead says given knowledge should.
    lead = settings.value(state_dir, "given_lead")
    pairs = list(pairs) + [(a, b, lead) for a, b in eat_old.given_links(state_dir)]
    graph = _graph(pairs)
    webs = find(pairs, settings.value(state_dir, "resolution"))
    con = db(state_dir)
    with con:
        now = tick(con)
        before = order.members_of(con, USE)
        groups = []
        for members in webs:
            top = hub(graph, members)
            members = [m for m in members if m == top or not arbiter.apart(con, top, m)]
            if len(members) > 1:
                groups.append((top, members))
        # Intention: EXISTING WEB TAGS KEEP THEIR NAMES (web_tags.py): a group
        # that shares enough with a web tag already there IS that web, changed;
        # only a group that fits none becomes a new web tag, a child of the one
        # it shares most with.
        ids = web_tags.match(before, [m for _t, m in groups], settings.value(state_dir, "vigilance"), USE, now)
        web_tags.parents(con, ids)
        con.executemany("DELETE FROM member WHERE web = ?", [(w,) for w in before])
        con.execute("DELETE FROM web WHERE kind = ?", (USE,))
        for (top, members), (wid, _parent) in zip(groups, ids):
            inside = set(members)
            con.execute("INSERT OR REPLACE INTO web VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (wid, USE, top, len(members), 0.5, 0.0, 0.0, now))
            for m in members:
                total = sum(graph[m].values()) or 1.0
                share = sum(w for o, w in graph[m].items() if o in inside) / total
                con.execute("INSERT OR REPLACE INTO member VALUES (?, ?, ?)", (wid, m, share))
        order.carry(con, before, order.members_of(con, USE))
    con.close()
    return {"webs": len(groups), "things": len(graph),
            "kept": sum(1 for wid, _p in ids if wid in before), "new": sum(1 for wid, _p in ids if wid not in before)}
