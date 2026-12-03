# WARP3/projects/adaptive_layers_by_attention/check_status.py
# Pathway   : WARP3/projects/adaptive_layers_by_attention/check_status.py
# Used by   :
# Uses      :
# Description: A status checker that parses analysis data to report coverage, goals, and score distributions.
# User intention: To provide a comprehensive view of the 'all-analysis-v2' state, focusing on model families and score buckets.

import sys
from pathlib import Path
from adaptive_layers.analysis import refresh_analysis_summary, _read_trials, _read_profile, objective_score

root = Path('.')
name = 'all-analysis-v2'

# Load core data structures
profile = _read_profile(root, name)
trials = _read_trials(root, name)
summary = refresh_analysis_summary(root, name)

# Derive completed trials list
completed = [t for t in trials if t.get("status") == "completed"]

# Print high-level status
print("STATUS:", profile.get("status"))
print("TOTAL TRIALS:", len(trials))
print("COMPLETED:", summary.get("completed_trials"))
print("RUNNING:", summary.get("running_trials"))

# Extract coverage and goal progress
cov = summary.get("coverage", {})
goal = summary.get("goal_progress", {})

# Iterate over specific model families
for fam in ("full_block", "pop_up_graph"):
    g = goal.get(fam, {})
    c = round(cov.get(fam, 0) * 100, 1)
    print(f"\n{fam}:")
    print(f"  completed: {g.get('completed',0)} / {g.get('min_completed','?')} goal")
    print(f"  coverage:  {c}% / {round(g.get('min_coverage',0)*100)}% goal")
    print(f"  win_coverage: {round(g.get('win_coverage',0)*100,1)}%")

# Analyze best scores
best = summary.get("best_score", {})
print("\nBEST SCORES:")
print("  full_block:   ", round(best.get("full_block", 0), 4) if best.get("full_block") else "none")
print("  pop_up_graph: ", round(best.get("pop_up_graph", 0), 4) if best.get("pop_up_graph") else "none")

# Prepare score lists for distribution analysis
scores_fb = sorted([objective_score(t, "balanced") for t in completed if t.get("model_family") == "full_block"])
scores_pug = sorted([objective_score(t, "balanced") for t in completed if t.get("model_family") == "pop_up_graph"])

def dist(scores):
    """Intention: Bucket the provided scores into ranges to visualize distribution shape.
    Args:
        scores: A list of numeric scores to bucket.
    Returns:
        A space-separated string of 'range:count' pairs.
    """
    if not scores:
        return "no data"
    buckets = {"<0": 0, "0-0.3": 0, "0.3-0.5": 0, "0.5-0.7": 0, ">0.7": 0}
    for s in scores:
        if s < 0: buckets["<0"] += 1
        elif s < 0.3: buckets["0-0.3"] += 1
        elif s < 0.5: buckets["0.3-0.5"] += 1
        elif s < 0.7: buckets["0.5-0.7"] += 1
        else: buckets[">0.7"] += 1
    return "  ".join(f"{k}:{v}" for k, v in buckets.items() if v)

print("\nSCORE DISTRIBUTION (balanced):")
print("  full_block:   ", dist(scores_fb))
print("  pop_up_graph: ", dist(scores_pug))

# Identify top performers
print("\nTOP 5 FULL_BLOCK:")
fb_sorted = sorted([t for t in completed if t.get("model_family") == "full_block"],
                   key=lambda t: objective_score(t, "balanced"), reverse=True)
for t in fb_sorted[:5]:
    s = objective_score(t, "balanced")
    p = t.get("params", {})
    print(f"  {t.get('trial_code'):16} score={s:.4f}  ep={p.get('epochs','?'):4}  nbs={p.get('node_bank_size','?'):4}  lvl={p.get('max_levels','?')}  ds={p.get('co_datasets','?')}")

print("\nTOP 5 POP_UP_GRAPH:")
pug_sorted = sorted([t for t in completed if t.get("model_family") == "pop_up_graph"],
                    key=lambda t: objective_score(t, "balanced"), reverse=True)
for t in pug_sorted[:5]:
    s = objective_score(t, "balanced")
    p = t.get("params", {})
    print(f"  {t.get('trial_code'):16} score={s:.4f}  ep={p.get('epochs','?'):4}  nbs={p.get('node_bank_size','?'):4}  ds={p.get('co_datasets','?')}")

print("\nLAST 5 TRIALS:")
for t in trials[-5:]:
    s = objective_score(t, "balanced") if t.get("status") == "completed" else None
    p = t.get("params", {})
    score_str = f"{s:.4f}" if s is not None else t.get("status","?")
    print(f"  {t.get('trial_code'):16} score={score_str}")

if __name__ == "__main__":
    sys.path.insert(0, 'src')
