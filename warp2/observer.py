# WARP2/warp2/observer.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/observer.py
#  Used by   : a person, from a shell: python -m warp2.run window
#  Uses      : warp2/work/loop.py and, through it, every piece that can report
#              on itself. Reads only — it never writes to the record.
#  Description:
#    One page saying where everything stands: the ledger, the projects, the
#    gate's own standing, the models, the tag network, what is half-done, and
#    the last actions taken.
#  User intention (Andrew, 2026-08-27):
#    "we need to see what is working and what does not." A number nobody looks
#    at is a number nobody has. This is the looking.
#  IT IS READ-ONLY, AND THAT IS THE WHOLE POINT. An observer that can change
#  what it observes is a second writer nobody accounted for; WARP's window was
#  read-only for the same reason and it is the one thing about it worth keeping.
# ============================================================================
from __future__ import annotations

import html
import json
import time
from pathlib import Path

from warp2.util import atomic_write_bytes

from warp2.util import now_iso
from warp2.work import sources

# How many recent actions the page shows. Enough to see what a run just did,
# few enough that the page stays a page rather than becoming the journal.
RECENT = 40


def snapshot(machine) -> dict:
    """Everything the page shows, gathered once, as plain values.

    Intention: gathering and rendering are separate so the numbers can be
    tested without parsing HTML — and so a second way of showing them later
    does not have to re-derive any of it.
    """
    ledger = machine.queue.ledger()
    gate = machine.gate.health() if machine.gate else {}
    projects = [{**machine.projects.state(name),
                 "name": name,
                 "areas_detail": machine.projects.areas(name)}
                for name in machine.projects.names()]
    entries = list(machine.pathway.entries())[-RECENT:]
    # Intention: If the observer's own pathway only has startup notices, inspect the active journals
    if len(entries) <= 1:
        journals_dir = machine.state / "journals"
        candidates = []
        if journals_dir.is_dir():
            for name in ("continuous.jsonl", "web.jsonl", "run.jsonl"):
                p = journals_dir / name
                if p.is_file():
                    try:
                        candidates.append((p.stat().st_mtime, p))
                    except OSError:
                        pass
            candidates.sort(reverse=True)
        if candidates:
            from warp2.record.journal import last_lines
            for _, jf in candidates:
                raw_lines = last_lines(jf, RECENT)
                parsed = []
                for line in raw_lines:
                    try:
                        parsed.append(json.loads(line))
                    except Exception:  # Intention: a torn or half-written journal line is skipped; the other recent lines are still shown.
                        pass
                if parsed:
                    entries = parsed[-RECENT:]
                    break

    last = entries[-1] if entries else {}
    last_ts = str(last.get("ts") or last.get("at") or "")
    try:
        age = max(0.0, time.time() - __import__("datetime").datetime.fromisoformat(last_ts).timestamp())
    except (ValueError, TypeError, OSError):
        age = None

    # Check whether runner processes are alive via heartbeats in state/lanes
    lanes_dir = machine.state / "lanes"
    card_beat = lanes_dir / "card.beat"
    web_beat = lanes_dir / "web.beat"
    now_ts = time.time()
    card_alive = card_beat.is_file() and (now_ts - card_beat.stat().st_mtime <= 120)
    web_alive = web_beat.is_file() and (now_ts - web_beat.stat().st_mtime <= 120)
    runners_alive = card_alive

    progress_state = ("halted" if machine.pathway.stop.raised() else
                      "progressing" if runners_alive or (age is not None and age <= 300) else
                      "waiting" if not last else "blocked")
    interrupted = machine.pathway.receipts.unconfirmed()
    unconfirmed = sources.unconfirmed_effects(machine.pathway.receipts)
    from warp2.work.metrics import RunMetrics
    runtime_hours = max(sum(float(e.get("seconds") or 0.0) for e in entries) / 3600.0, 1e-9)
    adaptive_metrics = RunMetrics(
        mode="adaptive", hours=runtime_hours, verified_work=int(ledger.get("done", 0)),
        useful_gain=float(ledger.get("share_done", 0.0)),
        failures=int(ledger.get("sunk", 0)),
        starvation_seconds=float(age or 0.0) if progress_state == "blocked" else 0.0,
    ).rates()
    return {
        "at": now_iso(),
        "progress": {"state": progress_state, "age_seconds": age,
                      "last_verb": str(last.get("verb") or ""),
                      "last_target": str(last.get("target") or ""),
                      "runner_alive": card_alive, "web_alive": web_alive,
                      "degraded": bool(card_alive and not web_alive)},
        "root": str(machine.root),
        "halted": machine.pathway.stop.raised(),
        "halted_why": str(machine.pathway.stop.record().get("reason", "")),
        "ledger": ledger,
        "adaptive_metrics": adaptive_metrics,
        "projects": projects,
        "gate": gate,
        "models": machine.fleet.standing("build") if machine.fleet else [],
        "model_health": machine.fleet.health() if machine.fleet and hasattr(machine.fleet, "health") else [],
        "readings": [{"name": config.name,
                      "weight": machine.tagnet.weight(config.name, "context")}
                     for config in machine.tagnet.configurations()],
        "terms": machine.overgraph.overview(limit=18),
        "sittings": _sittings_of(machine),
        "held": machine.questions.open_questions()[:10],
        "needs": machine.needs.standing(),
        "open_needs": machine.needs.open_needs()[:12],
        "findings": machine.look.findings()[:12],
        "wired": machine.cascade.registered(),
        "cascade": machine.cascade.report(),
        "unconfirmed": len(unconfirmed),
        "retryable_attempts": len(interrupted) - len(unconfirmed),
        "unfinished_writes": len(machine.writes.unfinished()),
        "recent": [{"verb": e.get("verb", ""), "target": e.get("target", ""),
                    "outcome": e.get("outcome", ""), "seconds": e.get("seconds", 0.0),
                    "error": str(e.get("error", ""))[:160]} for e in reversed(entries)],
        "open_items": machine.queue.open_items()[:20],
    }


