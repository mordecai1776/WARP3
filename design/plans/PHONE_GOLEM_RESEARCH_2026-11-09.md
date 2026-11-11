# Phone golem - research before the build, 2026-11-09 night

Asked by Andrew, 23:58: "Golem and nexus types. Tomorrow we will be working on a phone. The thought is for it to help with personal task and day and food budget planning ... We need to decide on how it will operate and look. We should do some research on that front."
His order for the work, 22:21: start on the phone, "get the smallest parts first and work up to the bigger ones. That way we know it can work with a minimal setup."

This is what was found. The choices at the end are his.

## 1. What the warp already says a golem is

- warp2/nexus/levels.py: a golem is level -1 - "a light warp on a phone or device, not a nexus". The personal nexus (his PC) is level 0, bigger machines are 1 and up. A golem is directed by its family's nexus.
- warp2/seed/bloom.py fits a machine to one of three tiers from its measured hardware:
  - nexus: 8 GB RAM, 10 GB disk, 4 cores or more. Full KG, full Eye.
  - light: 1 GB RAM and 0.5 GB disk or more. A light Eye core, up to 3 pairs awake, 256-1,024 MB. No full KG view, no model panel.
  - relay: under that. No Eye, no local training; it passes things to its nexus and keeps a spool for when it is offline.
- warp2/golem/surface.py: the golem sees a capability and repeats it, reshapes itself to what the user wants, and a user's "no" is a flag sent to the nexus.
So the types exist. What does not exist is anything a person uses on a phone.

## 2. Three ways it can operate

| Way | The phone does | The PC does | Works away from home |
|---|---|---|---|
| A. Face only (relay) | Shows, takes input, keeps a spool | All thinking | Only what is spooled |
| B. Light | Lists, budget sums, its own small KG slice, a light Eye | Models, training, the full KG | Yes, for the plain parts |
| C. Whole | Everything, with a small model | Nothing needed | Yes |

"Smallest parts first" points at B, built upward: the plain parts first (no model at all), then the light Eye, then a small model only if the phone can carry one.

## 3. What a phone can carry

- A small language model: 6 GB of RAM is the least that works, for 1-3 billion-number models with other apps closed. 8 GB is comfortable for 3 billion. About 1 GB of memory per billion numbers, before the system's share.
- File sizes named for phones: about 1.9 GB (a 2-billion model), 2.2 GB (3 billion), 3.4 GB (4 billion).
- Heat and battery: long answers drain "several percent of the battery in a few minutes", and the chip slows itself when hot. Keep what the model reads short (2-4 thousand tokens). Do not run it while fast-charging.
- No trustworthy speed numbers were found for named phones. This has to be measured on his phone - which fits the warp's own rule.
- Ways to run a model on Android, all open: llama.cpp (MIT), LiteRT-LM from Google (Apache 2.0, has a Python API), ExecuTorch from PyTorch (BSD), MLC (Apache 2.0).
- Python on Android: only inside an app or a terminal app. The Python project itself names the tools: Briefcase, Buildozer, Chaquopy, Termux.
  - Smallest first step: Termux. It is a terminal on the phone; the seed is Python and can be started in it, and the phone's own browser is the face. No app store, nothing to sign.
  - Later, a real app (Chaquopy or Briefcase) wraps the same thing.

## 4. How it should behave - what studies of this kind of helper found

Day planning:
- A helper that checks in each morning to plan the day and each evening to look back was run for 14 days with 12 people (336 talks). People used it, argued with it, and corrected it. It broke down when it stuck to its own script, answered before taking in what was said, and promised things it did not know. The advice: let it back off, let each talk teach it about the person, and listen before moving on.
- 14 people planning life tasks with a chat model: it helped break big goals into small steps. It failed by giving plans that fit anyone ("it never asks"), by getting facts of the person's day wrong, and by cheering when it should warn. They wanted it to remember them between talks, to adjust when things slipped, to say where an answer came from, and less flattery.

