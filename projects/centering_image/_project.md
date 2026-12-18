# Project: centering_image

**Path:** projects/centering_image/_project.md

- **What it is for:** Test centering training through image generation using the Eye structure; combine partial reader evidence and derived differences, measure learning, and return reusable components to the Eye. Provide a live GUI showing actual activity.
- **State:** open
- **Areas:** 10 (10 files present, 100%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| Centering training | Train model parameters on its generated attempts and reader evidence toward a declared passing accuracy. | `projects/centering_image/trainer.py` | yes |
| Experiment interface | Give the user a responsive GUI showing real current activity, generated images, reader evidence, measurements, and run history. | `projects/centering_image/gui.py` | yes |
| Image model | Build image generation using the Eye model structure so centering training can be tested. | `projects/centering_image/generator.py` | yes |
| Measured experiments | Run reproducible image centering experiments and compare learning against controls and independent evaluation. | `projects/centering_image/experiment.py` | yes |
| Reader evidence | Collect partial reader observations and derive and combine differences for centering training. | `projects/centering_image/readers.py` | yes |
| action population | Give the action side the same structure as the concept side: a population of action models the master's result passes through, with its own attach-and-refeed loop, and only then the output. Built here against images, where the output is a thing that can be looked at. | `projects/centering_image/action_population.py` | yes |
| concept population | Hold a persistent model for every concept, so that what the data passes through is a population of concepts rather than one network per output role. generator.py today projects a formed subject tag straight into one NetworkPair per RGB pixel channel and uses no population at all. | `projects/centering_image/concept_population.py` | yes |
| concept recurrence | Attach the population's outputs onto the data and pass the enriched data back through the SAME population, carrying each attachment forward, until the population stops firing. The rotation is the mechanism and not an optimisation: nothing reaches the master until it has settled. It exists nowhere yet — not here and not in the Eye — so this is where it gets built first. | `projects/centering_image/concept_recurrence.py` | yes |
| firing rule | Decide, per situation, what counts as firing and what makes a concept stop firing once its output has been attached — measured from what is in front of it rather than read off a constant. Andrew, 2026-09-07: "It should depend on the situation." A fixed pass count, a convergence threshold or an energy budget would each be a hard limit standing in for the judgement, which is the thing this exists to remove. Absence of new contributions is not absence of activation: a stable nonzero output is not silence. Measured against real reader evidence, where a stable output and a silent one can actually be told apart. | `projects/centering_image/firing_rule.py` | yes |
| master handoff | Send the settled result to the master ONCE, after the population has stopped firing. This is where the single handoff gets built and measured before the Eye relies on it. | `projects/centering_image/master_handoff.py` | yes |

This card is written from the store every time it changes, so it cannot say something the store does not.
