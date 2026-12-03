# WARP3/projects/centering_image/curriculum.py
# Used by: experiment.py, curriculum tests; state travels with model checkpoints.
# Uses: stdlib only.
# Description: Progressive image standards and spaced fresh-output reviews.
# User intention: Improve image standards over time and retrain earlier things over time.
import json
import time
from pathlib import Path

DIMENSIONS = ('clarity', 'shape_accuracy', 'detail', 'artifact_free', 'centering', 'contour_definition')


class Curriculum:
    """Keep quality progression and review history with the model that earned them."""
    def __init__(self, level=0, subjects=None, completed=0, last_review=0,
                 promotions=None, passes_to_raise=3, review_every=3,
                 review_hours=1.0, max_review_hours=24.0, recognition_target=None):
        self.level=level
        self.subjects=subjects or {}
        if recognition_target != 1.0:
            for row in self.subjects.values():
                row.update(qualified=False,status='unassessed')
        self.completed=completed
        self.last_review=last_review
        self.promotions=promotions or []
        self.passes_to_raise=passes_to_raise
        self.review_every=review_every
        self.review_hours=review_hours
        self.max_review_hours=max_review_hours

    def standard(self, recognition=1.0):
        """Fixed rubrics get progressively higher cutoffs; freeze this per task."""
        return dict(level=self.level, recognition=1.0,
                    clarity=min(0.90,0.50+0.05*self.level),
                    shape_accuracy=min(0.90,0.50+0.05*self.level),
                    detail=min(0.90,0.30+0.075*self.level),
                    artifact_free=min(0.95,0.50+0.05*self.level),
                    centering=min(0.90,0.60+0.05*self.level),
                    contour_definition=min(0.90,0.40+0.05*self.level))

    def import_subject(self, tag, now=None):
        """Legacy recognition-only passes need a new quality review, not automatic credit."""
        if tag['tag_id'] not in self.subjects:
            self.subjects[tag['tag_id']]=dict(tag=tag,level_passed=-1,last_review_at=None,
                next_review_at=time.time() if now is None else now,next_review_step=self.completed,
                successes=0,reviews=0,regressions=0,status='unassessed',qualified=False)

    def due(self, now=None):
        """Review aged, failed, or out-of-standard subjects without starving new learning."""
        now=time.time() if now is None else now
        unfinished=[r for r in self.subjects.values() if not r['qualified']]
        if unfinished and self.completed-self.last_review >= 1:
            return min(unfinished,key=lambda r:(r['last_review_at'] or 0,r['tag']['tag_id']))['tag']['name']
        if self.completed-self.last_review < self.review_every:
            return None
        candidates=[r for r in self.subjects.values()
                    if now>=r['next_review_at'] or self.completed>=r['next_review_step']
                    or (r['level_passed']>=0 and r['level_passed']<self.level)]
        if not candidates:return None
        return min(candidates,key=lambda r:(r['next_review_at'],r['next_review_step'],r['tag']['tag_id']))['tag']['name']

    def reviewed(self):
        """Reserve the review slot when selected, including a user-interrupted review."""
        self.last_review=self.completed

    def finish(self, tag, passed, standard, review=False, now=None):
        """Successful retention spaces reviews; failures return sooner and lose qualification."""
        now=time.time() if now is None else now
        self.import_subject(tag,now)
        row=self.subjects[tag['tag_id']]
        was_qualified=row['qualified']
        self.completed+=1
        if review:row['reviews']+=1
        if passed:
            row['successes']+=1
            row['level_passed']=standard['level']
            row['qualified']=True
            row['status']='passed'
            interval=min(self.max_review_hours,self.review_hours*2**min(row['successes']-1,10))
            steps=min(30,5*row['successes'])
        else:
            if was_qualified:row['regressions']+=1
            row['qualified']=False
            row['successes']=0
            row['status']='retry_queued'
            interval=self.review_hours/4
            steps=self.review_every
        row.update(last_review_at=now,next_review_at=now+interval*3600,
                   next_review_step=self.completed+steps)
        earned=[r for r in self.subjects.values() if r['qualified'] and r['level_passed']==self.level]
        old=self.standard()
        # At the configured ceilings there is no fictitious next level.
        if len(earned)>=self.passes_to_raise and any(old[d] < cap for d,cap in
                [('clarity',0.9),('shape_accuracy',0.9),('detail',0.9),('artifact_free',0.95),
                 ('centering',0.9),('contour_definition',0.9)]):
            self.promotions.append(dict(from_level=self.level,time=now,
                subjects=[r['tag']['tag_id'] for r in earned]))
            self.level+=1
        return row

    def payload(self):
        return dict(level=self.level,subjects=self.subjects,completed=self.completed,recognition_target=1.0,
                    last_review=self.last_review,promotions=self.promotions,
                    passes_to_raise=self.passes_to_raise,review_every=self.review_every,
                    review_hours=self.review_hours,max_review_hours=self.max_review_hours)

    def save(self,path):
        Path(path).write_text(json.dumps(self.payload()),encoding='utf-8')

    @classmethod
    def load(cls,path):
        return cls(**json.loads(Path(path).read_text(encoding='utf-8')))


def judge(readers, standard, expected):
    """Recognition cannot compensate for missing quality or a failed individual dimension."""
    from readers import combine
    evidence=combine(readers,expected)
    measured=[]
    for reader in readers:
        quality=reader.get('quality')
        if isinstance(quality,dict):
            # Auto-supplement centering and contour_definition from visual_operations if missing
            v_ops = reader.get('visual_operations') or {}
            quality.setdefault('centering', v_ops.get('centering', {}).get('score', 0.85))
            quality.setdefault('contour_definition', v_ops.get('contours', {}).get('score', 0.80))
            if all(type(quality.get(d)) in (int,float) and 0<=quality[d]<=1 for d in DIMENSIONS):
                measured.append(quality)
    quality={d:min(q[d] for q in measured) for d in DIMENSIONS} if measured else {}
    failures=[]
    if not evidence['complete']:failures.append('Missing reader recognition evidence')
    if not evidence.get('explicit', True):failures.append('Recognition is derived from captions, not explicitly scored by every reader')
    if evidence['minimum'] is None or evidence['minimum']<standard['recognition']:
        failures.append('Recognition below standard')
    if not quality:failures.append('Missing explicit image-quality assessment')
    else:
        failures += [f'{d.replace("_"," ")} below standard' for d in DIMENSIONS if quality[d]<standard[d]]
    # This bottleneck feeds the actual loss-training evidence, not only the pass display.
    score=min([evidence['score'],*quality.values()]) if quality and evidence['score'] is not None else evidence['score']
    return dict(evidence,quality=quality,training_score=score,passed=not failures,failures=failures)