def write(machine, where: Path | None = None) -> Path:
    """Write the page and return where it went."""
    seen = snapshot(machine)
    path = Path(where) if where else Path(machine.pathway.state) / "window.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(path, render(seen).encode("utf-8"))
    return path


# Intention: ONE FILE, NOTHING FETCHED. The page has to open from a folder on a
# machine that may have no network at all, so every style is inline and there
# is not a single external reference. It reads in both light and dark because
# the colours are declared for both rather than assumed.
def render(seen: dict) -> str:
    ledger = seen["ledger"]
    share = ledger.get("share_done", 0.0)
    parts = [_HEAD, f"<h1>WARP2</h1><p class=sub>{_e(seen['root'])} · {_e(seen['at'])}</p>"]

    # Intention: ROW 7.19, AS FAR AS IT HONESTLY GOES. WARP wanted a read-only
    # observer with an ALL_STOP button. A button needs something listening, and
    # something listening is a daemon — so this page cannot have one and says
    # so, rather than pretending. What it CAN do is make the stop the first
    # thing on the page, state whether it is currently raised, and give the two
    # exact ways to raise it so nobody has to remember either. A control a
    # person cannot find in a panic is the same as no control.
    if seen["halted"]:
        parts.append(f"<div class='card stop'><b>ALL_STOP IS RAISED.</b> "
                     f"{_e(seen['halted_why'])}<br>"
                     f"Nothing will run until it is cleared: "
                     f"<code>python -m warp2.run clear</code></div>")
    else:
        parts.append("<div class='card stop'><b>TO STOP EVERYTHING:</b> "
                     "double-click <code>ALL_STOP.bat</code>, or run "
                     "<code>python -m warp2.run stop &lt;why&gt;</code>."
                     "<br><span class=sub>Not a button: a button needs "
                     "something listening, and nothing here runs on its own. "
                     "ALL_STOP is not raised right now.</span></div>")

    parts.append("<div class=row>"
                 + _tile("done", ledger.get("done", 0))
                 + _tile("open", ledger.get("open", 0))
                 + _tile("set down", ledger.get("sunk", 0))
                 + _tile("share done", f"{share:.0%}")
                 + "</div>")
    room = ledger.get("capacity_by_kind") or {}
    if room:
        parts.append("<div class=card><h2>Room, per kind of work</h2>"
                     + "".join(
                         f"<p>{_e(kind)}: <b>{ledger['open_by_kind'][kind]}</b> open "
                         f"of {room[kind]}</p>" for kind in sorted(room))
                     + "<p class=dim>Different work has different service times, so "
                       "the bound is per kind — one kind finishing quickly may not "
                       "buy room for a kind that does not.</p></div>")

    parts.append(_projects(seen["projects"]))
    progress = seen.get("progress") or {}
    parts.append(_card("Progress", f"<p><b>{_e(progress.get('state', 'unknown'))}</b>"
                       f" · last action {_e(progress.get('last_verb', ''))}"
                       f" · {_e(progress.get('last_target', ''))}</p>"))
    parts.append(_gate(seen["gate"]))
    parts.append(_models(seen["models"], seen["readings"], seen.get("model_health", [])))
    parts.append(_wiring(seen))
    parts.append(_held(seen))
    parts.append(_sittings(seen))
    parts.append(_research(seen))
    parts.append(_terms(seen["terms"]))
    parts.append(_halfdone(seen))
    parts.append(_queue(seen["open_items"]))
    parts.append(_recent(seen["recent"]))
    parts.append("<p class=sub>This page is read-only. It never writes to the "
                 "record — an observer that can change what it observes is a "
                 "second writer nobody accounted for.</p></body>")
    return "\n".join(parts)


