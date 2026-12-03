# How WARP3 runs

**Path:** `WARP3/docs/ARCHITECTURE.md`
**Used by:** a first reader, after `README.md`.
**Uses:** `docs/GLOSSARY.md` (the system's own words beside the usual ones), `docs/CODE_MAP.md`, `docs/SIDE_STEPS.md`.
**Description:** the processes, what each holds, and how data moves between them. The pictures are Mermaid; GitHub
draws them. Written by hand from the code on 2026-12-03 - where this page and the code disagree, the code is right.
**User intention (Andrew, 2026-12-03 01:48):** "build everything that can give any clarity to what we are doing".

## The processes

```mermaid
flowchart TD
    W[Watcher<br/>warp2.control.watcher] -->|starts, restarts| R[Runner<br/>warp2.control.preflight, then warp2.run]
    W -->|keeps open| G[Window<br/>warp2.app]
    R -->|asks for answers| H[Model house<br/>warp2.house.server]
    R -->|starts in spare memory| O[Odd jobs<br/>warp2/room/odd_jobs.py]
    L[Web lane<br/>warp2.run web] -->|asks for answers| H
    R -->|appends facts| S[(Store<br/>state/store)]
    L -->|appends facts| S
    O -->|appends facts| S
    G -->|reads| S
    R -->|writes| J[(Record<br/>journal, build notes)]
    G -->|reads| J
    C[Command lane<br/>state/control/commands] -->|one request file each| W
```

| Process | Holds | Stops when |
|---|---|---|
| Watcher | nothing heavy; it only watches | `ALL_STOP.bat` |
| Runner | the graphics card, the loop, the open store | a restart request, a reload at the end of a pass, or a fault found by the start check |
| Web lane | research and dataset search | with the runner |
| Model house | the loaded language and picture models | with the runner; a model is let go when memory is needed |
| Odd jobs | one small piece of work each, sized to free memory | its turn ends |
| Window | a reading of the store and the record | closed by the user; the watcher opens it again |

The window goes first for the processor, disk and memory; every other process stands behind it
(`warp2/room/priority.py`).

## One pass of the loop

```mermaid
flowchart LR
    A[Index the tree] --> B[Derive what is owed]
    B --> C{What kind of pass}
    C -->|work| D[Build or test one unit]
    D --> E{Gate}
    E -->|accepted| F[Unit closed, fact stated]
    E -->|refused| X[Reason kept, told to the model next time]
    C -->|phase| P[Research review, graph wiring, self-improvement, or a training round]
    C -->|side steps| Q[Upkeep and practice, one turn each]
    F --> Z[End of pass: reload taken if asked]
    X --> Z
    P --> Z
    Q --> Z
```

`warp2/work/loop.py`. The gate (`warp2/gate/`) checks an artifact against the stated intention of its area and
against its tests; nothing is closed on a file merely existing.

## How data is kept

```mermaid
flowchart LR
    I[Anything learned, read, built or measured] --> F[Fact appended to the lane<br/>with a grade for how it is known]
    F --> V[View rebuilt from the lane<br/>view.sqlite3]
    F --> T[Tags and webs<br/>the vocabulary, and connections formed by use]
    F --> N[Notes in layers<br/>one note per source, then notes over notes]
    F --> D[Closed parts of the lane kept small<br/>read back byte for byte before the big form is let go]
    V --> U[Context for a model, training sets, the window]
    T --> U
    N --> U
```

- The lane is append-only. A changed value ends the old fact and states a new one.
- The view is a projection: delete it and it is rebuilt from the lane.
- Nothing is replaced by a smaller form until the smaller form has been read back and compared.

## How a model gets better

```mermaid
flowchart LR
    W[Checked work from the loop] --> DS[Training set written from it]
    DS --> TR[LoRA training round<br/>warp2/train]
    TR --> HO[Held-out check]
    HO -->|better| K[Adapter kept, standing raised]
    HO -->|not better| B[Adapter put back, reason kept]
    K --> SK[Skills given and held<br/>warp2/given]
    SK -->|evidence the model no longer needs the text| LESS[Text held back more often]
```

Which model trains next is chosen by measurement: worst at its job, nearest the front
(`warp2/train/worst_first.py`).

## Where things are

| On disk | What | In the repository |
|---|---|---|
| `warp2/` | the system | yes |
| `projects/` | the Eye and the research projects the system works on | yes |
| `design/` | the owner's words, the rules, the plans | yes |
| `docs/` | build log, maps, research notes | yes |
| `bench/` | by-hand tools and measurements | yes |
| `state/` | the store, weights, pictures, papers, logs | no - tens of gigabytes |
| `archive/` | every file as it was before each change | no |
