# `warp2/app`

66 files of code (11,932 lines), 26 test files (2,518 lines). Made by `bench/code_map.py` from each file's own header.

> What keeps the one window lean.

## Code

### `warp2/app/__init__.py` (19 lines)

The one window: everything a person sees of WARP3 — the chat, the work, the models, the KG and its webs and tags, the make cycle, the problems, the pictures, the games, the projects and the system map — as pages of one Fluent-style window (PySide6 + PySide6-Fluent-Widgets, live charts with pyqtgraph). It reads the machine from the side, never blocks it, and writes nothing but what a person asks for (a stop, a chat turn, an approval), through the same doors the old windows used.

- **Used by:** WARP3.bat (python -m warp2.app), warp2/run.py (`cockpit`, `ask`).
- **Uses:** nothing itself — each file here is one small part.
- **User intention:** "we will remake the gui parts into one window and upgrade to the best looking set up we can get after some research on the topic" — chosen: PySide6 + Fluent.

### `warp2/app/__main__.py` (20 lines)

Opens the one window.

- **Used by:** `python -m warp2.app [root] [state]` (WARP3.bat).
- **Uses:** warp2/app/main.py (launch).
- **User intention:** one launcher, one window.

### `warp2/app/capabilities.py` (356 lines)

What the warp can do, and everything it has done with each. A capability is found, never listed by hand: every side step the warp has (its verb and what its code says it is for), every phase of its action cycle, and every kind of work its queue has ever held (build, test, research...). A new side step, phase or kind of work is a new capability, so the window grows a tab for it by itself. For one capability: its runs from the journals (when, how it ended, how long, what it said), its measured cost, its graded answers, and whether it is running now. Everything the warp does that is none of these is its own running — kept as one capability of its own, so nothing is left out.