def _projects(projects: list) -> str:
    """One section per project, with a bar and a line per area.

    Intention: an empty section that says nothing makes a person go and read
    the code. This one says the command to type instead.
    """
    if not projects:
        return _card("Projects", "<p class=none>None. "
                     "<code>warp2.run projects open &lt;name&gt; &lt;what for&gt;</code></p>")
    rows = []
    for project in projects:
        bar = _bar(project["share_built"])
        rows.append(f"<h3>{_e(project['name'])} "
                    f"<span class=dim>{project['built']}/{project['areas']} files present</span></h3>"
                    f"{bar}<p class=dim>{_e(project['intention'][:220])}</p>")
        if project["areas_detail"]:
            items = "".join(
                f"<li>{'✓' if area['built'] else '·'} <b>{_e(area['name'])}</b> "
                f"<span class=dim>{_e(area['intention'][:140])}</span></li>"
                for area in project["areas_detail"])
            rows.append(f"<ul class=areas>{items}</ul>")
        else:
            rows.append("<p class=none>No areas — so nothing to build. "
                        "<code>projects area &lt;project&gt; &lt;name&gt; &lt;what for&gt;</code></p>")
    return _card("Projects", "<p class=dim>File presence does not establish passing tests, integration, or project acceptance.</p>" + "".join(rows))


def _gate(gate: dict) -> str:
    """The gate's own standing, with its own defects called out first.

    Intention: a clause nothing can pass and a clause nothing ever fails are
    defects in the GATE, not in the work, and they call for opposite responses
    to a low acceptance rate. WARP could tell none of the three apart.
    """
    if not gate:
        return ""
    head = (f"<p>{gate.get('judged', 0)} judged · "
            f"{gate.get('accepted', 0)} accepted · {gate.get('refused', 0)} refused</p>")
    trouble = ""
    for name, why in (("unpassable", "nothing has ever passed it"),
                      ("inert", "nothing has ever failed it"),
                      ("unactionable", "it complains and is never fixed")):
        for clause in gate.get(name, ()):
            trouble += (f"<div class=alert><b>{_e(clause)}</b> — {why}. "
                        f"That is a defect in the gate, not in the work.</div>")
    rows = "".join(_clause_row(row) for row in
                   sorted(gate.get("clauses", ()),
                          key=lambda r: (-r["fired"], r["clause"])))
    table = ("<table><tr><th>clause</th><th>fired</th><th>passed</th>"
             f"<th>fixed next try</th></tr>{rows}</table>") if rows else ""
    return _card("The gate", head + trouble + table)


# Intention: one row of the gate's own scoreboard. Written out rather than
# inlined because the repair rate is the interesting number and it may be
# absent — a clause that has never complained has no rate, and printing 0%
# there would say something false about it.
def _clause_row(row: dict) -> str:
    rate = "—" if row["repair_rate"] is None else f"{row['repair_rate']:.0%}"
    return (f"<tr><td>{_e(row['clause'])}</td><td class=n>{row['fired']}</td>"
            f"<td class=n>{row['passed']}</td><td class=n>{rate}</td></tr>")