Money:
- A review of 45 budgeting apps: every one records spending; far fewer help plan it. The recommended shape is envelopes - each budget has a name, an amount and a period - and never letting an envelope go below nothing without saying so.
- Budgets do lower spending, and the effect was still there six months after the budget was set (two studies, one on real app data).

Food:
- A US survey of 1,000 households, January 2026: the middle household spends about $150 a week on groceries. Planning meals and using leftovers were the habits most tied to wasting less. (Self-reported; the strongest figure comes from a small group of 72.)

Both day-planning studies are small and were done with students or volunteers. They say what to watch for, not what is proven.

## 5. How it could look

One screen, "Today", that is useful with no model at all:
- The day: what is planned, in order, with what slipped from yesterday.
- Food money: what is left in this week's food envelope, and what that is per day.
- The next meal: from what is already at home first.
- One box to say or type anything. The talk is the second thing, not the first.
- Morning and evening it offers a short check-in. It can be waved off, and it does not insist.
- Anything it works out, it can say why and from what.

## 6. A build order, smallest first

1. The golem starts on the phone from the seed (Termux), fits itself (light or relay), and shows the Today page in the phone's browser. No model.
2. It keeps the day list and the food envelope by plain rules, on the phone, and works with no network.
3. It joins the family: signed by his key, it sends what it gathered to the PC and takes back what the PC worked out.
4. The light Eye and the tag system on the phone.
5. A small model on the phone, only if step 1's measurement says the phone can carry it. Until then the PC answers.

## 7. What only Andrew can say

- Which phone, and how much RAM it has. This decides light or relay, and whether step 5 is possible.
- Whether the food budget is his alone or the household's.
- Whether the phone golem may ever act on its own (send, buy, remind others), or only show and suggest.

## 8. Andrew's word on how it operates (2026-11-10 00:07)

"We should have it act on its own and be proactive we also need to add in things like detector models for images and video. We need a user to be able to talk to it all the time and show it all the parts of their life, and at the minimum try to nudge a person in their wanted direction."

What that settles:
- It acts on its own and is proactive (question 3 of section 7 is answered: it may act, not only show).
- It can be talked to at any time.
- It can be shown any part of a person's life - so it takes pictures and video, and needs detector models to say what is in them.
- The least it must do: nudge the person toward the direction they said they want.

What follows for the build:
- The house (warp2/house) gets a fourth kind of model beside language, picture and reader: a detector. Which ones is the next thing to look up, with their licences (the fetcher refuses a model with none).
- "Show it all the parts of their life" is private by the KG's own split (2026-11-03): pictures stay on the device that took them; what leaves is tags and what was learned.
- Proactive, measured against section 4: the studies' one clear warning is a helper that insists. So it nudges, takes a "no", and a "no" is the flag the golem already sends to the nexus.
- "Wanted direction" has to be said by the person and kept - the golem needs a place for a person's stated aims, which the nudges are weighed against.

Andrew, 00:11: "It should have its own kg and be able to connect to the greater one and the models seamlessly." And on the Eye: "we need a lot more training for conversation."

What that settles:
- The golem keeps a knowledge graph of its own, on the phone. It is not a window onto the PC's.
- It joins the greater graph and the models with no step for the person: when the nexus can be reached, the golem's graph and the greater one share what is public and what belongs to that person, and a model at the nexus answers as if it were on the phone; when it cannot, the golem goes on with its own graph and spools the rest.
- The pieces for this exist and are not yet joined for a golem: the public/private split and the shared public KG (2026-11-03), signed family standings (warp2/nexus), the seed's offline spool for the light and relay tiers.

## 9. Where the Eye stands on conversation (read 2026-11-10 00:10 from state/chat_learning)

