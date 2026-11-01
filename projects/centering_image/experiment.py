# WARP2/projects/centering_image/experiment.py
# Used by: controller.py, CLI, training tests.
# Uses: projects/behemoth_eye/eye/warp_pictures.py (EyePictures — the WARP's one Eye), generator.py, readers.py, reader_call.py, trainer.py, image_search.py, monitor.py,
#       research_source.py, research_curriculum.py, concept_index.py; and, for
#       a run on the live state, WARP2's warp2/projects/{acting,runs}.py,
#       warp2/record/pathway.py and warp2/store/store.py (warp_hand).
# Description: Bounded generate/read/train curriculum with search recovery and durable evidence.
# User intention: Keep generating and training until a tag passes, then move on; give up after recovery fails.
# User intention (2026-09-08): research is what supplies new kinds of images. A new subject is
# researched before its first attempt, every reader observation grounds concepts, and the next
# subject is chosen from grounded concepts rather than from the written SUBJECTS list.
from __future__ import annotations
import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import hashlib
import os
from pathlib import Path
import queue
import random
import threading
import time
import uuid
import itertools
from collections import deque

from generator import form_tag
# Intention: pictures are made by pairs of pop networks since 2026-09-19, when
# the Eye parts were taken out. The folder above the project is put on the
# path so the pairs are found the same way from a test, the loop or a run.
import sys as _sys
_PROJECTS = str(Path(__file__).resolve().parents[1])
if _PROJECTS not in _sys.path:
    _sys.path.insert(0, _PROJECTS)
from behemoth_eye.eye.warp_pictures import EyePictures
from image_search import CommonsSearch
from monitor import STATE, publish
from readers import OllamaReader, available_readers, combine, fully_recognised
from trainer import TrainingBlock
from spaces import update_space, read_space, list_spaces, pending, acknowledge
from curriculum import Curriculum, judge
from concept_index import ConceptIndex
from research_source import SubjectResearch
from research_curriculum import ResearchCurriculum
from concept_seeding import ConceptSeeding

SUBJECTS = ('red apple', 'yellow banana', 'orange pumpkin', 'green tree', 'red flower',
            'blue butterfly', 'white rabbit', 'brown dog', 'black cat', 'red car',
            'blue boat', 'yellow duck', 'brown horse', 'snowy mountain', 'green frog',
            'white teapot', 'red bicycle', 'orange carrot', 'yellow sunflower', 'blue bird')


# Intention (2026-10-09, fix 3.5, check B6): a drawing is taught as the
# subject only when the readers passed it. The trainer teaches any score above
# nought as "this is the subject", so a 0.2 attempt was taught as one.
def taught_if_passed(block, tag, path, verdict, readers, sample):
    """Add the drawing to the training block when `verdict` passed; the example added, or None."""
    if not verdict.get('passed') or verdict.get('training_score') is None:
        return None
    return block.add(tag, path, verdict['training_score'], readers, sample)


# Intention (2026-10-09, fix 3.8, check F4): a model asked for a new subject
# to draw. The answer streams and the only wait is on silence, so a model
# still writing is never cut off (it had a flat 30 s); an answer that ran out
# of room is asked once more with twice the room (it had a fixed 80).
def proposed_subject(known, endpoint='http://127.0.0.1:11434', silence=None, room=80):
    """A short new subject, lower case, that is not in `known`'s most recent names; ValueError if none."""
    import reader_call
    prompt=('Suggest one concrete, visually recognizable thing to draw, possibly with a color or setting. '
            'Return only JSON {"subject":"short description"}. Avoid these: '+', '.join(sorted(known)[-80:]))
    body=dict(model='qwen3:1.7b',think=False,format='json',keep_alive=0,
              messages=[dict(role='user',content=prompt)],options={'temperature':0.8,'num_predict':room})
    said=reader_call.ask(endpoint,body,silence)
    if said['done_reason']=='length':
        said=reader_call.ask(endpoint,dict(body,options=dict(body['options'],num_predict=2*room)),silence)
    value=json.loads(said['content'])['subject']
    if not isinstance(value,str) or not 1<=len(value)<=150: raise ValueError('Invalid generated subject')
    return value.lower().strip()