def _models(models: list, readings: list, health: list | None = None) -> str:
    """Intention: the Models card of the page: each model's weight and trials, tag readings and health, or
    a plain note that no models are set up."""
    if models:
        body = "".join(f"<tr><td>{_e(row['model'])}</td><td class=n>{row['weight']}</td>"
                       f"<td class=n>{row['trials']}</td></tr>" for row in models)
        body = ("<table><tr><th>model</th><th>weight</th><th>trials</th></tr>"
                f"{body}</table>")
    else:
        body = ("<p class=none>No models on this machine, so nothing can do the "
                "work that needs one. Write a <code>models.json</code>.</p>")
    if readings:
        body += ("<p class=dim>Readings of the tag network: "
                 + ", ".join(f"{_e(r['name'])} <b>{r['weight']}</b>" for r in readings)
                 + "</p>")
    if health:
        body += ("<p class=dim>Health: " + ", ".join(
            f"{_e(row['model'])} <b>{_e(row['state'])}</b>"
            f" ({row['failures']} failures, {row['probes']} probes)"
            for row in health) + "</p>")
    return _card("Models", body)


# Intention: reading the seals is a file walk, and a page that cannot be drawn
# because a lane would not open is worse than a page with one section missing.
def _sittings_of(machine) -> list:
    from warp2.work.session import sittings
    try:
        return sittings(machine.pathway, limit=8)
    except OSError:
        return []


def _wiring(seen: dict) -> str:
    """What is hung on what, and what the last chain of causation cost.

    Intention: automation is wired into the definitions, so the page shows the
    wiring rather than a list of things that happen by convention. And the
    refusals are here because "could not afford it" and "did not try" must not
    look the same — WARP lost a research emission to exactly that.
    """
    wired = seen.get("wired") or {}
    if not wired:
        return ""
    body = "".join(f"<p><b>{_e(trigger)}</b> → "
                   + ", ".join(f"<span class=tag>{_e(name)}</span>" for name in names)
                   + "</p>" for trigger, names in sorted(wired.items()))
    chain = seen.get("cascade") or {}
    if chain.get("emissions"):
        body += (f"<p class=dim>{chain['emissions']} emission(s), "
                 f"{chain['fired']} fired, deepest {chain['deepest']}, "
                 f"energy {chain['spent']:.2f} of {chain['deposited']:.2f} spent"
                 f"{', account balances' if not chain['balance_error'] else ' — THE ACCOUNT DOES NOT BALANCE'}"
                 f"</p>")
    for refused in (chain.get("unaffordable") or ())[:6]:
        body += (f"<div class=alert>asked for <b>{_e(refused['trigger'])}</b> "
                 f"and could not: {_e(refused['reason'])}</div>")
    for failed in (chain.get("failed") or ())[:6]:
        body += f"<div class=alert>{_e(failed)}</div>"
    return _card("What follows what", body)


def _held(seen: dict) -> str:
    """What a person is holding, and what it stops.

    Intention: a hold nobody can see is a stall. It goes near the top, because
    a held thing explains a queue that is not moving better than any other
    number on this page. Guidance notes (to_ask) do not hold the work;
    the system proceeds autonomously and uses his input to make it better.
    """
    held = seen.get("held") or ()
    if not held:
        return ""
    blocking = [r for r in held if r.get("kind") in ("user_question", "required_need")]
    guidance = [r for r in held if r.get("kind") == "to_ask"]
    cards = []
    if blocking:
        rows = "".join(f"<div class=alert><b>{_e(row['about'])}</b> is held — "
                       f"{_e(row['text'])}<div class=dim>{_e(row['question'])}</div></div>"
                       for row in blocking)
        cards.append(_card("Held until you answer", rows))
    if guidance:
        rows = "".join(f"<div class=alert style='border-left-color: #64748B;'><b>{_e(row['about'])}</b> — "
                       f"{_e(row['text'])} <span class=dim>(work continues autonomously)</span><div class=dim>{_e(row['question'])}</div></div>"
                       for row in guidance[:6])
        cards.append(_card("Awaiting your guidance (running autonomously)", rows))
    return "".join(cards)


