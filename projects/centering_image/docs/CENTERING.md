# Centering training: founding definition

**Path:** `WARP2/projects/centering_image/docs/CENTERING.md`

- **Used by:** Model, reader, evidence, training, and experiment implementations in this project.
- **Uses:** Andrew's direct explanation and corrections in the 2026-09-06 conversation.
- **Description:** Preserve the intended training method before choosing an implementation.
- **User intention:** Test centering through image generation using the Eye's structure, then reuse the developed parts in the Eye.

## Andrew's explanation

> It is a type of training that uses the outputs of a model to train to a point of passing.

> The model is blank and it was tasked to make an image. It ties and fails. It trains on it as a negative example. Then this continues until it learns it from the negative.

> In the real world we would have several reader models to tell what it has made and how far off it is. That is fed into the training until the image is made from the adjustment.

> The point is to train on what it thinks is said thing until it can produce said thing that it can recognize said thing and because it is always easier to determine than to create then we can get better from trying to recreate things and at some point things will be what ever we can describe that we can give simple examples of

> When the models give a degree of difference then even if wrong gives a part of a larger field of truth. That when combined with others will lead to an even greater truth. Each part adding to a greater whole

> even if they did not have a measure such things can be derived.

These are the user's statements of the idea to investigate, not experimental findings. Recognition guiding creation is one path; Andrew explicitly states there are several more.

## Implementation requirements derived from that explanation

- Generated outputs are training material, including failed attempts as negative evidence.
- Readers can identify what was produced and supply partial evidence concerning the intended subject. Each reader need not provide a complete or correct account.
- An explicit numerical difference score is optional. Preserve observations from which differences can be derived.
- Combine evidence across readers and attempts while keeping the individual contributions recoverable. A reduction to a single score, if used by an optimizer, must retain the underlying evidence.
- Training changes the model, and subsequent attempts test what those changes accomplish. Merely selecting a lucky image or changing a prompt does not establish model learning.
- Passing requires a declared accuracy criterion. Preserve the trajectory to that point and assess whether the ability carries to fresh requests.

## What this record corrects

Andrew rejected the existing Eye manifest's definition in terms of output/critic disagreement and stable equilibrium. Agreement or equilibrium is not this project's substitute definition or proof criterion. That historical manifest remains in the Eye; this file records the correction explicitly so it cannot be inherited accidentally.

## Choices still to investigate

The precise image representation, evidence derivation, combination rule, parameter update, reader population, and passing accuracy are experimental design choices. None was specified by Andrew in this conversation. Implementations must name those choices and report their effects rather than attribute invented details to him.