- Nothing has been written there since 2026-11-09 02:00. The train_chat turn at 21:53 ended before it began: its child could not load the Eye ("not enough memory", 180 MB refused inside its fence). Build 1487 moved that fence; the next turn will show whether it loads.
- The Eye has no score as a speaker. The record holds 88 scores for datasets and models; none is the Eye's own answer.
- What it has been taught from is narrow: 164 of the conveying scores come from one medical multi-turn dataset. Only 8 scores are held-back ones.
- Two of the held-back scenarios are the phone golem's own ground: "spending categorization" and "reminder setup".
- A turn does little: 2 rows where 13 were expected, with more time spent asking models (301 s) than teaching (209 s).
- The models it was scored beside were Ollama's. With internal models only, that panel is now the house's three.

## 10. A private network for each user, its safeguards, and what happens when they are not kept

Andrew, 00:14: "We need to work out connected private networks per user. That and safeguards for that and protocols for when it is not followed."

What is already built, and holds for this:
- A family is everything one owner key vouches for (warp2/nexus/family.py). Its name is the key's public half, so it cannot be claimed, only shown by a signed certificate: machine, its own key, family, level.
- Who may direct whom (warp2/nexus/control.py): only inside one family; the person's own nexus directs it; a golem directs nothing; across families nobody directs anybody.
- Zero trust for what is shared (warp2/share/trust.py): nothing is trusted for being on the home network. Every chunk is signed and chained; a key that changes, a chain that forks, or a revoke stops that machine's feed; every fact taken in is tied to the machine and chunk it came from, so all of one machine's facts after a point can be ended in one go.
- The KG's public and private sides (2026-11-03): what comes from a person's life is private.

What is missing: all of that is per FAMILY. A family can hold more than one person (a household). There is no "this is Andrew's and not the household's" yet.

A way to work it out - proposed, his to change:

The network
- One private network for each person: that person's key, the golems and nexuses they own, and their private side of the graph. A person's key is signed by the family's owner key, the same way a machine's is.
- Every private fact, picture tag and aim carries whose it is. It rests only on that person's own devices, and travels only between them, signed and sealed to them.
- A household nexus (the living-room machine) serves every person in the family but holds no one's private side unless that person put it there.
- Two people's networks connect only through what each chose to share, fact by fact or by kind, and a share can be taken back.

Safeguards
- No private fact leaves a device without the owner's signature on the share. Not for a model, not for training, not for the family's nexus.
- A model answering for one person is given only that person's private side and the public side. What it was shown is recorded.
- What is learned from private things (Eye parts, tags) may be shared only as the split already says: the learned part, never the thing itself.
- A golem that is lost: its key is revoked by the person's key; its feeds stop; what it held is sealed to a key it no longer has standing to use.
- Every crossing of the line is written down where the person can read it: what, to whom, when, on whose word.

When a safeguard is not kept
- A machine sends or asks for what it has no standing for: refused, written down, and the person told. Refusing is the default; nothing waits on a person to stop it.
- It happens again from the same machine: that machine's feed is stopped and its standing is held until the person looks (the same stop a forked chain gets today).
- Something private is found to have crossed already: everything taken in from that machine after that point is ended in one go (Origins does this now), the receiving side is told to do the same, and both ends keep the record.
- A person inside the family goes past another's line (not a machine fault): the system does not judge people. It refuses, keeps the record, and tells the one whose line it was.
- The owner key itself is lost or taken: that is the one case with no clean answer here. It needs a recovery way decided ahead of time.

Andrew, 00:18, on the first open question: "The family concept should be able to be split in whatever way one decides. A person can hold some private information towards them. It should be weighted and valued the same as any other social connection. You know, how much you trust said other person. You know, and that should be determined by the user intention."

What that changes in the proposal above:
- There is no fixed shape - not "one family with people inside", not "each person a family". A family is split however its people decide, and can be split again.
- Family is not a special kind of tie. Every tie a person has - a partner, a child, a friend, a workmate, another family's nexus - is one kind of thing: a connection with a weight, which is how much that person trusts the other.
- The weight is the person's own, set by what they say they intend. Nothing sets it for them, and it is theirs to change. It is one-way: how much A trusts B is not how much B trusts A.
- A person can hold things back from anyone, family included. What is shared with a connection follows from the trust given to it - more trust, more is open - not from which box the connection is in.
- So the rule for a private thing leaving is not "is this machine in the family" but "does the owner's trust in this connection reach what this thing asks for". How much a thing asks for is also the owner's to say, by intention, and the system may propose it from the thing's tags but never decides it.