@dataclass
class Config:
    """Visible experiment budgets; passing thresholds are declared before the run."""
    tasks: int = 0
    attempts: int = 12
    stagnation: int = 3
    recovery_attempts: int = 6
    epochs: int = 2
    side: int = 24
    pass_score: float = 1.0
    reference_score: float = 0.5
    seed: int = 0
    search: bool = True
    readers: tuple = ('moondream:latest', 'huihui_ai/qwen3.5-abliterated:9b')
    subject: str = ''
    passes_to_raise: int = 3
    review_every: int = 3
    review_hours: float = 1.0

    def validate(self):
        self.pass_score = 1.0
        if type(self.tasks) is not int or self.tasks < 0:
            raise ValueError('tasks must be zero for continuous learning or a positive count')
        for name in ('attempts', 'stagnation', 'recovery_attempts', 'epochs', 'side', 'passes_to_raise', 'review_every'):
            if type(getattr(self, name)) is not int or getattr(self, name) < 1:
                raise ValueError(f'{name} must be a positive integer')
        if self.side > 64:
            raise ValueError('The native experimental adapter supports side lengths up to 64')
        if not 0 < self.review_hours <= 24:
            raise ValueError('review_hours must be between zero and 24')
        if not 0 < self.pass_score <= 1 or not 0 <= self.reference_score <= 1:
            raise ValueError('Passing and reference scores must be fractions')
        if len(set(self.readers)) < 2:
            raise ValueError('At least two distinct reader models are required')
        return self


class Stopped(Exception):
    """A user stop exits cleanly with a paired model/block checkpoint."""