def _sittings(seen: dict) -> str:
    """Every sitting, with how it ended.

    Intention: WARP recorded 257 opens and 125 seals — half its sittings had no
    end, so "what did that afternoon do" had no answer. Here every one has both.
    """
    rows = seen.get("sittings") or ()
    if not rows:
        return ""
    body = "".join(
        f"<tr><td>{_e(row['role'])}</td><td class=dim>{_e(str(row['opened'])[:19])}</td>"
        f"<td class=n>{row['seconds']:.1f}s</td><td class=n>{row['passes']}</td>"
        f"<td class=n>{row['actions']}</td>"
        f"<td class=n>{row['health_at_close']}</td>"
        f"<td class=dim>{_e(row['ended_because'])}"
        # Intention: a forced stop shows the cause the record proves (Muse 534).
        f"{_e(' — cause: ' + str(row['stop_cause'])) if row.get('stop_cause') else ''}"
        f"</td></tr>" for row in reversed(rows))
    return _card("Sittings",
                 "<table><tr><th>role</th><th>opened</th><th>took</th><th>passes</th>"
                 f"<th>actions</th><th>health</th><th>ended because</th></tr>{body}</table>")


def _research(seen: dict) -> str:
    """What is not known, and what looking has found.

    Intention: WARP kept 469 of these in a 3 MB file and its 7.2% answer rate
    was in there where nobody read it. A number nobody looks at is a number
    nobody has.
    """
    standing = seen.get("needs") or {}
    if not standing.get("asked"):
        return ""
    body = (f"<p>{standing['asked']} asked · {standing['answered']} answered · "
            f"{standing['open']} open · {standing['set_down']} set down "
            f"<b>({standing['share_answered']:.0%})</b></p>")
    for row in seen.get("open_needs", ()):
        body += (f"<p>· {_e(row['question'])} "
                 f"<span class=dim>about {_e(row['about'])}, "
                 f"{row['attempts']} attempt(s)</span></p>")
    for row in seen.get("findings", ()):
        sources = "".join(f"<div class=dim>{_e(source)}</div>"
                          for source in row["sources"])
        body += (f"<p>✓ {_e(row['question'])} "
                 f"<span class=dim>confidence {row['confidence']} — research "
                 f"informs, it never proves</span>{sources}</p>")
    return _card("What it does not know", body)


def _terms(terms: list) -> str:
    """The tag network read as a picture — the widest terms that still discriminate."""
    if not terms:
        return ""
    shown = "".join(f"<span class=tag>{_e(str(term))}</span>" for term in terms)
    return _card("What the tag network sees", shown)


def _halfdone(seen: dict) -> str:
    """What was begun and never confirmed.

    Intention: each one is an effect that may or may not have landed, and the
    only safe reading is "unknown". Saying nothing when there are none is the
    other half of saying so when there are.
    """
    total = seen["unconfirmed"] + seen["unfinished_writes"]
    if not total:
        retryable = seen.get("retryable_attempts", 0)
        note = (f" {retryable} interrupted loop attempt(s) may safely be retried."
                if retryable else "")
        return _card("Half-done", "<p class=ok>No durable effect was begun and left "
                                  f"unconfirmed.{_e(note)}</p>")
    return _card("Half-done",
                 f"<div class=alert>{seen['unconfirmed']} step(s) with no receipt "
                 f"and {seen['unfinished_writes']} write(s) with no receipt. Each one "
                 f"is an effect that may or may not have landed.</div>")


def _queue(items: list) -> str:
    """What is open, and how each one will be known to be done.

    Intention: the verification travels with the item everywhere else, so it
    travels here too — a queue that shows work without showing how it closes
    is a list of hopes.
    """
    if not items:
        return _card("Open work", "<p class=ok>Nothing is open.</p>")
    rows = "".join(f"<tr><td>{_e(item['kind'])}</td><td>{_e(item['target'])}</td>"
                   f"<td class=n>{item['rank']:.2f}</td>"
                   f"<td class=dim>{_e(item['verification'][:90])}</td></tr>"
                   for item in items)
    return _card("Open work",
                 "<table><tr><th>kind</th><th>about</th><th>rank</th>"
                 f"<th>how it will be known to be done</th></tr>{rows}</table>")


def _recent(recent: list) -> str:
    """The last actions, newest first, with what each one said."""
    if not recent:
        return _card("Lately", "<p class=none>Nothing has run yet.</p>")
    rows = "".join(
        f"<tr><td>{_e(row['verb'])}</td><td>{_e(row['target'])}</td>"
        f"<td class='n {_state(row['outcome'])}'>{_e(row['outcome'])}</td>"
        f"<td class=n>{row['seconds']:.2f}s</td>"
        f"<td class=dim>{_e(row['error'])}</td></tr>" for row in recent)
    return _card("Lately",
                 "<table><tr><th>did</th><th>to</th><th>outcome</th><th>took</th>"
                 f"<th>said</th></tr>{rows}</table>")