What stays as built: keys and signed standings still say WHO a machine or person is, and zero trust still checks every chunk. Trust weights say how much is open to them once it is known who they are. Identity is proven; trust is given.

What this needs that does not exist yet:
- A connection record on each person's side: who, the weight, when and by whose word it was set.
- A way to say intention about a connection in plain words and have it kept ("my sister can see the food budget, not my work").
- The same refusals and records as above, read against the weight instead of the family line.

Open, for Andrew:
- Whether a child's or dependant's network is the same as an adult's.
- What the owner-key recovery is.
- Whether trust in a connection may also be learned from how that connection behaves (kept promises, crossed lines), offered to the person as a suggestion - or is only ever what the person says.

## 11. How the Eye speaks - built wrong (found 2026-11-10 00:24)

Asked directly on the PC, 00:13: three everyday things; the Eye said nothing to each (its first choice was to rest), in 474 s, 27 s and 15.5 s.

How it is built (projects/behemoth_eye/eye/warp_eye.py, `say`): one word at a time. Before every word the whole Eye looks at what was said again, the say pair chooses one word, and that repeats until it rests - up to the longest answer it was taught (1,130 words).

Andrew, 00:24: "It should do the entire response as a pic not one at a time. So something has went very wrong."

So the word-by-word speaker is not his design. The response is to be made whole, as a picture, the way the Eye makes any picture - not chosen a word at a time. No earlier line in design/ANDREW_DESIGN.md says how the Eye speaks, which is how a builder's usual way (next-word choosing) got in. His line above goes into ANDREW_DESIGN.md with a design test when the speaker is rebuilt.

Asked which "as a pic" meant - a real picture with the words in it, or the whole reply made in one pass as one pattern the way a picture is made whole. Andrew, 00:26: "The second".

Settled: the Eye makes its entire reply in one pass, as one whole pattern. It is not an image, and it is never chosen a word at a time.

What the rebuild has to answer, each by measurement, none decided here:
- What the one pattern is. The Eye already has a form that holds a whole conversation turn at once: the web piece it reads (who said it, what was said, what it holds). The plainest reading is that the reply is made as one of those, whole, and the words are read off it.
- How long a reply may be, with no set length: it has to come from the pattern itself, the way a picture's size is its own.
- How it is taught: the whole reply against the whole reply, in one lesson - which also ends "an answer of N words costs N looks".
- What happens to the 31 answers taught the old way: kept as lessons, taught again in the new form.

## 12. The order, and the conversation portal (2026-11-10 00:30)

Andrew: "Let's swap the order. We need to get testing. We also need to have a conversation portal for the previous part of the conversation where it sees the current part and the past link and gives the current response with the new continue conversation part."

The order now:
1. The phone golem's first step, so there is something to test. The nexus's models do the talking until the Eye can.
2. The Eye's speaker rebuilt to his design (the whole reply in one pass), then fed everyday talk.

The conversation portal, as read from his words:
- A conversation is kept in parts, each linked to the part before it.
- What speaks is shown two things: the current part, and the link to the past - not the whole history laid out again.
- What it gives back is two things: the response to the current part, and a new part that carries the conversation on. That new part is what the next turn's past link points to.
- So a conversation of any length costs the same each turn: the current part and one link.

How this fits what is settled:
- The whole reply in one pass (section 11) is the "current response". The "continue conversation part" is made in the same pass, beside it.
- The golem's own KG (section 8) is where the parts and their links live; a link is followed into the greater graph when the nexus can be reached.
- It is the same for whoever speaks - a house model now, the Eye later - so swapping the speaker changes nothing for the person.