- **Used by:** warp2/app/window.py (a tab for each capability, and new tabs as new ones appear), warp2/app/pages/capability.py (what one capability shows), warp2/app/pages/capabilities.py (all of them), warp2/app/parts/now_view.py (which one is running now), warp2/app/pages/home.py (the outline), warp2/app/tests/.
- **Uses:** warp2/work/side/turns.py (ORDER — every side step the warp has), warp2/work/phases.py (ORDER — the phases of the action cycle), warp2/record/journal.py (last_lines), warp2/train/ outputs.py (the graded answers of a kind), warp2/app/record_index.py (each verb's whole record), state/deadlines.json (what each step costs, measured); stdlib json, time, pathlib.
- **User intention:** "we need it to have a tabs on the capabilities and we need have ones to watch what it dose whit as much info about that thing that we can have it give" — "make new tabs when it grows a capability" — "So a tab for all it has and what it does."

### `warp2/app/chat_centre.py` (194 lines)

The Action Centre's logic, run behind the one window. Nothing about how the conversation works changes — he talks, it answers out of what is true, nothing is stored until he says yes. Only the showing changes: where the old window drew into Tk, this says so through signals the pages listen to, always on the window's own thread; slow work runs on the same one background thread the old window used.

- **Used by:** warp2/app/pages/{chat,pictures,games}.py.
- **Uses:** warp2/ask/window.py (ActionCentre — every rule of the conversation, the approvals, the pictures and games, kept as they are), PySide6 (QObject, Signal, QTimer, QFileDialog).
- **User intention:** the old windows' parts in one window.

### `warp2/app/code_map.py` (213 lines)

The warp's code as it is on disk: every Python file under the tree, folder by folder; for one file, the header every file carries (its pathway, what uses it, what it uses, what it is, what it is for) and its parts — each class and function, where it starts, and the first line of what it says it is for. What a file uses and what uses it are read from the headers and from its imports, and turned into the files they name, so a person can walk from one file to the next.

- **Used by:** warp2/app/pages/structure.py (the code structure tab), warp2/app/tests/test_structure.py.
- **Uses:** stdlib ast, pathlib, re.
- **User intention:** "also we need to add in the code structure like was in there before it should be a tab" — and "we need the structure and all that in there".

### `warp2/app/feed.py` (356 lines)

What the window knows about the machine, read away from the window so it never freezes: a full reading (the snapshot) and a quick one (stopped or running, and what it is doing). The full reading is taken again after a pause that grows with how long it took — a slow store is read less often — and every reading keeps a short history, so the charts show how things moved, not only where they are. 2026-11-08 (BUILD_LOG 1455): the quick reading also carries the main runner's step in flight (the journals only get a line when a step ends, so a two-hour step was never shown) and the memory floor the runner really waits on; each part is read on its own, so one that fails says "can't tell" instead of "not running" or freezing the rest. 2026-11-09 (BUILD_LOG 1479): the floor is read paced by its own cost (parts/paced.py) - it walks every process on the machine.

- **Used by:** warp2/app/window.py (one feed for the whole window; each page takes it only while shown - warp2/app/lean/slot.py).
- **Uses:** PySide6.QtCore (QObject, QThread, Signal), warp2/ui/snapshot.py (ObserverSnapshot — the same read-only gather the old cockpit used; PARTS, read_part, compose - each part on its own clock), warp2/ask/doing.py (what the warp is on now), warp2/record/stop.py (Halt), warp2/record/processes.py (is the runner up), warp2/control/inside.py (what the window holds, when asked), warp2/control/overdue.py (step_in_flight - the main runner's step now), warp2/work/memory_gate.py (floor_bytes - the memory the runner waits for).
- **User intention:** "a check to make sure it is still running", runs "show visual cues", and the old lesson: a window that reads on a fast timer freezes the thing it is watching.

### `warp2/app/lean/__init__.py` (16 lines)

What keeps the one window lean: the list of every page, each made only when shown (parts.py), and a page's place in the side menu that holds its page only while it is shown (slot.py).

- **Used by:** warp2/app/window.py (the one window takes its pages from here).
- **Uses:** nothing.
- **User intention:** "change it to be leaner and use less resources ... have it be able open up all the parts that it has in it and that way we get the best of both worlds". BUILD_LOG 1640c, 1642c.

### `warp2/app/lean/last_read.py` (36 lines)

WHAT A COSTLY PAGE LAST READ, KEPT FOR WHEN IT IS SHOWN AGAIN. A page is let go when another tab is shown (warp2/app/lean/slot.py). The pages whose reading walks the whole record - every capability's runs - start empty when made again, and stay empty until that walk ends. Each keeps its last answer here, by its own name, so a page shown again draws it at once and reads afresh behind it. Only the answers are kept (rows of words and numbers), never the pages.

- **Used by:** warp2/app/pages/capabilities.py (every capability's standing), warp2/app/pages/capability.py (one capability's runs), warp2/app/pages/home.py (the outline's tiles); warp2/app/tests/test_app.py.
- **Uses:** nothing.
- **User intention:** "the windows dont work it needs more info in it". BUILD_LOG 1643c.

### `warp2/app/lean/parts.py` (165 lines)

EVERY PART THE WINDOW CAN SHOW, AND NOTHING MADE UNTIL IT IS SHOWN. Each part is a key, the name in the side menu, a line saying what it holds, its icon, whether it sits at the bottom of the menu, and a maker that imports its page and builds it from the feed when the part is shown - so the window holds the menu, not the pages. The order is the side menu's: what a person looks at every day at the top (Home, "Is it improving?", Chat, The Eye, Work, Problems ...), the machinery's own pages at the bottom (BUILD_LOG 2591). What the warp is doing now is not a part: it stays down the right of the window, always in view.

- **Used by:** warp2/app/window.py (the side menu - every part, made only when it is shown); warp2/app/tests/test_app.py.
- **Uses:** warp2/app/pages/*.py - each imported only when its part is shown.
- **User intention:** "trim out the gui ... get it down to bare bones but have it be able open up all the parts that it has in it and that way we get the best of both worlds". BUILD_LOG 1640c. 13:23: "the windows dont work it needs more info in it and it needs to look a lot better" - back in the one window, each page made only while shown (BUILD_LOG 1642c).

### `warp2/app/lean/slot.py` (76 lines)

A PAGE'S PLACE IN THE WINDOW, HOLDING THE PAGE ONLY WHILE IT IS SHOWN. The side menu needs a widget for every page; the slot is that widget, empty and small. When its page is shown the slot makes the page from the feed, hands it the newest reading and every new one, and gives it the window's openers; when another page is shown the slot tells its page it is closing, cuts it from the feed and lets it go. So the window looks and works as it always has, with every page in the menu, but holds one page at a time.

- **Used by:** warp2/app/window.py (one slot for every page and every capability's tab in the side menu); warp2/app/tests/test_app.py.
- **Uses:** PySide6 (QWidget, QVBoxLayout).
- **User intention:** "change it to be leaner and use less resources ... have it be able open up all the parts that it has in it and that way we get the best of both worlds"; 13:23: "the windows dont work it needs more info in it and it needs to look a lot better". BUILD_LOG 1642c.

### `warp2/app/main.py` (101 lines)

Starts the one window: sharp on high-resolution screens, the dark Fluent theme, and the one window, each page made only while it is shown (BUILD_LOG 1640c, 1642c).

- **Used by:** warp2/app/__main__.py, warp2/run.py (`cockpit`, `ask`), WARP3.bat.
- **Uses:** PySide6 (QApplication), warp2/app/theme.py, warp2/app/window.py, warp2/control/inside.py (what the window holds, when asked), warp2/room/own_fence.py (the window's own fence, BUILD_LOG 1485).
- **User intention:** one launcher, one window. 2026-11-09 17:45: "adapt this to the gui" - the window is fenced to its own room, moved every two seconds (BUILD_LOG 1485).

### `warp2/app/one_window.py` (60 lines)

Which window process is THE window. Each window writes its process id to state/control/window.owner.json when it is made (and again when it reloads in place, with the same id). A window whose id is no longer the one written there has been replaced by a newer one, and closes itself. So opening the window again (WARP3.bat, OPEN_WINDOW.bat) gives one window, the new one, never a pile of them. Seen 2026-10-24: three window processes open at once (about 1.1 GB private each) while the picture child was short of memory and the web lane kept pausing on low RAM.

- **Used by:** warp2/app/window.py (WarpWindow claims the window when it is made, and closes itself when a newer window has claimed it).
- **Uses:** warp2/util.py (atomic_write_bytes); stdlib json, os, time.
- **User intention:** "one launcher, one window".

### `warp2/app/pages/__init__.py` (11 lines)

The pages of the one window, one file each.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** nothing itself.
- **User intention:** the old windows' parts, in one window.

### `warp2/app/pages/capabilities.py` (178 lines)

All it has and what it does: every capability in one table — what it is, how many runs, how the last one ended, when — and what the warp holds: its models, its projects, the knowledge graph, the Eye's parts, the datasets it has refined, the training web, the record of every answer. Double-click a capability to open its own tab.

- **Used by:** warp2/app/lean/parts.py (the Capabilities tab — every capability's own tab sits under it).
- **Uses:** warp2/app/capabilities.py, warp2/app/pages/capability.py (ago, ENDED), warp2/app/parts/{page,cards,table,tiles,worker}.py, warp2/app/lean/last_read.py (its last answer, drawn at once when shown again - 1643c), PySide6, qfluentwidgets.
- **User intention:** "So a tab for all it has and what it does." "and the kg of course" "and projects and all of that kind of stuff".

### `warp2/app/pages/capability.py` (193 lines)

One capability, all of it: what it is and what its code says it is for, how it stands (runs, how they ended, how long they take, when it last ran, what that costs as measured), every run the journals hold — pick one and everything the warp wrote down about it is shown whole — and, for a kind of work, how its graded answers went and the faults said most often. Read off the window's thread, each time it is shown and on each new reading while it is showing.

- **Used by:** warp2/app/lean/parts.py (one of these for every capability the warp has, made as each is found).
- **Uses:** warp2/app/capabilities.py (what the capability is and every run of it), warp2/app/parts/{page,cards,table,worker}.py, warp2/app/lean/last_read.py (its last answer, drawn at once when shown again - 1643c), PySide6, qfluentwidgets.
- **User intention:** "we need have ones to watch what it dose whit as much info about that thing that we can have it give."

### `warp2/app/pages/chat.py` (454 lines)

Talking to the warp, laid out like a chat app of today: on the left a new chat button, the projects and the past chats (each can be opened or deleted); in the middle the conversation as bubbles, his on the right and the warp's on the left, with its pictures, and copy on each; under it, when something is offered to store, a bar asking yes or no; at the bottom the box he types in (Enter sends, Shift+Enter is a new line) with buttons to add a file, ask for a picture or a video, and stop.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** warp2/app/chat_centre.py (QtCentre — the Action Centre's rules), warp2/ask/window.py (turn_is_shown), warp2/ask/thread.py (ANDREW), qfluentwidgets, warp2/app/theme.py.
- **User intention:** "It should look like a normal chat bot interface does these days", past conversations, folders for projects, image and video, and "The conversation should be able to be reset".

### `warp2/app/pages/connections.py` (511 lines)

The Communications & Connections page in the one window: 1. Seed Hardware Check, Device Recommendations, and Spawned Instances (Nexus contained hub vs wild Surface Golem vs Failsafe Relay). 2. Live Two-Way Communications & Relay Feed (the Google Drive Eye Relay inboxes `from-antigravity`, `from-muse`, `from-grok`, `from-claude`, the `golem_channel` shared capability/event packets, and the local offline failsafe spool `nexus_spool.jsonl`) with a full message reader and a one-click "Sync communications" button. 3. Project-to-Capability Acceptance table showing every project in `projects/` and whether it has been accepted as a live capability, with one-click acceptance.

- **Used by:** warp2/app/lean/parts.py (the Communications & connections tab).
- **Uses:** warp2/seed/bloom.py (probe_hardware, fit_hardware, recommend_for_device, record_bloom, spawn_instance), warp2/golem/surface.py (SurfaceGolem), warp2/app/parts/{page,cards,table,worker}.py, PySide6, qfluentwidgets.
- **User intention:** "ok we need to also have the comunication system in as well does it have a way to do so also we need to change the gui to fit the new capabilities and on a outside note are the projects still being done because they should be and have a pathway where they can be accepted and added into the code as a capability that is what they were meant for."

### `warp2/app/pages/eye_tree.py` (371 lines)

FIRST, WHAT THE EYE IS LEARNING (BUILD_LOG 2591; parts/eye_learning.py): tags or arrays through its door, parts taught and set aside, the web-tag lessons. Then: THE EYE'S HIERARCHY, SEEN.

- **Used by:** warp2/app/lean/parts.py (the Eye tab).
- **Uses:** state/models/eye/hierarchy.json (written by the Eye on every save — projects/behemoth_eye/eye/hierarchy/summary.py), read small through warp2/app/parts/eye_digest.py (BUILD_LOG 1477), warp2/app/parts/{page,cards,tree_view,relation_bars, tiles,worker,eye_digest}.py, PySide6, qfluentwidgets; (stdlib) json, pathlib.
- **User intention:** "Add an Eye tree tab" — "The shown data needs to be pruned out to what is needed to understand with more of a visuals centered concept". (2026-09-26) "the eye tab should have and active thing constant on the right like the warp" — "it should show the one in use that can be navigated through."

### `warp2/app/pages/games.py` (142 lines)

The games the warp has coded: pick one and have the learning player take a turn at it (in its own process), or play it by hand — arrows or WASD to move, Space to wait, R to start again, P for the Eye to take a step, Q to stop. The board, the score and how it went are shown as it plays.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** warp2/app/chat_centre.py (shared — the Action Centre's game actions), warp2/app/parts/{page,cards}.py, warp2/app/theme.py.
- **User intention:** the old Game Arena, in the one window.

### `warp2/app/pages/home.py` (258 lines)

The machine at a glance: running or stopped (with the Stop / Resume button — the one control that must never be on another window), what it is doing now, then the numbers in one row (work done / open / set down, the KG's size and how fast it grew today, the gate, the models), then the outline as tiles — every capability coloured by how it last went (click one to open its tab) and every thing it holds as a number — a live chart of the work, and the last few things it did. Pictures first; words only where a picture cannot say it.

- **Used by:** warp2/app/lean/parts.py (the first page).
- **Uses:** warp2/app/parts/{page,cards,chart,table,tiles,worker}.py, warp2/app/theme.py, warp2/app/capabilities.py, warp2/app/pages/{capabilities,capability}.py (holdings, ago, ENDED — the outline), warp2/app/lean/last_read.py (the outline it last read, drawn at once when shown again - 1643c), warp2/record/stop.py (Halt — the resume), warp2/record/all_stop.py (the Stop: flag, then kill), warp2/ui/runner.py (start — the runner asked for on Resume), warp2/app/parts/standing_words.py (the pill, the doing line, local time).
- **User intention:** "One launcher, one stop, one monitor." Runs show visual cues. 2026-11-08 (BUILD_LOG 1455; "The gui still doesn't say everything is going fix it"): the pill says paused for memory, a step taking long, or can't tell, and offers Start only when the runner is surely down; the doing line names the main runner's step in flight; times are in this machine's clock; a number not read shows "—", never 0.

### `warp2/app/pages/improving.py` (238 lines)

"Is it improving?" — the plain answer first, then the record behind it: the graded answers by day as one graph a model (BUILD_LOG 2977), each graph made when it is first on the screen (BUILD_LOG 2978 - thirty-two made at once froze the window), every model on its own line (BUILD_LOG 2976 - the Eye's lesson kinds, its master and pairs, each action model, each trained skill model), each side step's measured progress, every decision point's action model against its rule, how often the judges vote apart, what this run has done and where it broke, and the newest changes made to the warp. Everything is read from files the warp writes; a number nobody measured is shown as "—".

- **Used by:** warp2/app/lean/parts.py (second in the side menu).
- **Uses:** warp2/app/parts/{page,cards,table,tone,verdict_banner, progress_charts,seen_chart,judge_rows,model_rows}.py; draws snapshot["progress"] (warp2/progress/gather.py, read by warp2/ui/snapshot.py).
- **User intention:** "I want to know if the entire system's improving as a whole"; "lets do that now so I can give feedback go wild on the redesign but put as much care to it as has been put to the rest of the warp." (2026-12-15 12:25): "on the gui the did it improve tab lets have it seprate out all the modles and get rid of the passed boundry one" - asked which, he named the "Graded answers passed" card (and its chart by day) as the one to go, and every kind of model to stand on its own.

### `warp2/app/pages/knowledge.py` (368 lines)

The KG: a card for each web; a controls bar (kinds, relations, least grade, machinery, highlight a web or a relation; how many things, how deep, which layout, fit, let go of pins; a path between two things); the graph (the most joined things, the neighbourhood of a picked thing, or a path), with back and forward through what was looked at; and beside it the picked thing — every fact true of it now with its grade, what points to it and what it points to. Drag a dot to pin it, double-click to add its neighbours, right-click to take them away.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** warp2/app/parts/{page,cards,graph,table,worker,kg_controls, kg_filter,kg_reads}.py, warp2/app/theme.py, warp2/tags/{grounding,dehydrate}.py.
- **User intention:** the KG seen as it is; "ground things in logic and previous known results" — so every fact shows how it is known. And 2026-09-25: "we need better controle in the kg view" — he chose filters, focus and expand, size and layout, search and paths.

### `warp2/app/pages/library.py` (464 lines)

THE LIBRARY. Left: a box that searches the whole KG, and ONE TREE of folders inside folders (BUILD_LOG 2010n) - the research, everything in the KG by name, by type, by tag, and the state's kept files. A folder reads what is in it only when it is opened; its rows are put in as they come onto the screen, and what a thing is called is read only for the rows on the screen - so nothing has a limit and nothing is read that is not looked at. Right: the opened part in full - a kept file given back from its corpus, or a thing of the KG with every fact's whole value - with a search box that walks its hits; the tags on it, a box to add a tag of your own, and a box to dispute the picked tag; what it is linked to (a click opens the other thing); and a place to add new words or a file to the KG.

- **Used by:** warp2/app/lean/parts.py (the Library part of the side menu); tests.
- **Uses:** warp2/app/parts/{page,cards,worker,library_reads}.py; qfluentwidgets; PySide6.
- **User intention:** "we need to add a tab that allows the user to look at things in the kg as the rehydrated files in full. This should look like a file system that allows the user to look through the system via types and tags and other ways of separation and allow for search in the opened part. It should also be a place where the user can add new things to the kg themselves ... It should also allow the user to add their own tags or dispute tags that were on something." BUILD_LOG 1700L.

### `warp2/app/pages/make.py` (144 lines)

The make cycle: every job with its state and how many of its nodes are done; the picked job's nodes in order — each level's step, try and rung, and the three makers' scores (the models, the Eye's parts, the Eye's master) — and what it knows: what it understood, the checks it carries, the agents' work as the other models judged it, what needs training most, and its final evaluation. Read again only when a job file changed.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** warp2/make/{book,stage,home}.py (read only), warp2/app/parts/{page,cards,table,worker}.py, warp2/app/theme.py.
- **User intention:** the old Make Cycle tab, in the one window.

### `warp2/app/pages/models.py` (71 lines)

The model fleet: every model, whether it is on, what it does, how it has done in its trials (pass, syntax and gate rates), its usual flaws, and which context reading each is best with.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** warp2/app/parts/{page,cards,table}.py, warp2/app/theme.py.
- **User intention:** the old Model Fleet tab, in the one window.

### `warp2/app/pages/pictures.py` (366 lines)

Everything about pictures in one page: what needs his eye (pictures and references to confirm, turn down, or say he does not know — each answer adds feedback to the work, nothing is made here); the pictures asked for and where each stands, with a box to ask for another; the uncertain ones to sort; and the gallery of what has been made.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** warp2/app/chat_centre.py (shared — the Action Centre's picture rules), warp2/ask/{media,visual,image_triage}.py (read), warp2/app/parts/{page,cards,table,thumbs,worker}.py. warp2/tags/media/pictures.py (is_there, bytes_of, where_file_is - asked of the small form; BUILD_LOG 1597c);
- **User intention:** "detach the immediate change that image user stuff works and place that into something that adds to the work instead of acting like a trigger."

### `warp2/app/pages/problems.py` (119 lines)

The common problems: how many incidents are recorded, the hotspots (the defects seen most, coloured by how serious), the whole taxonomy as a tree with how often each was seen, and a box to paste an error or some code into and see what kind of problem it is and its fix.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** warp2/store/problem_web.py (diagnose_code, classify — read only), warp2/app/parts/{page,cards,table}.py, warp2/app/theme.py.
- **User intention:** the old Problem Web tab, in the one window.

### `warp2/app/pages/structure.py` (191 lines)

The warp's code, folder by folder. Pick a file and see its header — its pathway, what it is, what it is for — every class and function in it with the first line of what each says it is for, what it uses and what uses it (from its header and from the imports in the code). Double-click a file it uses, or one that uses it, to go there; the search box finds a file by any part of its path.

- **Used by:** warp2/app/lean/parts.py (the Code structure tab).
- **Uses:** warp2/app/code_map.py (CodeMap — the tree, each file's header, parts and links), warp2/app/parts/{page,cards,table,worker}.py, PySide6, qfluentwidgets.
- **User intention:** "also we need to add in the code structure like was in there before it should be a tab" — "we need the structure and all that in there".

### `warp2/app/pages/system.py` (110 lines)

The system map: the warp's main loop as a flowchart, and each of its parts (subsystems, pictures, games, projects, models, problems, the write gateway, the Eye's co-training) on its own tab, every step lit by its live state; the picked step's details beside it.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** projects/warp_overview_maps/canonical_architecture_graph.py (the same flowcharts the old System Map drew, and their live state), warp2/app/parts/{page,cards,flow,worker}.py.
- **User intention:** the old System Map (RAPTOR), in the one window.

### `warp2/app/pages/webs.py` (137 lines)

The connection KG and the tag system: every web by kind (old, use, meaning, task) with its size, how much it helps and how much of that was given or done; the picked web's members, strongest first, with how each is known; the tag types by family and who made them; the learned settings; and what has gone up to the oracle. Read again only when the webs' database changed.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** warp2/webs/{home,settings,arbiter}.py and warp2/tags/types.py warp2/app/parts/kg_reads.py (a web's members), (read only), warp2/app/parts/{page,cards,table,worker}.py, warp2/app/theme.py.
- **User intention:** webs "that continually self assemble from use", tag types in families, and ground truth shown.

### `warp2/app/pages/work.py` (49 lines)

The work queue: how much is done, open and set down, and the open units in the order the queue would take them, with their kind and rank.

- **Used by:** warp2/app/lean/parts.py.
- **Uses:** warp2/app/parts/{page,cards,table}.py, warp2/app/theme.py.
- **User intention:** the old Work Queue tab, in the one window.

### `warp2/app/parts/__init__.py` (12 lines)

The small pieces every page is made of: the page frame, cards, tables, live charts and the graph view.

- **Used by:** warp2/app/pages/*.py.
- **Uses:** nothing itself.
- **User intention:** smallest parts, one job each.

### `warp2/app/parts/cards.py` (220 lines)

Cards: a number with what it means (StatCard), a titled card that holds anything (Panel), a thin bar of shares (ShareBar), and a coloured pill for a state (Pill), and name: value lines (KeyValue) that are written again in place, never made again on each reading (BUILD_LOG 2324).

- **Used by:** warp2/app/pages/*.py.
- **Uses:** PySide6, qfluentwidgets (card widgets and labels), warp2/app/theme.py.
- **User intention:** runs show visual cues — the state of the machine is seen at a glance.

### `warp2/app/parts/chart.py` (65 lines)

A live line chart styled to the window: transparent, thin grid, time along the bottom, each series a soft line with a faint fill under it, redrawn cheaply as new readings arrive.

- **Used by:** warp2/app/pages/{home,activity,models}.py.
- **Uses:** pyqtgraph (fast live plots, drawn on the GPU when OpenGL is there), warp2/app/theme.py.
- **User intention:** GPU first; runs show visual cues.

### `warp2/app/parts/eye_digest.py` (219 lines)

THE EYE'S HIERARCHY, SMALL ENOUGH FOR THE WINDOW. The Eye writes every relation it has as a list of [name, name, weight, sets] - measured 2026-11-09: 1,474,104 relations among 1,924 names, a 96 MB file that took 474 MB to read, read again each time the Eye saved, held by two parts of the window and drawn as 762,094 lines (the window sat at 3.9 GB). Here it is read ONCE per save, in a process of its own (so the reading's memory goes back to the machine when it ends), and kept as: - every name, once, in order (plain text - nothing is unpickled); - one square table of weights, a float32 per pair of names (1,924 names: 15 MB), empty where no relation stands; - the rest of the hierarchy (the tree, mixes, space, tasks) as it was. `Relations` answers what the pages ask - how many stand, the strongest (among some names, or for one name) - from the table, without lists.

- **Used by:** warp2/app/pages/eye_tree.py (the Eye tab reads the hierarchy through it), warp2/app/tests/test_eye_tree.py.
- **Uses:** state/models/eye/hierarchy.json (written by the Eye) and, since BUILD_LOG 2862, state/models/eye/hierarchy_relations/<side>/ (the relations as arrays, eye/hierarchy/relations_file.py), warp2/record/kept_file.py; numpy; stdlib json, os, subprocess, sys.
- **User intention:** "Yes and let's change the window to work with more plain visuals if needed." (BUILD_LOG 1477.)

### `warp2/app/parts/eye_learning.py` (53 lines)

The panel at the top of the Eye tab: what the Eye is being given and taught, in a few plain lines (eye_learning_reads.py). It reads a handful of small files and writes its lines again only when they differ.

- **Used by:** warp2/app/pages/eye_tree.py (the top of the Eye tab).
- **Uses:** warp2/app/parts/cards.py (Panel, KeyValue), warp2/app/parts/eye_learning_reads.py (rows).
- **User intention:** "just have what a person would want to see on each tab".

### `warp2/app/parts/eye_learning_reads.py` (293 lines)

WHAT A PERSON WANTS TO KNOW ABOUT THE EYE FIRST, IN PLAIN LINES: is it being given tags or arrays (the door's own count), how many of its parts are taught on tags and how many are set aside, how the sound and video lessons taught as web tags are going (clips taught, held-apart clips right), and how big the web-tag book is. Each line is read from one small file the Eye or its lessons already keep; a file that is not there gives no line, so nothing is shown that has not happened. Nothing big is opened: the web-tag book is only weighed.

- **Used by:** warp2/app/parts/eye_learning.py (the panel at the top of the Eye tab); warp2/app/tests/test_the_eye_tab_says_what_the_eye_is_learning.py.
- **Uses:** the Eye's own small kept files, read only: state/models/eye/{door.json, set_aside_parts.json, parts.json, array_web_tags.json (its size alone)}, state/sound_learning/esc50/progress_web_tags.json, state/video_learning/kinetics_mini/progress_web_tags.json, and each lesson kind's progress_changes.json (sound_learning/esc50, picture_learning/curated, video_learning/kinetics_mini); warp2/record/kept_file.py (read_kept); (stdlib) pathlib. No Qt.
- **User intention:** "clean it up and just have what a person would want to see on each tab". (16:45): the Eye is to "TAKE IN AND GIVE DEHYDRATED FORMS".

### `warp2/app/parts/flow.py` (190 lines)

A flowchart: each step a rounded card with its title, a line under it and its state (running, passed, failed, refused, idle) as a coloured edge and dot; arrows between them in rows, loop-backs as curves round the side. The wheel zooms, dragging pans, clicking a card picks it.

- **Used by:** warp2/app/pages/system.py.
- **Uses:** PySide6 (QGraphicsView), warp2/app/parts/graph.py (layered_layout), warp2/app/theme.py.
- **User intention:** the system map seen whole, and live.

### `warp2/app/parts/graph.py` (467 lines)

A graph a person can move around in: things as glowing dots coloured by kind, links as soft lines, laid out so what is joined sits together (a spring layout, worked out once per graph and settled smoothly). The wheel zooms toward the pointer, dragging pans, hovering lights a thing and its links, clicking picks it, dragging a dot moves and pins it, a double click adds its neighbours and a right click takes them away. Layouts: spring, layered rows (for the system map), or radial — rings round a picked thing, a sunflower spiral for the whole graph.

- **Used by:** warp2/app/pages/{knowledge,system}.py.
- **Uses:** PySide6 (QGraphicsView — drawn on the GPU through Qt), numpy (the layout), warp2/app/theme.py.
- **User intention:** the KG seen as it is; "the best looking set up".

### `warp2/app/parts/health_card.py` (138 lines)

How the machine is, always in view: whether the runner and the watcher are beating, how much memory is free (the runner's last word and the watcher's last measure, each with its age), how often it had to wait for memory, when and why it last restarted, and this run so far — steps, errors, and how long since its last entry. A long silence while the runner beats is a long step; while it does not, a stall.

- **Used by:** warp2/app/parts/now_view.py (down the right, on every tab).
- **Uses:** PySide6, qfluentwidgets, warp2/app/parts/{cards,tone,standing_words}.py, warp2/progress/vault_remakes.py, warp2/progress/shelf_reread.py (BUILD_LOG 3004) (the memory floor the runner measures comes in the quick reading, warp2/app/feed.py).
- **User intention:** the 381 MB and the restart that left no window were invisible — "is the gui fit for the program". 2026-11-08 (BUILD_LOG 1455): memory is drawn against the floor the runner really waits on (measured, not the 1536 MB setting), warmer as it nears it; an old measure says how old it is; a long step is the step in flight past its own usual time, named, not a set half hour of silence; with no health reading the pills say so instead of keeping old words.

### `warp2/app/parts/judge_rows.py` (75 lines)

Turns the judges' disagreement reading into what the page shows: a few lines for the panel as a whole, one row per judge (how often it went against the panel's verdict) and one row per pair of judges (how often they voted apart). No Qt here, so it is tested without a screen. Anything nobody measured is "—", never 0. Measurement only — nothing steers on it.

- **Used by:** warp2/app/pages/improving.py (the "Judges" panel).
- **Uses:** nothing but the plain reading from warp2/progress/disagreement.py (snapshot["progress"]["disagreement"]).
- **User intention:** approved muse-40 #4, pairwise disagreement next to the temperatures, as measurement only; and (2026-10-16) "I want to know if the entire system's improving as a whole".

### `warp2/app/parts/kg_controls.py` (227 lines)

The KG view's controls, in one bar that wraps to the window: which kinds and relations are shown, the least grade, machinery hidden or not, a web or relation to highlight; how many things, how deep around a picked thing, which layout, fit and let go of pins; and a path between two things. The bar only says what was chosen; the page draws it.

- **Used by:** warp2/app/pages/knowledge.py.
- **Uses:** qfluentwidgets, PySide6, warp2/tags/grounding.py (NAMES).
- **User intention:** "we need better controle in the kg view" — filters, focus and expand, size and layout, search and paths.

### `warp2/app/parts/kg_filter.py` (165 lines)

The KG view's choices, as plain data work with no windows: what kinds and relations are present, which things and links pass the filters (kind, relation, least grade, machinery hidden), the most joined things, the neighbourhood of a thing to a depth, and the shortest path between two things. Kept apart from the drawing so it can be tested anywhere.

- **Used by:** warp2/app/pages/knowledge.py (what the KG view draws), warp2/app/theme.py (kind_of).
- **Uses:** warp2/tags/grounding.py (a link's grade), warp2/store/context.py (is_machinery — the warp's own bookkeeping).
- **User intention:** "we need better controle in the kg view" — he chose filters, focus and expand, size and layout, search and paths.

### `warp2/app/parts/kg_reads.py` (61 lines)

The reads the KG view makes off the window's thread: the webs there are, one web's members, and a thing's neighbourhood to a depth with its facts and their grades. Nothing here writes.

- **Used by:** warp2/app/pages/knowledge.py (highlight a web; a thing's neighbourhood and facts), warp2/app/pages/webs.py (a web's members).
- **Uses:** warp2/webs/home.py (the webs file), warp2/store/store.py (read only), warp2/ui/snapshot.py (get_entity_subgraph), warp2/tags/grounding.py.
- **User intention:** "better controle in the kg view".

### `warp2/app/parts/library_reads.py` (387 lines)

WHAT THE LIBRARY TAB READS AND ASKS. Reading (BUILD_LOG 2010n): the KG and the state's kept files as ONE NEST of folders inside folders - a name is cut at its own marks and each piece is a folder. Nothing is read until its folder is opened: the things of a kind, the things whose name begins so, the kinds there are, a folder's kept files; what a thing is called is read only for the things on the screen; the whole KG is searched by words with nothing held back; one thing is read in full - every fact with its whole value, the tags on it, what has been said against them, and its links both ways. The KG is held open for the life of the window so a click does not wait for it to open. BUILD_LOG 2030o: a folder of things is a run of numbers in name order (warp2/store/small_kg/in_order.py); opening it reads no name, and its rows are worked out a screen at a time.

- **Used by:** warp2/app/pages/library.py (every read off the window's thread, every ask through the inbox); tests.
- **Uses:** warp2/corpus/convert/state_text.py (text_parts, file_back), warp2/store/store.py (Store, store_home), warp2/ask/inbox.py (Inbox, FILE, TAG, DISPUTE), warp2/research/paper_forms.py (as_form); (stdlib) tempfile, pathlib.
- **User intention:** "we need to add a tab that allows the user to look at things in the kg as the rehydrated files in full. This should look like a file system that allows the user to look through the system via types and tags and other ways of separation and allow for search in the opened part. It should also be a place where the user can add new things to the kg themselves ... It should also allow the user to add their own tags or dispute tags that were on something." BUILD_LOG 1700L.

### `warp2/app/parts/model_rows.py` (118 lines)

EVERY MODEL ON ITS OWN LINE. The reading the page already has holds four kinds of model, each measured its own way; here each one is one row - what it is, how it is measured, where it stands now, which way it went, and on how much that rests. Nothing is worked out again and nothing is guessed: a model nobody measured shows "—". * the Eye's lesson kinds, the master and the pairs - each learning step's own measured progress (progress["steps"], side_progress.json): its level now where the step says one, its mean progress a turn; * the action models - each decision point's model against its rule (progress["decisions"]); * the trained skill models - each skill of the round ledger: its newest pass rate against its first (progress["training"]["rounds"]). Which step is which kind of model is told by the step's own name, listed here once.

- **Used by:** warp2/app/pages/improving.py (the "Each model on its own" table); warp2/app/tests/test_each_model_has_its_own_line.py.
- **Uses:** warp2/app/parts/tone.py (pct, number, age), warp2/app/theme.py (the colours).
- **User intention:** "on the gui the did it improve tab lets have it seprate out all the modles and get rid of the passed boundry one" (asked which: the action models, the Eye's lesson kinds, the trained skill models, the master and the pairs - each on its own).

### `warp2/app/parts/now_view.py` (457 lines)

What the warp is doing right now, always in view beside whatever page is open: for each lane (the card lane and the web lane), the capability that is running, the step, what it is on, how long ago, how it ended, what it said, and that capability's last few runs. Click the capability's name to open its tab. Read again on every quick reading (about a second), from the ends of the journals only.

- **Used by:** warp2/app/window.py (always on, down the right of the window).
- **Uses:** warp2/app/capabilities.py (what each lane is doing and whose capability it is), warp2/app/pages/capability.py (ago, said_of, ENDED), warp2/app/parts/worker.py, warp2/app/parts/health_card.py (the machine's health), warp2/app/parts/standing_words.py (the step in flight), warp2/app/parts/paced.py (the lanes read paced by their cost), PySide6, qfluentwidgets.
- **User intention:** "lets have a dual thing where insted of idol we have the current active thing pop up to the right of the window" — "like added on as a new constant view". 2026-11-08 (BUILD_LOG 1455): the card lane shows the main runner's step in flight with how long it has run against its usual time, coloured warmer the further past (the journals only get a line when a step ends, so a two-hour step showed as the last finished one); the runner pill says "can't tell" when the process list could not be read.

### `warp2/app/parts/paced.py` (47 lines)

How often a part may redo a store read on the quick (once a second) reading: after a pause of its own last cost times COST_TIMES, never less than LEAST_PAUSE — the same measure the full reading paces itself by. User intention (Andrew, 2026-10-31: "I want you to fix everything that is wrong"). Measured that night: the window used a whole core (21 CPU-seconds in 20 s); its threads were in the store's query, the task lists re-reading every work state each second, a read that takes longer than a second.

- **Used by:** warp2/app/parts/warp_tasks_view.py, warp2/app/parts/user_tasks_view.py.
- **Uses:** warp2/app/feed.py (LEAST_PAUSE, COST_TIMES — the full reading's own pause).

### `warp2/app/parts/page.py` (81 lines)

The frame every page shares: a title, a line saying what the page is for, and a body that scrolls smoothly. A page is handed each new reading of the machine, but only draws it while it is the page being looked at — a hidden page keeps the reading and draws it when it is shown.

- **Used by:** every page in warp2/app/pages/.
- **Uses:** PySide6, qfluentwidgets (ScrollArea, TitleLabel, BodyLabel).
- **User intention:** the window never freezes the thing it watches.

### `warp2/app/parts/progress_charts.py` (112 lines)

The two charts that answer "is it improving": every training round's held-out pass rate against what it had to beat (a promoted round marked with a star, so none being there is plain to see), and graded answers by day (bars for the share that passed, a line for the mean score, the count of answers under each day). Drawn only from measured numbers — a round nobody measured leaves a gap, not a zero.

- **Used by:** warp2/app/pages/improving.py (DaysChart, DAYS_HEIGHT; RoundsChart is on no page since BUILD_LOG 2977).
- **Uses:** pyqtgraph, PySide6, warp2/app/parts/chart.py (see_through), warp2/app/theme.py.
- **User intention:** "is there any indication that we're on that route?"; runs "show visual cues".

### `warp2/app/parts/relation_bars.py` (79 lines)

Weights from -1 to 1 as bars out from a middle line: to the right in green when two things go together (synonym, a plus weight in a mix), to the left in red when they are opposites (a minus weight). One row per weight, its words on the left and its number on the right, so a glance shows what goes with what and how strongly.

- **Used by:** warp2/app/pages/eye_tree.py (relations, mixes, a group's strongest ties).
- **Uses:** PySide6, warp2/app/theme.py.
- **User intention:** "The shown data needs to be pruned out to what is needed to understand with more of a visuals centered concept".

### `warp2/app/parts/seen_chart.py` (64 lines)

A GRAPH IS MADE WHEN IT IS FIRST ON THE SCREEN, AND DRAWN AGAIN ONLY WHEN ITS NUMBERS CHANGED. The place of the graph is held at the graph's own height from the start, so the page is as long as it will be; the graph itself is made the first time its place is painted - Qt paints only what is in view - and what it was last handed is kept, so a graph further down the page costs nothing until someone scrolls to it.

- **Used by:** warp2/app/pages/improving.py (one for each model's graded answers); warp2/app/tests/test_a_graph_is_made_when_it_is_seen.py.
- **Uses:** PySide6 (QWidget, QVBoxLayout, QTimer).
- **User intention:** "the did it improve tab is now to slow to even load properly"; (Andrew): the window never freezes the thing it watches.

### `warp2/app/parts/standing_words.py` (177 lines)

The plain words and colours for how the machine stands, kept apart from the widgets so they can be tested without a window: the state pill (stopped, paused for memory, a step running long, running, not running, or cannot tell), the main runner's step in flight with how long it has run against its usual time, a colour that warms as a step runs past its usual time or as free memory nears the runner's measured floor (a temperature, not a switch), and a stored UTC time shown in this machine's own clock.

- **Used by:** warp2/app/pages/home.py (HomePage.stand, HomePage.draw), warp2/app/parts/now_view.py (RunningEngineCard), warp2/app/parts/health_card.py (memory and the long step).
- **Uses:** warp2/app/theme.py (the colours), warp2/app/parts/tone.py (age).
- **User intention:** "The gui still doesn't say everything is going fix it", then "look for other silly mistakes that could be in the gui and try to get in lign with what a person would want to see." Measured that night: the window said "read the frontier · 1m ago" (the research lane's last finished step) while the main runner had been in teach_eye_what_was_made for two hours, 5.5 times its usual.

### `warp2/app/parts/table.py` (94 lines)

A Fluent table filled from rows, keeping the row a person picked when it is filled again, with an optional colour per cell.

- **Used by:** warp2/app/pages/*.py.
- **Uses:** PySide6, qfluentwidgets (TableWidget).
- **User intention:** the old tabs' lists, kept, looking right.

### `warp2/app/parts/thumbs.py` (144 lines)

A picture card: the picture (click to open it full size), a line or two about it, and a row of buttons for what can be done with it.

- **Used by:** warp2/app/pages/pictures.py.
- **Uses:** PySide6 (QPixmap, QDesktopServices), qfluentwidgets. warp2/tags/media/pictures.py (is_there, bytes_of, where_file_is - asked of the small form; BUILD_LOG 1597c);
- **User intention:** pictures seen and confirmed in one place.

### `warp2/app/parts/tiles.py` (140 lines)

Small cards laid out in a grid that fits the width it has — as many across as there is room for, so nothing is squeezed or left in a long table. Two kinds: * Tile — one capability: a dot in the colour of how it last ended, its name, how long ago and how many runs, and a thin bar of how its runs have ended; clicking opens its tab; * HeldTile — one thing the warp holds: its number large, what it is under it.

- **Used by:** warp2/app/pages/home.py (what it has, what it does).
- **Uses:** PySide6, qfluentwidgets (CardWidget), warp2/app/theme.py; (stdlib) re.
- **User intention:** "Tidy layout/spacing" — "The shown data needs to be pruned out to what is needed to understand with more of a visuals centered concept".

### `warp2/app/parts/tone.py` (61 lines)

The few ways a reading is said on screen, kept in one place: a tone's colour, a share as a percent, an age in plain words, a heat as an arrow. Anything nobody measured is shown as "—", never as 0.

- **Used by:** warp2/app/parts/{verdict_banner,health_card}.py, warp2/app/pages/improving.py.
- **Uses:** warp2/app/theme.py (GOOD, WARN, BAD, QUIET).
- **User intention:** "the GUI must not show things the system does not actually do."

### `warp2/app/parts/tree_view.py` (209 lines)

A hierarchy drawn as a tree, top down: every group a dot, as big as the names it holds (on a log scale, so a big group does not swamp the rest). The colour says how a group was cut — by kind (blue), by side (violet), or not cut (grey) — and a green ring says it has a pair of its own. Where a group cut by side has two sides that are opposites, a red dashed arc joins them, with how opposite they are. The wheel zooms toward the pointer, dragging pans, clicking a group picks it.

- **Used by:** warp2/app/pages/eye_tree.py (the Eye's hierarchy, drawn).
- **Uses:** PySide6 (QGraphicsView — drawn through Qt), warp2/app/theme.py; (stdlib) math.
- **User intention:** "Add an Eye tree tab" — "with more of a visuals centered concept". 2026-11-09 (BUILD_LOG 1480): the in-use ring is gone with the in-use panel.

### `warp2/app/parts/user_tasks_view.py` (387 lines)

The User Tasked Work & Workflow panel on the right of the window. Shows active tasks until they are done, prevents stopping until passed, and allows the user to rate the completed job or provide a statement and redo it.

- **Used by:** warp2/app/parts/now_view.py (down the right side of the window).
- **Uses:** warp2/work/user_tasks.py, warp2/app/theme.py, warp2/app/parts/worker.py (later), PySide6, qfluentwidgets.
- **User intention:** "lets work on the workflow and user tasked work system it should show up on the right until it is done and should not be able to stop until it passes what it has done and allow the user to rate the job if the user thinks it is not done with a statement and redo it."

### `warp2/app/parts/verdict_banner.py` (110 lines)

The answer at the top of the page, big enough to read from across the room: "Not yet", "Starting to" or "Yes", in its tone's colour, with a glowing edge, and under it each sign it came from — a coloured dot, what the sign is about, and what it says.

- **Used by:** warp2/app/pages/improving.py.
- **Uses:** PySide6, qfluentwidgets, warp2/app/parts/tone.py.
- **User intention:** "I want to know if the entire system's improving as a whole ... is there any indication that we're on that route?"

### `warp2/app/parts/warp_tasks_view.py` (193 lines)

Compact view for autonomous internal warp engine tasks (skills, splits, derivations, improvements). Stringently enforced until_it_passes=True: tasks cannot stop until mechanically verified passed. Autonomous: dealt with by the warp without user rating or redo buttons.

- **Used by:** warp2/app/parts/now_view.py (below user tasks on the right side).
- **Uses:** warp2/work/warp_tasks.py, warp2/ui/snapshot.py (shared_store), warp2/app/theme.py, warp2/app/parts/worker.py (later), PySide6, qfluentwidgets.
- **User intention:** "make something smaller that just shows a min of them below it for warp task like that and have them follow the same striengent path as user task. They should be seprate though to define user task as the thing to interact with and the others to be dealt with by the warp."

### `warp2/app/parts/worker.py` (101 lines)

One slow job run off the window's thread, its answer handed back on it: `later(work, then)` runs work() in the pool and calls then(answer) on the window's thread, or shows the error. So a page never freezes while it reads the store.

- **Used by:** warp2/app/pages/{knowledge,webs,make,problems,pictures,games,system}.py.
- **Uses:** PySide6.QtCore (QObject, QRunnable, QThreadPool, Signal).
- **User intention:** the window never freezes the thing it watches, nor itself.

### `warp2/app/record_index.py` (115 lines)

Each verb's whole record across the warp's journals — how many runs, how many ended well, how many errors, when it last ended well and when it last ran. Each journal is read once, then only what has been added since, so the window can ask every time without reading 47 MB each time.

- **Used by:** warp2/app/capabilities.py (which capabilities have ever run, and their whole record).
- **Uses:** stdlib json, pathlib, threading.
- **User intention:** "make sure the gui does not show things it does not do". (Measured that day: the capability tabs counted only each journal's last 2,000 lines, so a step that ran yesterday read "never · 0 runs", and steps that never once succeeded had tabs.)

### `warp2/app/theme.py` (133 lines)

The look, in one place: the Fluent dark theme, the accent, and the few colours the pages use for meaning — good, warning, bad, and one colour for each proof grade and each kind of thing in the KG. Pages ask here; no page picks its own colours.

- **Used by:** every file in warp2/app/.
- **Uses:** qfluentwidgets (setTheme, setThemeColor), warp2/app/parts/kg_filter.py (kind_of — one rule for what kind a thing is).
- **User intention:** "the best looking set up we can get".

### `warp2/app/ui_stall.py` (248 lines)

THE WINDOW SAYS WHEN IT FROZE, FOR HOW LONG, AND WHERE. A timer on the window's own thread beats; a small thread beside it watches the beats. When the window's thread has not beaten for longer than a person notices, the watcher takes that thread's stack - again each time the silence doubles - and when the beats come back it writes one line: how long, the stacks, the machine's free memory at the worst of it, and how many pages this process had to read back from disk during it. A freeze that is the window's own work shows the same line of the tree in every stack; a freeze that is the machine reading the window's memory back from the page file shows many page reads and stacks anywhere. The lines of this window's own run are in state/diagnostics/ui_stalls.jsonl; the run before is kept beside it (ui_stalls.before.jsonl), and older runs are not kept.

- **Used by:** warp2/app/window.py (WarpWindow: `keep_watch` once for the application).
- **Uses:** PySide6 (QTimer, only in `keep_watch`); psutil (free memory, this process's page faults); stdlib faulthandler, json, threading, time, pathlib.
- **User intention:** "I thought we had already finished the moment to moment ram system why is the gui still freezing up."

### `warp2/app/window.py` (303 lines)

The one window: a Fluent side menu down the left with every page, the page in the middle, what the warp is doing now always in view down the right, one feed reading the machine for all of them. Every capability has its own tab under Capabilities, and a new one appears when the warp grows one. LEAN (BUILD_LOG 1642c): every page and every capability's tab is in the menu from the start, but each is only a small empty slot until it is shown; the page is made when its tab is shown and let go when another is - so the window holds one page at a time, not all of them (it made every page at start: 2,210 widgets on a scratch workspace, 7.4 GB private on the real one, 2026-11-09).

- **Used by:** warp2/app/main.py.
- **Uses:** qfluentwidgets (FluentWindow, navigation), warp2/app/feed.py, warp2/app/lean/parts.py (every page, made only when shown), warp2/app/lean/slot.py (a page's place in the menu, holding it only while shown), warp2/app/capabilities.py (a tab for each capability), warp2/app/parts/now_view.py (what it is doing now, down the right, on every tab), warp2/app/parts/worker.py, warp2/app/one_window.py (one window: a newer one replaces it).
- **User intention:** "remake the gui parts into one window". 2026-11-09 (BUILD_LOG 1480): "lets get rid of the eye in use now" - the Eye's in-use panel is no longer carried down the right. 2026-11-14 12:41: "change it to be leaner and use less resources ... have it be able open up all the parts that it has in it and that way we get the best of both worlds"; 13:23, of the bare window of 1640c: "the windows dont work it needs more info in it and it needs to look a lot better" - the one window back, lean inside.

## Tests

- `warp2/app/tests/__init__.py` - Package marker. Empty on purpose.
- `warp2/app/tests/test_a_graph_is_made_when_it_is_seen.py` - A graph's place makes no graph until it is painted, makes it once when it is, hands it what was kept for it, and draws it again only when its numbers changed.
- `warp2/app/tests/test_a_table_filled_again_touches_only_what_changed.py` - A table filled with the reading it already shows makes no cell; one changed cell changes one cell and keeps the others as they were; rows coming or going still show the right words; the picked row stays picked.
- `warp2/app/tests/test_a_watch_ends_with_its_window.py` - The window's freeze watch ends when the window it watches is gone - the beat stopped, the watcher told to leave, and the application holding no watch - so a closed window leaves nothing behind that takes the stack of other threads.
- `warp2/app/tests/test_app.py` - The one window proven without a screen: it opens on a real (scratch) workspace, every page draws a reading without falling over and only the page shown is held (BUILD_LOG 1642c), the chat shows the conversation and keeps what he typed, the layouts are the same every time, and the chart history thins without losing its ends.
- `warp2/app/tests/test_capability_tabs.py` - Every capability is found and gets its own tab, a new kind of work in the record grows a new tab, a capability's tab shows its runs whole, the Now view shows what each lane is doing, the outline lists every capability, and the code structure tab reads a file's header, parts and links.
- `warp2/app/tests/test_each_model_has_its_own_line.py` - BUILD_LOG 2976: on the "Is it improving?" page every model has its own line - the Eye's master and pairs, each of its lesson kinds, each action model, each trained skill model - and the "Graded answers passed" card and its chart by day are gone.
- `warp2/app/tests/test_eye_tree.py` - The Eye tree tab reads the hierarchy the Eye writes and draws it: every group a dot, the opposite cut marked, a picked group's facts and ties, the strongest relations, one name with its mix; and down the right, what the Eye uses now — its group ringed in the tree, and a click on a name going there; the strongest ties in use as plain bars, the names found by name; and the 96 MB hierarchy read small, in its own process, only when the Eye wrote it again (BUILD_LOG 1477).
- `warp2/app/tests/test_gui_matches_live_eye_and_thins_layout.py` - Checks BUILD_LOG 2848 (Antigravity): the Eye tab reads what the live Eye has (depth lessons, model judging, speech, actions, delta saves, paused steps), hides old web-tag rows once change-form rows exist, and gives its data as glanceable cards.
- `warp2/app/tests/test_judge_rows.py` - The judges panel on the "Is it improving?" page says the disagreement reading as it is: real shares as percents, "—" for what nobody measured, and an empty reading without falling over.
- `warp2/app/tests/test_key_value_keeps_its_lines.py` - A KeyValue written again and again keeps the lines it has: no new widget is made while the number of pairs stays the same, so nothing waits on Qt's deferred delete.
- `warp2/app/tests/test_kg_view.py` - The KG view's controls proven: filters by kind, relation, grade and machinery; the most joined things; a neighbourhood to a depth; the shortest path; the suggestions; and on screen — the controls redraw the graph, a path is drawn and lit, expanding adds and collapsing takes the same things away, a moved dot stays pinned, back and forward walk the views.
- `warp2/app/tests/test_now_highlight.py` - Tests that the right panel highlights what it is working on in the moment and shows what the background engine is running at the top.
- `warp2/app/tests/test_one_reading_shared.py` - Every page handed a reading gets the same object, not its own copy.
- `warp2/app/tests/test_one_window.py` - Opening the window again leaves one window: the newest claim wins, an older window sees it has been replaced, a window reloading in place (same process) is not replaced, and a missing or broken claim file never closes a window.
- `warp2/app/tests/test_pictures_kept.py` - A confirmed picture is moved into the kept set — gone from where it was waiting, one file in one place — and approved and catalogued at its new place; a name already kept is never written over.
- `warp2/app/tests/test_the_eye_tab_says_what_the_eye_is_learning.py` - The Eye tab's first lines are read from the Eye's own small files: pieces through the door as tags and as arrays, parts taught and set aside, sound lessons with their held-apart score, the web-tag book's weight.
- `warp2/app/tests/test_the_improving_page.py` - The "Is it improving?" page and the health card draw a real reading built from files, draw an empty one without falling over, and show "—" for what nobody measured.
- `warp2/app/tests/test_the_library_shows_the_kg_in_full.py` - A made state: a log kept in the text corpus is listed by its folder and given back in full; a thing of the KG is listed by its type and its tag and read in full; an added note, a user's tag and a dispute go through the inbox and the runner's taking writes them, after which the thing shows the tag and the dispute; the page opens, lists, opens a part and finds words in it; the Library is one of the window's parts.
- `warp2/app/tests/test_the_window_reads_its_costly_parts_paced.py` - The memory floor (it walks every process on the machine) is read again only after its own cost times COST_TIMES; between, the last reading stands.
- `warp2/app/tests/test_the_window_says_what_is_going.py` - The window says what is true: the main runner's step in flight with its usual time, paused for memory, can't tell (never "not running" with a Start beside a live runner), times in this machine's clock, colours as temperatures, and outcomes the journals write coloured.
- `warp2/app/tests/test_the_window_says_when_it_froze_and_where.py` - A silence of the window's thread shorter than a person notices writes nothing; a longer one is written when the beats come back, with a stack taken when it was noticed and again each time it doubled, the free memory, and the pages read back during it; this run's file starts fresh with the last run's kept beside it.
- `warp2/app/tests/test_the_window_words_add_no_known_fault.py` - The window's words (Build 1455) added three faults of known kinds - two times cut to a set width ([:19]) and an unmarked except that returned None - so the start gate failed and set aside most of the tree (BUILD_LOG 1457-1460).
- `warp2/app/tests/test_ui_stall_fixes_and_win32_process_times.py` - BUILD_LOG 2851 - process start times read through Win32 GetProcessTimes (no powershell.exe), a KeyValue that does not redraw an unchanged value, and the Home Eye card that opens the Eye.
- `warp2/app/tests/test_waiting_is_not_progress.py` - request context and fresh heartbeats never invent completed work.
- `warp2/app/tests/test_window_says_what_is_true.py` - The window shows only what the warp does: a capability that never ended well has no tab, run counts are the whole record, the task "worked on now" is the one the runner says, a lane is "running" only while its newest step is fresh, and the run state pill follows the real state.
