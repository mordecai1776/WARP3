# Design Principles

Two principles that define how every program is structured from the beginning.
These are not error-handling strategies or fallback behaviours.
They describe the correct shape of the thing before a single line is written.

---

## 1 — Smooth

**Design every element and every piece of logic as a continuous function from the start.**

A text box is not a fixed container with a scroll fallback.
It is a growing element — that is its nature from the first line of its definition.
A decision is not a threshold with a branch on each side.
It is a function whose output changes in proportion to its input — that is the decision.

Smooth means knowing, before you build, what the continuous form of the thing is
and building that form directly.  You are not adding smoothness to something that was
discrete.  You are identifying that the thing is fundamentally continuous and
expressing it that way.

**What to look for before building anything:**

- What does this element or value do when its input changes?
  If the answer involves the word "when" followed by a fixed value — that fixed value
  is a sign the design is not yet found.  Find the relationship that works at every value.

- What are the states this thing can be in?
  If there are two or more named states with a switch between them — the switch is
  the problem.  Find the single continuous form that looks like each state at its extremes.

- What triggers a change in this thing?
  If the trigger is a threshold or an event boundary — replace it with a signal
  that is always present and always has the right magnitude.

---

## 2 — Adaptive

**Wherever a stop or limit would be placed, build instead a system that
determines its own boundary from current available resources.**

The stop is never the answer.  The stop exists because the design does not yet
know how to ask the right question.  The right question is always: what does the
environment actually have right now, and what is the least of that this needs to
do the job well?

Adaptation leans toward efficiency.  The system does not consume what is available —
it consumes what is necessary, and it prefers to do more with less.  When resources
are plentiful it does not expand to fill them.  It stays lean and only grows when the
work genuinely requires it.

A text box does not have a character limit.  It has a relationship with the space
available to it — when that space is full, the element itself knows, because it
is reading the space, and it responds to that.  A process does not have a memory
cap.  It reads available memory and sizes itself accordingly.  The resource is
the limit — the program just has to be built to see and use that reading.

**What to look for before building anything:**

- Where would a stop, cap, or maximum naturally be placed in this design?
  That location is where the adaptive logic belongs.  Instead of a fixed value,
  read the relevant resource at that point and derive the boundary from it.

- What resource does this thing actually consume?
  Memory, screen space, time, bandwidth, processing — identify it, measure it
  live, and let that measurement govern how far the thing goes.

- What would cause this to fail or overflow if left unchecked?
  Whatever that is — build the thing to read it and respond to it continuously,
  so it never reaches the point where a stop would have been needed.

---

## 3 — Minimal Residue

**The system keeps only what it actively uses.
Data that no longer serves a current purpose is excluded from all calculations,
or removed.  Nothing is retained on the assumption it might matter later.**

A record that failed is not a completed record.
It does not belong in coverage calculations, importance weights, proximity
lookups, or any other calculation that informs a future decision.
If it cannot contribute to the work, it should not be there.
Keeping it because it is harmless is not a reason to keep it —
the bar is that it is needed.

Residue accumulates silently.  A failed trial that does not affect analytics
today may affect a count, a ratio, or an index tomorrow, when the code that
reads it does not know to exclude it.  The correct position is zero residue,
maintained actively, not managed case by case.

**What to look for before building anything:**

- Who reads this data, and under what status conditions?
  If any reader applies a status filter to exclude bad records, ask why those
  records exist at all.  The filter is a signal that the data is already
  partitioned — make that partition physical, not logical.

- When does a record stop being useful?
  Name the moment.  Build a path that removes or archives it at that moment,
  not eventually.

- What would a count or ratio of these records mean?
  If the honest answer is "nothing useful", the records are residue.
  Remove them before they become noise in a metric someone trusts.

---

## The question

Before building any part of any program:

> *What is the continuous form of this, and what does it read from its environment?
> And does every record it holds still serve a current purpose?*

Answer all three before writing anything.