# -- the small pieces --------------------------------------------------------

def _card(title: str, body: str) -> str:
    """One titled section. The page is made of these and nothing else."""
    return f"<div class=card><h2>{_e(title)}</h2>{body}</div>"


def _tile(label: str, value) -> str:
    """One big number with its name under it."""
    return f"<div class=tile><div class=v>{_e(str(value))}</div><div class=l>{_e(label)}</div></div>"


def _bar(share: float) -> str:
    """How far along, as a bar. Clamped, because a share outside 0..1 is a bug somewhere else and must not draw off the edge here."""
    pct = max(0.0, min(1.0, float(share))) * 100
    return f"<div class=bar><div style='width:{pct:.1f}%'></div></div>"


# Intention: the outcome decides the colour, and the names are the record's own
# words rather than a second vocabulary invented for the page.
def _state(outcome: str) -> str:
    if outcome in ("ok", "already_done"):
        return "good"
    if outcome in ("refused", "halted", "cancelled"):
        return "warn"
    return "bad" if outcome else ""


def _e(value) -> str:
    """Intention: make any value safe to put in the HTML page."""
    return html.escape(str(value), quote=True)


_HEAD = """<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>WARP2</title><style>
:root{--ink:#16181d;--dim:#5f6672;--bg:#f7f8fa;--card:#fff;--line:#e3e6eb;
      --good:#1a7f4b;--warn:#8a5a00;--bad:#a32020;--accent:#2b5fd9;}
@media (prefers-color-scheme:dark){:root{--ink:#e7e9ee;--dim:#98a0ad;--bg:#12141a;
      --card:#191c23;--line:#2a2f3a;--good:#4ec98a;--warn:#e0a94a;--bad:#f0736b;
      --accent:#7aa2ff;}}
*{box-sizing:border-box}
body{margin:0;padding:28px 20px 48px;background:var(--bg);color:var(--ink);
     font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;
     max-width:1080px;margin-inline:auto}
h1{font-size:26px;margin:0 0 2px}h2{font-size:15px;margin:0 0 12px;
   text-transform:uppercase;letter-spacing:.08em;color:var(--dim)}
h3{font-size:16px;margin:18px 0 6px}
.sub{color:var(--dim);margin:0 0 22px;font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;
      padding:18px 20px;margin:0 0 16px}
.card.stop{border-color:var(--bad);color:var(--bad)}
.row{display:flex;gap:12px;flex-wrap:wrap;margin:0 0 16px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:12px;
      padding:14px 18px;min-width:112px;flex:1}
.tile .v{font-size:26px;font-weight:600;line-height:1.1}
.tile .l{color:var(--dim);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
table{width:100%;border-collapse:collapse;font-size:13.5px;display:block;
      overflow-x:auto;white-space:nowrap}
th{text-align:left;color:var(--dim);font-weight:500;font-size:12px;
   text-transform:uppercase;letter-spacing:.05em;padding:6px 10px 6px 0;
   border-bottom:1px solid var(--line)}
td{padding:6px 10px 6px 0;border-bottom:1px solid var(--line);vertical-align:top}
td.n{text-align:right;font-variant-numeric:tabular-nums}
.dim{color:var(--dim)}.good{color:var(--good)}.warn{color:var(--warn)}.bad{color:var(--bad)}
.ok{color:var(--good)}.none{color:var(--dim)}
.alert{border-left:3px solid var(--warn);padding:8px 12px;margin:8px 0;
       background:color-mix(in srgb,var(--warn) 8%,transparent);border-radius:0 6px 6px 0}
.bar{height:7px;background:var(--line);border-radius:99px;overflow:hidden;margin:6px 0}
.bar div{height:100%;background:var(--accent)}
ul.areas{list-style:none;padding:0;margin:8px 0}
ul.areas li{padding:3px 0}
.tag{display:inline-block;background:var(--bg);border:1px solid var(--line);
     border-radius:99px;padding:2px 10px;margin:2px 4px 2px 0;font-size:12.5px}
code{background:var(--bg);border:1px solid var(--line);border-radius:5px;
     padding:1px 6px;font-size:12.5px}
</style><body>"""