To be measured, not decided here: what a part holds (a turn, or what a turn came to), and what the continue part is made of (the tags the turn settled, the aims it touched, what is still open).

## 13. The phone (2026-11-10 00:37)

Andrew: "It's an S21 Ultra." - the phone he uses every day.

- Samsung Galaxy S21 Ultra: Android, sold with 12 GB or 16 GB of RAM (which one the seed will measure on the phone itself).
- By section 3 that is above the 8 GB "comfortable" line: the plain parts and the light Eye fit easily, and a small language model on the phone (3-4 billion numbers) is possible. Speed and heat are still to be measured on it.
- Termux runs on it, so the first step needs no app store.
- Found reading the seed's fit (warp2/seed/bloom.py): 8 GB RAM, 10 GB free disk and 4 cores make a machine a NEXUS by its hardware alone. This phone meets that. So the fit would call it a nexus, while its standing says golem. Hardware says what a machine can carry; standing says what it is. The fit has to take the standing into account for a phone, or the phone will try to run the full KG and Eye.
- It is his daily phone: nothing the golem does may get in the way of using it. The room rules (leave room for what else is running) apply on the phone as on the PC, and battery and heat are part of "room" there.

## 14. Updating through GitHub (2026-11-10 01:20)

Andrew: "We probably need to set up a updating git hub thing set up."

What is there now (read 01:22):
- WARP2 is already a git folder on the PC: branch main, no remote set, last commit 2026-11-01. Nothing from builds since then is committed, and nothing has ever been pushed.
- .gitignore already keeps out state/ (the KG, the Eye, keys, pictures), archive/, weights and zips.
- His GitHub account has one repository, private, last pushed in January. There is none for WARP2.

What an updating setup would be:
- One private repository for the code tree. The phone and the second PC get updates with one pull; a developer he hands it to gets the same tree.
- Every install that ends DONE makes a commit named for its BUILD_LOG number, and pushes. The history on GitHub is then the build log, build by build, and any build can be gone back to.
- The phone reads with a key that can only read that one repository - never his account's password.

What it must not change:
- GitHub is an outside service, so it is not trusted for being GitHub. The seed's signed manifest is still checked on the machine that takes an update; an update that does not check is refused, wherever it came from.
- Nothing private goes up: no state/, no keys, no pictures, no private side of the KG. Before the first push the tree is searched for anything that should not leave (keys, his words marked private, paths with his name).
- Signing keys never leave the machine that made them.

What only Andrew can do: make the repository on his account (or say to), and sign the PC in to GitHub once. Claude does not enter passwords or make accounts.

Andrew, 01:23: "We should set it up like the seed and the kg split."

What that settles:
- What goes to GitHub is what the seed carries, and it is divided the way the KG is: the public side goes, the private side never does. The same sorting that already says which facts are public says what may be published.
- So the repository is the seed kept up to date: the code tree, the public side of the graph, the Eye parts that may be shared, each update signed the way a seed is. A machine that takes an update checks it as it checks a seed.
- The private side - his chats, pictures, files, people, household - stays on the machines it belongs to and travels only between them, by the family's own signed feeds, never through GitHub.

One thing this turns up, to be settled before a first push: his own sorting (2026-11-03) put his design words on the PRIVATE side. The code tree is full of them - every file's header quotes him, and design/ANDREW_DESIGN.md is all his words - and the seed carries the whole code tree. So today the seed already takes his words wherever it goes. Either the words in the code are public by his choice (they are the design, and a developer needs them), or the seed and the repository must carry the code without them.

Sizes to plan for: the seed zip is 11.8 MB now; GitHub takes single files up to 100 MB, so a large public graph would go up in pieces or as a release, not as one file.

Andrew, 01:25: "I am the creator of said thing. We just need to have everything embarrassing left out, or anything that releases itself to public data left out. So basically anything that tells who I am, or personal thoughts about myself, needs to be expunged. It's like a personal network file, yeah? We're going to have to deal with a sort of situation later on, too, when it comes to family-side protections ... So, we need to get that split up, but we need to at least get things started."