class Run:
    """Own the experiment; UI actions are small requests, never GUI-thread training."""
    def __init__(self, state, config, model=None, readers=None, search=None, resume=None, hand=None):
        self.config = config.validate()
        self.state = Path(state)
        name = datetime.now(timezone.utc).strftime('run_%Y%m%dT%H%M%S_')+uuid.uuid4().hex[:8]
        self.home = self.state/name
        self.home.mkdir(parents=True)
        self.hand = hand
        self.lock = threading.RLock()
        self.finished = threading.Event()
        self.model = model or EyePictures(self.state, longest=config.side)
        self.block = TrainingBlock(self.model.model_id)
        if resume:
            self.model = EyePictures.load(Path(resume)/'model.json')
            self.block = TrainingBlock.load(Path(resume)/'block.json')
        self.curriculum=Curriculum(passes_to_raise=config.passes_to_raise,review_every=config.review_every,review_hours=config.review_hours)
        if resume and (Path(resume)/'curriculum.json').exists():
            self.curriculum=Curriculum.load(Path(resume)/'curriculum.json')
            self.curriculum.passes_to_raise=config.passes_to_raise
            self.curriculum.review_every=config.review_every
            self.curriculum.review_hours=config.review_hours
        for example in self.block.examples:self.curriculum.import_subject(example['tag'])
        self.reviewing=False
        self.current_standard=self.curriculum.standard(config.pass_score)
        self.readers = readers if readers is not None else [OllamaReader(n) for n in config.readers]
        self.search = search if search is not None else CommonsSearch()
        # Intention: concepts are shared across every subject and travel with the
        # model that earned them, so continuing a run never starts them over.
        self.concepts = ConceptIndex()
        if resume and (Path(resume)/'concepts.json').exists():
            self.concepts = ConceptIndex.load(Path(resume)/'concepts.json')
        self.research = SubjectResearch(search=self.search)
        self.research_curriculum = ResearchCurriculum(self.concepts)
        # Intention: the population's members are the researched concepts
        # themselves. Nothing generates from it yet — generator.py is still one
        # pair per pixel channel — so this holds the population and reports its
        # size while the generation side is moved onto it.
        self.seeding = ConceptSeeding(self.concepts)
        self.seeding.seed()
        # Intention: research already downloaded and read this subject's
        # references. Recovery verifying those same references costs nothing;
        # fetching them a second time would be the same query paid for twice.
        self.studied = {}
        self.chosen_reason = 'seed subject: research has grounded no concepts yet'
        if not config.seed:
            config.seed = time.time_ns()
        self.rng = random.Random(config.seed)
        self.outcomes = []
        self.requests = deque()
        for saved_space in list_spaces(self.state):
            if saved_space.get('status')=='queued' and saved_space.get('request_id'):
                self.requests.append((saved_space['tag']['name'],saved_space['request_id']))
        self.deferred = deque()
        self.known = {e['tag']['name'] for e in self.block.examples}
        self.guidance = {}
        for example in self.block.examples:
            if example.get('human_feedback'):
                self.guidance[example['tag']['tag_id']]=example['human_feedback'][-1].get('text','')
        self.snapshot = dict(run_id=name, task='Preparing random subjects', status='running',
                             stage='generating', attempt=0, message='Starting the native Eye image model',
                             readers=[], metrics={}, history=[], events=[], outcomes=[],
                             training={}, config=asdict(config), pid=os.getpid())
        (self.home/'config.json').write_text(json.dumps(asdict(config)), encoding='utf-8')
        (self.home/'source_hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in Path(__file__).resolve().parent.glob('*.py')}, indent=2), encoding='utf-8')
        self.record('run_started', config=asdict(config), resumed_from=str(resume) if resume else None)

    def service(self):
        """Apply user messages at safe model boundaries, retaining every original message."""
        feedback_applied=False
        for path, message in pending(self.state):
            try:
                kind=message['kind']
                if kind=='request':
                    tag=form_tag(message['subject'])
                    pace=float(message.get('pace_seconds',0))
                    if not tag['name'] or not 0 <= pace <= 86400: raise ValueError('Invalid subject or pace')
                    self.requests.append((tag['name'],message['id']))
                    update_space(self.state,tag,status='queued',pace_seconds=pace,request_id=message['id'])
                elif kind=='pace':
                    tag=message['tag']
                    pace=float(message['pace_seconds'])
                    if not 0 <= pace <= 86400: raise ValueError('Pace must be between 0 and 86400 seconds')
                    update_space(self.state,tag,pace_seconds=pace)
                elif kind=='feedback':
                    image=Path(message['image_path']).resolve()
                    if not image.is_relative_to(self.state.resolve()): raise ValueError('Feedback image is outside this project state')
                    example=next((e for e in self.block.examples if Path(e['image_path']).resolve()==image),None)
                    if example is None:
                        metadata=image.with_suffix('.sample.json')
                        if not metadata.exists(): raise ValueError('This image has no trainable sample record')
                        original=json.loads(metadata.read_text())
                        example=self.block.add(original['tag'],image,float(message['score']),[],original['sample'])
                    score=float(message['score'])
                    if not 0<=score<=1: raise ValueError('Feedback score must be between zero and one')
                    example.setdefault('human_feedback',[]).append(message)
                    example['score']=score
                    self.guidance[example['tag']['tag_id']]=str(message.get('text',''))
                    update_space(self.state,example['tag'],feedback=message)
                    self.requests.appendleft((example['tag']['name'],message['id']))
                    feedback_applied=True
                    self.checkpoint()
                else: raise ValueError('Unknown user message')
                self.record('user_message_applied',message=message)
                acknowledge(path,'applied')
            except Exception as exc:
                self.record('user_message_rejected',message=message,error=str(exc))
                acknowledge(path,str(exc))
        if feedback_applied:
            self.update('Training on your image feedback and the accumulated block.',stage='training')
            self.train()

    def next_subject(self, subjects):
        """Serve requests first, then choose a previously unseen subject for continuous learning."""
        self.reviewing=False
        if self.requests: return (*self.requests.popleft(),)
        if self.deferred: return self.deferred.popleft(),None
        review=self.curriculum.due()
        if review:
            self.reviewing=True
            self.curriculum.reviewed()
            return review,None
        if self.config.subject: return self.config.subject,None
        # Intention: research chooses first. The written SUBJECTS list is a seed
        # for a model that has grounded nothing yet, not the limit of what can
        # be learned; the moment concepts exist, the next kind of image is a
        # combination of them that has never been a subject.
        proposal = self.research_curriculum.choose(self.known)
        if proposal is not None:
            self.chosen_reason = proposal.reason
            self.record('subject_from_research', subject=proposal.subject, kind=proposal.kind,
                        coverage=proposal.coverage, support=proposal.support,
                        known_terms=list(proposal.known_terms),
                        new_terms=list(proposal.new_terms), reason=proposal.reason)
            return proposal.subject, None
        for subject in subjects:
            if subject not in self.known:
                self.chosen_reason = 'seed subject: research has grounded no concepts yet'
                return subject,None
        self.update('Choosing a new visual subject to learn.',stage='generating')
        try:
            subject=self.external(lambda: proposed_subject(self.known))
            if subject not in self.known: return subject,None
        except Stopped: raise
        except Exception as exc: self.record('subject_proposal_failed',error=str(exc))
        # Network failure never exhausts the local curriculum.
        settings=('on a beach','in a forest','beside a river','under a blue sky','in a garden','in the snow')
        for _ in range(100):
            subject=f'{self.rng.choice(subjects)} {self.rng.choice(settings)} beside a {self.rng.choice(subjects)}'
            if subject not in self.known: return subject,None
        return self.rng.choice(subjects),None

    def space_image(self, tag, path, sample, kind='attempt', score=None, evidence=None):
        """Each subject keeps its own images, complete samples and later feedback targets."""
        path.with_suffix('.sample.json').write_text(json.dumps(dict(tag=tag,sample=sample,kind=kind)),encoding='utf-8')
        update_space(self.state,tag,image=dict(path=str(path.resolve()),run=self.home.name,
            attempt=self.snapshot['attempt'],kind=kind,score=score,
            recognition=evidence),status='learning')

    def record(self, event, **payload):
        """Append full evidence; snapshots may be short but run history is never truncated."""
        row = dict(payload, event=event)
        row.setdefault('time', datetime.now(timezone.utc).isoformat())
        with self.lock, (self.home/'evidence.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(row, ensure_ascii=False)+'\n')

    def update(self, message=None, **fields):
        """Publish the actual stage and keep the full event journal separately."""
        with self.lock:
            self.snapshot.update(fields)
            if message:
                self.snapshot['message'] = message
                row = dict(time=datetime.now(timezone.utc).isoformat(), stage=self.snapshot['stage'], message=message)
                self.snapshot['events'] = (self.snapshot['events']+[row])[-100:]
                self.record('activity', **row)
            try:
                publish(self.home, self.snapshot)
            except PermissionError as exc:
                # Status publication must not kill training; the heartbeat retries.
                self.record('monitor_publish_delayed', error=str(exc))
            if self.hand is not None:
                try:
                    self.hand.note({
                        'status': self.snapshot.get('status', 'running'),
                        'attempts': self.snapshot.get('attempt', 0),
                        'measured': {'reader_acceptance': self.snapshot.get('metrics', {}).get('reader_acceptance', 0.0)},
                    })
                except Exception as exc:
                    self.record('hand_note_delayed', error=str(exc))

    def act(self, verb, fn, score=None, mutating=False, **context):
        """Intention: route a stage through the guarded pathway if a hand exists,
        or execute inline directly."""
        if self.hand is not None:
            res = self.hand.act(verb, fn, isolate=False, score=score, mutating=mutating, **context)
            if res.get('outcome') == 'ok':
                return res.get('value')
            if res.get('error'):
                self.record(f'{verb}_pathway_error', error=res['error'])
            return None
        return fn()

    def heartbeat(self):
        """Long inference and training stages remain visibly alive."""
        while not self.finished.wait(5):
            self.update()

    def stopped(self):
        """The project stop request belongs to this exact run."""
        return (self.home/'stop.request').exists()

    def control(self):
        """Pause at safe boundaries; stopping always interrupts a paused run."""
        if self.stopped():
            raise Stopped()
        if (self.home/'pause.request').exists():
            self.update('Paused by user. Model and evidence retained.', status='paused')
            while (self.home/'pause.request').exists():
                if self.stopped():
                    raise Stopped()
                time.sleep(0.1)
            self.update('Resuming the current tag.', status='running')

    def external(self, function):
        """Allow stop requests during bounded network calls without freezing the UI."""
        result = queue.Queue()
        def work():
            try:
                result.put((True, function()))
            except Exception as exc:
                result.put((False, exc))
        threading.Thread(target=work, daemon=True).start()
        while True:
            self.control()
            try:
                okay, value = result.get(timeout=0.2)
                if not okay:
                    raise value
                return value
            except queue.Empty:
                continue

    def read_image(self, path, tag, label='attempt'):
        """Ask every configured reader and preserve failures without manufacturing zero evidence."""
        results = []
        for reader in self.readers:
            self.control()
            self.update(f'{reader.name} is reading the {label}.', stage='reading', readers=results)
            try:
                result = self.act('reading', lambda: self.external(lambda: reader.read(path, tag)))
                if not isinstance(result, dict):
                    result = {'name': reader.name, 'error': 'Reading stage returned no result', 'observation': 'Reader unavailable', 'difference': 'error'}
            except Stopped:
                raise
            except Exception as exc:
                result = {'name': reader.name, 'error': str(exc), 'observation': 'Reader unavailable', 'difference': str(exc)}
            results.append(result)
            self.record('reader_response', tag=tag, image=str(path), kind=label, response=result)
            self.update(readers=results)
        self.absorb(tag, results)
        return results, combine(results, len(self.readers))

    def absorb(self, tag, results):
        """Ground candidate concepts against what the readers actually said.

        Intention: a reader describing a real image is the only evidence that
        admits a concept, which is why no list of unwanted words exists in this
        project. Every reading is offered to the shared index, including a
        reading of an online reference, because both are real images.
        """
        grounded = []
        for result in results:
            if result.get('error'):
                continue
            observation = str(result.get('observation') or '').strip()
            if observation:
                grounded += self.concepts.read(tag['name'], observation)
        grounded = sorted(set(grounded))
        if grounded:
            self.record('concepts_grounded', tag=tag, grounded=grounded)
            self.seeding.seed()
        self.update(concepts=self.concept_summary(tag['name']))
        return grounded

    def show_only_if_recognised(self, path, evidence):
        """Publish an image to the window only when every reader recognised it fully.

        Intention: Andrew, 2026-09-08 — "it should not show an image unless the
        reader says it is 100% and just retrain if it is not." Anything less is
        still generated, still read, still trained on and still kept in the
        subject's own image history where it can be given feedback; it is only
        not put on the window as though it were the thing that was asked for.
        """
        complete = bool(evidence.get('complete'))
        minimum = evidence.get('minimum')
        recognised = fully_recognised(evidence)
        if recognised:
            self.update(image=Path(path).name, withheld=None,
                        image_approval=dict(image=Path(path).name, **evidence))
        else:
            said = 'no reader returned a score' if minimum is None else f'{minimum:.0%}'
            self.update(image=None, image_approval=None,
                        withheld=(f'Not shown: every reader must recognise this at 100%. '
                                  f'Lowest reader recognition was {said}'
                                  f'{"" if complete else "; a reader gave no usable score"}. '
                                  f'{"A caption-derived score is not explicit reader approval. " if not evidence.get("explicit", True) else ""}'
                                  f'Retraining on it.'))
        self.record('display_decision', image=Path(path).name, shown=recognised,
                    minimum=minimum, complete=complete)
        return recognised

    def concept_summary(self, subject=None):
        """Intention: what the interface window needs to show the population —
        how many concepts are held, and which of them this subject is made of."""
        concepts = self.concepts.concepts()
        return {'grounded': len(concepts),
                'candidates': len(self.concepts.candidates),
                'subjects': len(self.concepts.subjects()),
                'population_pairs': self.seeding.population_state()['pairs'],
                'newest': concepts[-60:],
                'for_subject': self.concepts.for_subject(subject) if subject else []}

    def research_summary(self, record):
        """Intention: the research pass in the small form the window shows,
        with the full pass kept in the run's evidence rather than the snapshot."""
        return {'subject': record['subject'],
                'references': record['reference_count'],
                'titles': [row.get('title', '') for row in record['references']][:6],
                'proposed': len(record['proposed']),
                'already_known': record['already_known'][:40],
                'coverage': record['coverage'],
                'errors': [str(row.get('error')) for row in record['errors']][:4]}

    def study(self, tag):
        """Research a subject before its first attempt, not only after it stalls.

        Intention: Andrew, 2026-09-08 — the system trains on producing new kinds
        of images from research, so research runs because a subject is new, not
        because training on it has already failed. It proposes concepts and
        grounds none; grounding needs a reader looking at an image.
        """
        if not self.config.search:
            return None
        if tag['tag_id'] in self.studied:
            record = self.studied[tag['tag_id']]
            self.update(research=self.research_summary(record))
            return record
        self.update(f'Researching {tag["name"]} before the first attempt.', stage='searching')
        destination = self.home/'references'/tag['tag_id'].replace(':', '_')
        try:
            record = self.act('searching', lambda: self.external(
                lambda: self.research.research(tag, destination, self.concepts)))
        except Stopped:
            raise
        except Exception as exc:
            self.record('research_failed', tag=tag, error=str(exc))
            self.update(f'Research for {tag["name"]} failed: {exc}', stage='searching')
            return None
        if record is None:
            return None
        self.studied[tag['tag_id']] = record
        self.record('subject_researched', **record)
        self.update(f'Research read {record["reference_count"]} references for '
                    f'{tag["name"]} and proposed {len(record["proposed"])} candidate concepts.',
                    stage='searching', research=self.research_summary(record),
                    concepts=self.concept_summary(tag['name']))
        return record

    def checkpoint(self):
        """Save model and exposure block as one complete, selectable checkpoint directory."""
        name = f'checkpoint_{self.snapshot["attempt"]:05d}_{self.block.rounds:05d}_{uuid.uuid4().hex[:6]}'
        pending = self.home/(name+'.pending')
        pending.mkdir()
        self.model.save(pending/'model.json')
        self.block.save(pending/'block.json')
        self.curriculum.save(pending/'curriculum.json')
        self.concepts.save(pending/'concepts.json')
        (pending/'receipt.json').write_text(json.dumps({'run': self.home.name, 'rounds': self.block.rounds}), encoding='utf-8')
        pending.rename(self.home/name)
        self.update(checkpoint=name)
        return self.home/name

    def train(self):
        """Analyze all current losses, replay all retained examples, expose actual loss changes."""
        for epoch in range(self.config.epochs):
            self.control()
            self.update(f'Training block: {len(self.block.examples)} examples · pass {epoch+1}/{self.config.epochs}', stage='training')
            def progress(done, total, row):
                self.record('training_update', **row)
                if done == total or done % 4 == 0:
                    self.update(training=dict(examples=total, processed=done,
                        rounds=self.block.rounds, loss_before=row['loss_before'], loss_after=row['loss_after'],
                        training_mass=sum(e['trained_mass'] for e in self.block.examples)))
            def _train_block():
                self.block.train(self.model, cancel=self.stopped, progress=progress)
            score_val = int(max(1, min(1000, float(self.snapshot.get('metrics', {}).get('reader_acceptance', 0.5) or 0.5) * 1000)))
            self.act('training', _train_block, score=score_val, mutating=True)
            self.update(block_examples=[dict(id=e['id'], tag=e['tag']['name'], kind=e['kind'],
                loss=e.get('current_loss'), trained_mass=e['trained_mass'], presentations=e['presentations'],
                gain=e.get('gain_per_training_mass'), plateau=e.get('plateau'), weight=e.get('weight_share')) for e in self.block.examples][-300:])
        self.checkpoint()

    def recover(self, tag):
        """Search once per tag, verify references with the same readers, then train on usable evidence."""
        studied = self.studied.get(tag['tag_id'])
        if studied is not None:
            self.update('Progress stalled. Verifying the references research already read for this subject.',
                        stage='searching')
            found = studied['references']
        else:
            self.update('Progress stalled. Searching Wikimedia Commons for reference images.', stage='searching')
            try:
                found = self.act('searching', lambda: self.external(lambda: self.search.fetch(tag, self.home/'references'/tag['tag_id'].replace(':', '_'))))
                if found is None:
                    found = []
            except Stopped:
                raise
            except Exception as exc:
                found = [{'error': str(exc)}]
        self.record('search_results', tag=tag, results=found, from_research=studied is not None)
        accepted = 0
        for ref in found:
            if 'image_path' not in ref:
                self.update('Reference search failed: '+str(ref.get('error', 'No image returned')), stage='searching')
                continue
            path = Path(ref['image_path'])
            self.update(reference_image=path.relative_to(self.home).as_posix())
            readers, evidence = self.read_image(path, tag, 'online reference')
            from concept_terms import extract_all_tags
            ref_tags = extract_all_tags(ref, subject=tag.get('name'))
            for r in readers:
                if r.get('observation'):
                    ref_tags.extend(extract_all_tags(r['observation'], subject=tag.get('name')))
            ref_tags = sorted(set(ref_tags))
            if ref_tags and 'tags' in tag and isinstance(tag['tags'], list):
                from generator import concept_tag
                for rt in ref_tags:
                    if not any(t.get('name') == rt for t in tag['tags'] if isinstance(t, dict)):
                        tag['tags'].append(concept_tag(rt))
            if evidence['complete'] and evidence['minimum'] >= self.config.reference_score:
                self.block.add(tag, path, evidence['score'], readers, kind='reference', tags=ref_tags)
                accepted += 1
            self.record('reference_verdict', reference=ref, accepted=evidence['complete'] and evidence['minimum'] >= self.config.reference_score, tags=ref_tags)
        self.update(f'Online recovery found {accepted} usable references. Continuing with a bounded recovery budget.', stage='deriving')
        if accepted:
            self.train()
        return accepted

    def execute(self):
        """Advance only after a reader-verified pass or an explicitly recorded give-up."""
        self.update()
        threading.Thread(target=self.heartbeat, daemon=True).start()
        try:
            self.checkpoint()
            subjects = list(SUBJECTS)
            self.rng.shuffle(subjects)
            for task_number in (itertools.count() if self.config.tasks==0 else range(self.config.tasks)):
                self.control()
                self.service()
                subject,request_id = self.next_subject(subjects)
                self.known.add(subject)
                tag = form_tag(subject)
                self.curriculum.import_subject(tag)
                self.current_standard=self.curriculum.standard(self.config.pass_score)
                if tag['tag_id'] in self.guidance: tag['data']['human_guidance']=self.guidance[tag['tag_id']]
                space=update_space(self.state,tag,status='learning')
                last_started=0.0
                best, stalled, searched, after_search = -1.0, 0, False, 0
                outcome = 'retry_queued'
                reason = 'Attempt block exhausted; retained in the training queue until every reader reaches 100%'
                self.update(f'Starting {"review" if self.reviewing else "requested" if request_id else "new"} tag {task_number+1}: {subject}',
                            chosen_reason=self.chosen_reason,
                            concepts=self.concept_summary(subject),
                            proposals=[dict(subject=p.subject, kind=p.kind, support=p.support,
                                            coverage=p.coverage, reason=p.reason)
                                       for p in self.research_curriculum.proposals(self.known)[:12]],
                            task=subject, tag=tag, metrics={}, history=[], image=None,
                            reference_image=None, readers=[], quality={}, stage='generating',
                            learning_standard=self.current_standard,task_kind='review' if self.reviewing else 'learning',
                            research=None, withheld='Nothing generated for this subject yet.',
                            review_schedule=list(self.curriculum.subjects.values())[-100:])
                # Requests and resumed reviews also need references. study()
                # reuses this run's cached research for repeated visits.
                self.study(tag)
                maximum = self.config.attempts + (self.config.recovery_attempts if self.config.search else 0)
                for attempt in range(1, maximum+1):
                    self.control()
                    self.service()
                    if self.requests and not request_id and attempt>1:
                        self.deferred.append(subject)
                        outcome,reason='deferred','Giving priority to your requested image'
                        break
                    pace=float(read_space(self.state,tag['tag_id']).get('pace_seconds',0))
                    while time.monotonic()-last_started < pace:
                        self.control()
                        self.service()
                        if self.requests and not request_id: break
                        self.update(f'Waiting for this subject\'s {pace:g}-second image pace.')
                        time.sleep(min(1,max(0.01,pace-(time.monotonic()-last_started))))
                        pace=float(read_space(self.state,tag['tag_id']).get('pace_seconds',0))
                    last_started=time.monotonic()
                    number = self.snapshot['attempt']+1
                    path = self.home/f'attempt_{number:05d}.png'
                    exploration = min(0.45, 0.12+0.05*stalled)
                    # With a supported reference, use the learned mean every other attempt.
                    if searched and attempt % 2 == 0:
                        exploration = 0
                    if self.reviewing and attempt==1:exploration=0
                    self.update(f'Generating {subject} · attempt {attempt} · {"recovery" if searched else "initial training"}',
                                stage='generating', attempt=number, readers=[])
                    sample = self.act('generating', lambda: self.model.generate(tag, path, self.rng.randrange(2**32), exploration))
                    self.space_image(tag,path,sample)
                    # Intention (Andrew, 2026-09-08): an attempt is not shown
                    # before it has been read, because showing it first shows
                    # every attempt, and most of them are not the thing asked
                    # for. It stays recorded evidence either way.
                    self.update(image=None, withheld='This attempt is being read.')
                    responses, evidence = self.read_image(path, tag)
                    quality_verdict=judge(responses,self.current_standard,len(self.readers))
                    self.record('attempt', tag=tag, image=path.name, sample=sample, evidence=evidence)
                    self.record('quality_judgement',tag=tag,image=path.name,standard=self.current_standard,verdict=quality_verdict)
                    if self.reviewing and attempt==1 and not quality_verdict['passed']:
                        self.record('review_needs_retraining',tag=tag,failures=quality_verdict['failures'])
                    score = evidence['score']
                    self.space_image(tag,path,sample,score=score,evidence=evidence)
                    self.show_only_if_recognised(path, evidence)
                    self.update(stage='deriving', metrics={'reader_acceptance': score},quality=quality_verdict,
                                history=(self.snapshot['history']+[{'reader_acceptance': score}])[-200:])
                    taught_if_passed(self.block, tag, path, quality_verdict, responses, sample)
                    if quality_verdict['passed']:
                        verification = self.home/f'verify_{number:05d}.png'
                        verification_sample = self.model.generate(tag, verification, self.rng.randrange(2**32), exploration=0)
                        self.space_image(tag,verification,verification_sample,kind='verification')
                        self.update('Checking a fresh image from the learned model before passing this tag.',
                                    stage='evaluating', image=None,
                                    withheld='The verification image is being read.')
                        checked, verdict = self.read_image(verification, tag, 'verification image')
                        self.show_only_if_recognised(verification, verdict)
                        verified_quality=judge(checked,self.current_standard,len(self.readers))
                        self.update(quality=verified_quality)
                        self.record('pass_verification', tag=tag, image=verification.name, evidence=verdict)
                        self.record('quality_verification',tag=tag,standard=self.current_standard,verdict=verified_quality)
                        self.space_image(tag,verification,verification_sample,kind='verification',score=verdict['score'],evidence=verdict)
                        taught_if_passed(self.block, tag, verification, verified_quality, checked, verification_sample)
                        if verified_quality['passed']:
                            best = max(best, score)
                            outcome, reason = 'passed', f'Recognition and all quality dimensions met standard {self.current_standard["level"]+1} on the attempt and verification'
                            break
                    if score is not None:
                        self.train()
                    improved = score is not None and score > best+0.01
                    if improved:
                        best, stalled = score, 0
                    else:
                        stalled += 1
                    if searched:
                        after_search += 1
                        if after_search >= self.config.recovery_attempts:
                            reason = 'Recovery block exhausted; retained in the training queue for another block'
                            break
                    elif self.config.search and (stalled >= self.config.stagnation or attempt == self.config.attempts):
                        searched = True
                        self.recover(tag)
                        stalled = 0
                    elif not self.config.search and attempt >= self.config.attempts:
                        break
                self.outcomes.append(dict(tag=tag, outcome=outcome, reason=reason, best_reader_score=max(0, best)))
                self.outcomes=self.outcomes[-100:]
                if outcome!='deferred':
                    review_record=self.curriculum.finish(tag,outcome=='passed',self.current_standard,review=self.reviewing)
                    update_space(self.state,tag,status=outcome,reason=reason,
                        standard_level=review_record['level_passed'],next_review_at=review_record['next_review_at'],
                        reviews=review_record['reviews'],qualified=review_record['qualified'])
                else:update_space(self.state,tag,status=outcome,reason=reason)
                self.record('tag_finished', **self.outcomes[-1])
                self.update(f'{subject}: {outcome.replace("_", " ")} — {reason}.', outcomes=list(self.outcomes),subjects_completed=task_number+1,
                            next_standard=self.curriculum.standard(self.config.pass_score),review_schedule=list(self.curriculum.subjects.values())[-100:])
                self.checkpoint()
            passed = sum(x['outcome']=='passed' for x in self.outcomes)
            self.update(f'Run finished: {passed} passed, {len(self.outcomes)-passed} unfinished visits. Pending subjects and weights saved for continuation.', status='completed')
        except Stopped:
            self.checkpoint()
            self.update('Stopped by user. Model, accumulated block and loss history saved.', status='stopped')
        except Exception as exc:
            self.record('run_error', error=str(exc))
            self.update(f'Run failed: {exc}', status='failed')
            raise
        finally:
            self.finished.set()
        return self.outcomes


def warp_hand(state):
    """The WARP2 pathway's hand for this run, or None when it should not have one.

    Intention: Andrew, 2026-09-07 — "All actions made with them or on them are
    placed into the kg". `Run` has taken a `hand` since then and nothing ever
    gave it one, so no stage of a real run reached WARP2's journal or store
    (found 2026-09-18). Only the project's own live state gets a hand: a run
    started on any other state (a test, a scratch copy) must not write into
    WARP2's live record. Built from the tree this file sits in.
    """
    if Path(state).resolve() != Path(STATE).resolve():
        return None
    import sys
    root = Path(__file__).resolve().parents[2]
    if not (root/'warp2').is_dir():
        return None
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from warp2.projects.acting import ProjectHand
    from warp2.projects.runs import Runs
    from warp2.record.pathway import Pathway
    from warp2.store.store import Store, store_home
    warp_state = root/'state'
    pathway = Pathway(root, warp_state, run_id='project_centering_image')
    return ProjectHand('project:centering_image', '', pathway,
                       Runs(Store(store_home(warp_state), run='centering_image')))


def main():
    """One runner process per state directory; controls remain responsive in the observer."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--state', type=Path, default=STATE)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--resume', type=Path)
    args = parser.parse_args()
    config = Config(**json.loads(args.config.read_text())) if args.config else Config()
    args.state.mkdir(parents=True, exist_ok=True)
    lease = (args.state/'runner.lock').open('a+b')
    lease.seek(0)
    if os.name == 'nt':
        import msvcrt
        if lease.read(1) == b'':
            lease.write(b'0')
            lease.flush()
        lease.seek(0)
        msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        hand = warp_hand(args.state)
        run = Run(args.state, config, resume=args.resume, hand=hand)
        if hand is not None:
            # Intention: the hand names the run it acts for, once the run has a name.
            hand.run = run.home.name
        run.execute()
    finally:
        lease.close()


if __name__ == '__main__':
    main()