What that settles:
- His design words stay in what is published. He is the creator; the design is his to give.
- Left out of anything published: whatever tells who he is, his personal thoughts about himself, and anything embarrassing. Those are his personal network file - private to him.
- Protections toward family (what a person keeps from the people closest to them) are a later piece, on the trust weights of section 10. Not tonight.
- Start now with the first part.

What telling "who he is" looks like in the tree today (counted 01:27 on the code tree, 2,767 files, state/ and archive/ left out):
- His first name: 4,563 times in 1,785 files (every header credits him by name).
- The PC's user name, mostly inside full Windows paths: about 800 times in 374 files.
- His email address: in 2 files.
- docs/BUILD_LOG.md is 5.1 MB and carries his name 1,206 times, with his words from chats quoted as they were said.
- Other names (the relay contacts): 4,900 times in 131 files.

How to start, without touching the tree he works in:
- A publisher makes the public copy from the live tree through a filter. The live tree is never changed by it.
- In the public copy: his name becomes "the creator"; the user name and full paths become paths from the tree's root; the email is removed.
- The build log is held back whole until it has been gone through - it is where chat words, and so personal remarks, are most likely to be.
- Anything the filter is not sure of is listed for him to look at, and is left out until he says. Left out is the default.
- A test goes with it: the public copy holds none of the strings above, or the publish does not happen.

## 15. One file to run, one directive file it points at (2026-11-10 01:53)

Andrew: "We need to get simpler, down to a single executable file. Something that some ordinary person can get hold of. Run one file, one directive file that is pointed at, and then build from there. It'll lead to a much greater level of simplicity than ... everything else that's come."

What that settles:
- A person gets ONE file and runs it. Nothing else to download by hand, nothing to install first.
- That file points at ONE directive file. The directive says what to build from: where the seed is, how to check it, what the machine needs.
- Everything else is built from there, on the person's machine.

What that asks of today's start (a zip, a .bat, and Python 3.11 already installed):
- The one file has to bring its own way to run: an ordinary person has no Python.
- The one file knows only two things: where the directive is, and the maker's fingerprint. The directive can change (a new seed, a new address) without the one file changing - that is what keeps it "updating".
- The check does not get weaker for being simple: the directive names the seed's manifest and signature; the one file refuses a seed that does not match the fingerprint it carries.
- It shows what it is doing at every step, in plain words.

To be found out before building, not decided here:
- What kind of file. A real program file (.exe) is the simplest thing to hand someone, but Windows warns on one that has no paid signature. A script file (.bat) raises no such warning and can be read by anyone, but looks less like a program.
- What it fetches to run with (Python, and the large parts such as torch - about 2 GB), and how it shows that wait.
- The same idea on the phone: one file run in Termux, the same directive.

## Sources

- On-device runtimes compared: https://andrew.ooo/answers/best-on-device-llm-runtimes-for-mobile-and-desktop-apps-2026/
- Local models on Android, memory and heat: https://bestllmfor.com/guide/llm-local-android-smartphone/
- Python on Android (CPython docs): https://remotebranch.eu/Stowage/cpython/src/branch/3.15/Doc/using/android.rst
- "Having Lunch Now" - a proactive day-planning agent, CHI '26: https://arxiv.org/html/2509.24073v4
- How people use ChatGPT for long-term life planning: https://arxiv.org/html/2512.11096
- Evaluating budgeting apps (45 apps): https://eprints.lancs.ac.uk/200745/1/Evaluating_Budgeting_Apps_Limited_Support_for_Budgeting_Compared_to_Tracking_.pdf
- The influence of budgets on consumer spending: https://research-portal.st-andrews.ac.uk/en/publications/the-influence-of-budgets-on-consumer-spending/
- ReFED / YouGov household food survey, 2026: https://refed.org/uploads/2026-refed-yougov-survey-report-final.pdf
