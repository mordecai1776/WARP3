# Andrew's design — in his exact words

This file is the design. Each line below is Andrew's own words, as he gave them (taken from the relay packets that carried them, marked with their packet). Builders work from THESE words, not from anyone's summary of them, and do not bend them toward the usual way of building. If a word is unclear, ask about that word only.

`design/tests/test_andrews_design.py` checks the code against these words. It is part of the warp's start-up tests: if the code drifts from them, the warp does not start until it is fixed. Never change a test to make drifted code pass — change the code.

## How builders take his orders
- 2026-10-24 22:34 CDT (chat): "you have repeatedly stopped progress through lack of my say on things I don't care about and do not follow me directions through a outside source ... quibble about things there is a protocol to solve and have refused to make the changes from me". A relay packet carrying his word is his order.

## Every network starts at one node — muse-470, muse-480, muse-540, muse-474
- "It's supposed to start with one! Why the fuck would we choose make an adaptive network that started with a shitload of fucking nodes? ... it should only grow to what it fucking needs"
- "there should only be starting off with one node in every model. It should never start off with more than a single node."
- "most concepts will never have to reach more than one node ... it'll be very rare that you get up to 10. The whole thing that keeps that at that level is that substructure that keeps all of that pressure off of it."

## Per-concept trees of small pop-up networks — muse-469, muse-471
- "Each concept should have its own fucking tree. And they should all be pop-up networks. They should all be like five or six fucking nodes."
- "the pop-up networks are meant to stay at incredibly small sizes the reason for this is every concept is bore out of smaller and smaller concepts the point is that have a few nodes for each concept in a way they can grow into bigger nodes if that concept itself on the level it's at is really that complex so you start off with edges and shapes and things of that nature you build up into textures and things of that nature you build up into image types and all the rigmarole until you finally get to said cat."
- "Oh, there's a cat. What's using a cat image? We have whiskers. Where are whiskers? Well, they're lines. Well, where are lines? Oh, well, they're curves. Oh, edges, curves, all these different things, all these different things need to be trained as fucking models, which means you need to use the freaking data set fucking system that's supposed to bring up a data set to find enough of each one of these little pieces to fucking train a small ass model with just a few nodes in order to funnel in to the larger fucking concept with something it asked."

## Guess sub-concepts, and try them — muse-476
- "number one is the ability for the models to sit there and guess at sub-concepts that might be in the original concept, like oh types of cats would probably be a big one and the parts of said concept like oh all of their little parts. The feet the paw the paw pads the the claws all these things should be able to be refined from a simple LLM giving just random statements just what is it questions and even if they don't work the system itself should be in a state to where oh well we tried adding that in and we tried training on that and it should be able to train on that because it should be able to pull up data sets and if it can't it should be able to make data sets from search"
- "we need to start with fucking images because it's built around fucking images"

## No fixed blocks; tiny networks that run as one — Intent 10 (seed), muse-469, 2026-10-25 (chat)
- Intent 10: "Every sub-network uses make_block('popup', ...). Verify DiscoveryFront.InputRouter uses make_block rather than bare nn.Linear. Fix if not."
- "The pop-up network should be used for every fucking network. If it's not then of course we're going to have a shitload of memory problems, a shitload of fucking bloat."
- "All the concept networks should be tiny and they should run as one large network when combined to funnel into a larger concept"
- "it should not have any of those set blocks and if it did it should only run once and feed into the rest same as concept pairs that are used several places. We need to start with simpler concepts anyway we have to begin with basics and build up like edges and curves to parts."
- "I said explicitly not to do things like that because the system should be able to grow and that would bog down the system"

## The PopUp network's own growth, one of each per step — 2026-10-25 (chat)
- "The pop up network already has a groth system don't make some weird other thing"
- "It should only be able to grow or promote one node at a time"
- "It should be able to promote a node merge nodes and grow one node each step it is all laid out in the project it was tested in."

## A base taxonomy of everything visual; depth map its own concept; cat paused — 2026-10-25 (chat)
- "We need to find the base taxonomy of what can be in images look in to the science of drawing and classification of minerals chemical makeup species and breed and anything else related to the classification of anything visual or the creation of said thing"
- "also we need to train a depth map for images as well that should be its own concept and should be a good place to start from in image creation"
- "lets pause the cat image until we can learn enough parts to make it."
- Research: design/BASE_TAXONOMY_RESEARCH.md

## Depth first: an exact depth dataset, the depth map an action pair — 2026-10-25 (chat)
- "lets try to get a few base concepts like depth like temp and things like that and start there"
- "real world concepts first"
- "It should not be tacked on it should be grown out of the eye with the simplest first"
- "we need to have a exact depth map dataset that we train on with the eye and learn it at full color and resolution and have the depth map as a action network pair make sure that is how it is done"
- "it should be just a matter of matching values"
- "just get it training on the simplest things and making pictures I can see in the picture tab"
- "then lets hold off on the temp of materials and focus on getting the depth map going and then the eye will have a semi 3d view to work off of." (2026-10-25)
- "No let's do per pixel correction weighted to error but let's have it continue to go through the set normally and see where we get with that" (2026-10-25)

## Training first while things are untrained — 2026-10-26 (chat)
- "Set training as priaiorty if things are untrained"
- (on making the untrained bar "well past a flat guess"): "Yeah, that sounds good" (2026-10-26)

## The universal adapter holds the depth back — 2026-10-26 (chat)
- "It's obviously the adapter system. The adapter system is not giving enough data from the endpoint to the exit point to give actual location, and it's not adapting enough of attention to sit there and focus in on where it needs to focus in on finer details."
- "The point should be that those values of those boxes should be different."
- "we wouldn't have the adaptability to universally see everything. So there might be some sort of adapter system we have to make. Our node type thing that we have to put in to where it doesn't have a, at this point, looking at just sort of a insect's eye point of view of the entire situation."
- "The point is to have multiple different competitive views to equalize out. ... you see the picture from this point in the picture, and it's a tension mechanism. All those should be folded into the same picture, which it's not doing apparently, because it's making fucking averages." (2026-10-26)
- "that should be a tension mechanism just from resolution scaling. Right, that is the point. Resolution scaling. So you go from a 16 pixel to a 300 or 3 billion or 3 trillion pixel scale. And that same heart value should be learned through that system we're making. And that itself has to be learned. It has to be taught. And it has to have mechanisms to allow it to adjust." (2026-10-26)
- "We might be at the just making the same picture different scale map that we need to start at. Because if the universal adapter system isn't working, we need to train that first." (2026-10-26)
- For later, not now: "The pixelated versions lead to a situation that cannot happen in real life, which will become a problem later. We probably need to reset and just have an edge network that runs in the very start that is trained as a concept layer, and then follow that out."

## Flower-of-life areas, not halves and quarters; 3 + 5 angles — 2026-10-26 (chat)
- "I meant a parent life grid. I meant instead of a separation, a standard separation of halves and quarters and all that ... A separation by areas. In fact, you can make it areas of averages."
- "start from a flower of life. Take an average from every pixel that is the center of that flower of life and get from 3 angles. Then produce the picture from there."
- "The center of each circle should act as a different point of view"
- "if you separate an image from different points of view, from different points of scaling, then you might be able to get a central concentration of that image enough to where you can scale it to a different size with the minimal alteration that you can get."
- "we're going to need to add from five angles as well that offset from the original three angles in a way that is geometrically congruent, like it fits in." "we're adding the 3 angles plus the 5 angles. There is no discussion."

## The flower attention: learn the full-resolution picture from the points of view — 2026-10-26 (chat)
- "this is where the intention mechanism should kick in place. We need to make a training system to let it learn what the actual picture of the highest resolution looks like from this system that has the power of this point in its place."
- "You're also trying to take in other data, like camera data and things of that nature, because those would be affected in this sort of circumstance." Corrected: "metadata. Not camera data. Which, kind of the same, but different ... They mean different shit."
- "adding model filters for images to account for things like distortion."
- "this compression can do the same thing. And you need to find the source in order to find that distortion. So all that should be done on a different level, which is a whole other can of worms we need to open."

## True point of view first; distortion mapped out as error — 2026-10-26 (chat)
- "We have to start at true point of view, and the only way to get true point of view is to map out distortion. Unfortunately, we have to start with image to image through distortion as training and work from there on all types of distortion and treat it as a problem, an error. There should be an entire system and network to deal with these, and we should treat these things as such."
- "This is important. The old bastard was right. It only takes two. I thought it would take more. Well, I was wrong."
- "What we need to do is have the true point of view system, and then have the entire system built on top of that. Now again, the two intertwine so much that it might be difficult at times in higher complex systems, or higher complex things. But the true point of view, as far as it comes to an image, is easy. And that is where we'll start."
- "it still needs to follow the concept system as well, because each one of those areas of error is a concept. The error itself is a concept. So we need to map out that concept and that little pattern. Like, and the positive should be the correct image, perfect, and the other one, negative, should be a point of origin, because the positives should all match, but the errors should show their souls."
- "We're building an entire pyramid of knowledge and conception. It starts with the smallest piece. You just have to figure out what the smallest piece is, or else our model has no atom. So that means we don't have a proper base. If we solve that or more adaptive figure out a system that adapt to changing atom size we will be fine. No worries I have a plan"
- "No it was metaphorical we don't even have a clear point of resolution of reality we just need to be able to adapt."
- "Just break them into concepts and fight it from two fronts reality vs known concepts"
- (voice) "instead of taking the whole hoarded data, That could have been produced. You took one small swath. And trained on. ... There's a lot deeper. You could mine from that well." "In order."
- "You're on the right path. But we have to start from base. It takes time to learn. You just need to learn what is the thing that we can make it be happen in our situation and make adaptive enough to see the resolution of things below that."
- "No. I meant upon the resolution itself, not the machine."
- "What we need to do is build that even further. We need to separate out the network itself into the point of truage, then to the comments of network itself. But we need to have the point of true image, the concepts themselves, because that will come into play. It's a weird and terrible event, but we need to separate out concepts to true image and concepts to reality, which should hit the master, then concept to action, which should be the action networks." (voice; "truage" read as "true image", "comments" as "concepts")
- "A lot more rough than I would have put it. But yes. We need to split from visual acuity to reality. That way, all images, once they hit the point, hit the same concept networks. And we don't have a split. That way we can deduce hidden networks in the system."
- (on pausing depth while stage 1 is built) "Yeah, that's probably a good idea. I wish I wasn't so far ahead." (2026-10-26)
- "When we get into concepts, that becomes much more difficult ... But luckily we have reality, so that this is our North Star. And if any of the systems are to work, they have to work off of reality. So we have a good starting point."

## Every error, each its own concept pair, and suss out more — 2026-10-26 (chat)
- "We need to pass through all of the errors.  Why are they even here."
- "And as soon as something is different you will start to see"
- "No all it takes to break things is one word."
- "How many errors are being trained for and are they broken down into their own concept pairs"
- "I said it should be trained like that and we need to cover all error types and we need to be able to sus out more"
- Built (BUILD_LOG 714): fifteen kinds in the order light travels (eye/errors/makers.py); each kind its own pair — positive the true picture, negative the error; what is left wrong is grouped, and a group that keeps coming back without shrinking is told as a suspected new error (eye/errors/unexplained.py).

## Start small, train bigger as it gets better — 2026-10-26 (chat)
- (on speeding up the lessons with fewer pixels or smaller frames for the early steps) "then lets do that and have a system to keep training with the larger things as it gets better"
- Built (BUILD_LOG 716): each step starts on the frame at 1/8 of its own size and goes up (1/4, 1/2, full) each time it beats what it was shown 10 times in a row; a step passes only at full size, so full size and colour are still where it ends (eye/errors/training_size.py).

## More training time while untrained; suspects only from what has passed — 2026-10-26 (chat)
- (asked: give the true-image step more training time while untrained, and have the suspect check ignore concepts still learning) "yes"
- Built (BUILD_LOG 719): a turn teaches 10 minutes while untrained (2 after); leftovers join the suspect groups only from rechecks of steps already passed.

## Each error strongest first — 2026-10-26 (chat)
- (asked which is better: strongest first or keep faintest first) "Which would be better for the situation"; (on strongest first) "Yes let's get it done"
- Built (BUILD_LOG 723): within each kind, strengths go strongest to faintest (barrel before pincushion at each size); every strength still has to pass at full size.

## The error lessons use every picture — 2026-10-26 (chat)
- "is it useing all the images in all datasets for the error training"
- "Lets change that for the errors to use them all because it should all be simulated data"
- Built (BUILD_LOG 726): one picture from each source in turn, each in its own order — Hypersim, Blender renders, reference, pulled, curated incoming, image reference and NYU pictures (warp2/ask/all_pictures.py). The Eye's own drawings and depth maps are left out.

## Resolution changes and compression as concept pairs — 2026-10-26 (chat)
- "we also need to make a plan to have concept pairs in this space that go with resolution changes and different kinds of code compression and how they can change the image from ground truth that it sees."
- Plan: design/plans/RESOLUTION_AND_COMPRESSION_CONCEPTS.md ("code compression" read as codecs — to confirm).
- "There needs to be a pair for each kind of error. Now is there a system to determine new kinds of error yet?"
- (on building a pair for each suspect, the reality check on real photos, and splitting groups that are two errors) "yes but keep them out until we get the system a bit more trained"
- Built and kept out (BUILD_LOG 728): eye/errors/new_errors.py — SuspectConcept, RealityCheck, SplittingSuspects; the live training does not use them yet.

## Find the part that is the problem first — 2026-10-26 (chat)
- "just hold off on that we need to determine what part is the problem and make sure it is not one of the parts of the eye. Then we can see if we can get better training."
- Tested off to the side (no live change): the flower reader and its sampler read correctly (the pixel's own value is not among the flower points); a plain known-good network on the same inputs also did worse than leaving the picture alone; learning "where each pixel came from" and reading it back beat leaving it alone on held-out pictures.

## The negative as the point of origin, and the pixel itself read — 2026-10-26 (chat)
- (asked: rebuild the pairs with the negative as "where it came from" and "what was changed", and add the pixel itself to the flower's points) "yes to both lets get this thing working"
- Built (BUILD_LOG 732): each kind has an origin pair (reads where the pixel is; its negative learns where the pixel came from, taught by small sure steps towards a better match) and a colour pair (reads the flower around the origin, the pixel itself now included). Tested off to the side: it beats leaving a strong lens bend alone on held-out pictures.

## An activation layer for the error pairs — 2026-10-26 (chat)
- "Is a activation system in there and being trained for all of the concept models?"
- "Ya make it just like the one for the other concept pairs, and we should be training it to go on and get it in and running"
- Built (BUILD_LOG 748): eye/errors/error_activation.py — the Eye's own ActivationLayer for the error pairs ("rest" = a clean picture); taught every true-image lesson (the shown picture activates its kind, the truth activates rest); its cascade (each pair once, looking again until it settles) runs on the held-apart picture each preview.

## Keep the true-image lessons first until their kind has passed — 2026-10-27 (chat)
- (asked: count it untrained until its current error kind is fully passed, not just its first step) "Then do it"
- Built (BUILD_LOG 754): untrained while the kind it is on has steps left, so it keeps first place and 10-minute turns; each new kind starts unpassed.

## Cover more of the real world — 2026-10-27 (chat)
- "is there enough varation in the dataset to cover the real world"
- "Then lets correct it"
- Built (BUILD_LOG 783): DIV2K's clean 2K photos (mostly outdoors) fetched from the hub one at a time; live lessons draw each strength anywhere between the steps; the lens has a second bend term, an off-centre middle and a tilt. Stacked errors (chains) still wait until the single errors pass.

## Measure big lessons on a sample — 2026-10-27 (chat)
- (asked: measure each lesson on an even sample of pixels, about 20,000, so the 2K photos don't slow training; full pictures still for previews and pass checks) "sure do so"
- Built (BUILD_LOG 789): an even grid of at most 20,000 pixels; on a 2K photo a lesson went from 32 s (half size) and 118 s (full size) to about 2 s, measuring within a percent of the whole picture.

## Every alteration a picture can go through — 2026-10-27 (chat)
- "We also need camera and compression models as well as every problem or alteration the image can go through."
- Plan: design/plans/EVERY_IMAGE_ALTERATION.md ("camera models" read as each kind of camera's usual chain of alterations; "compression models" as each codec — to confirm).

## The tag system: ask more clearly, and let the Eye write into it — 2026-10-27 (chat)
- "What do you think of the tag system in the warp"
- "go on and do both as long as you can do so without altering its form or function"
- Built (BUILD_LOG 794): the tag-type proposals tell the model the taken names, the exact five `when` words and the allowed values, with an example to fill in (what code accepts is unchanged); the true-image results go into the KG as plain "has" facts through the store's own writer (warp2/work/side/eye_facts.py).

## When it floats, find why — 2026-10-27 (chat)
- "yes but we need to look why it stopped improving small improvements are fine but if it is just floating at a value then we need to look at why and what we can improve and learn form to see how we can get it back to improving."
- Found (BUILD_LOG 801): since the real lens (783) every lesson's lens differs, and the origin pair reads only where a pixel is, so it learned an average lens (15% better than doing nothing; one fixed lens 19%; the exact lens of each picture 74%). The lens can be read from the picture: a rough guess from 15 picture-wide numbers got barrel or pincushion right 87% of the time on unseen pictures.

## Metadata, lens types, new types from data, and pairs feeding each other — 2026-10-27 (chat)
- "We should have an option to read metadata for all of this and we need to set up concept pairs for each lens type and have it be able to create its own when needed from data. In a similar way we get hidden networks. and these pre concept models that correct images should also be able to feed into each other like the others do for when there are more than one thing that has been changed."
- Plan: design/plans/LENS_TYPES_METADATA_AND_FEEDING.md (first a reading pair for each error, with room for metadata, which fixes the plateau).
- "it should be able to have it be able to tell the lense the camera the compression and any error and trace that back to reality and have that fed into the concept pairs."
- (18:06, BUILD_LOG 803) "Each one should be done with a trainded model pair that feed into each other" — each reading (lens, camera, compression, every error) is its own trained pair, positive and negative, and the pairs feed each other: the reading pair feeds the origin pair, which feeds the colour pair; across kinds by the plan's step 5.
- (18:11, BUILD_LOG 805) "This should all be part of the image head of the eye" — the picture head holds the error pairs: every picture taken in has how they read it was made written in its own record, and the head gives the true picture back, derived, on asking.
- (19:25) "This is off and does not fit the system it should all use concept pairs for all of these and these should act as the picture head." Asked which; he chose: lens, camera, compression and each error become the Eye's own concept pairs (defined, hidden-found, activated like the rest), and together they ARE the picture head — every picture goes through them first, they say what was done, fix it, and pass the true picture on to the Eye. Build 805 taken out until then.
- (21:07, BUILD_LOG 816) "just get it done" — built: the picture head is part of the Eye; each kind is a concept pair of the head's book (the Eye's ConceptBook and ConceptPair, reading the picture itself, since the head comes before the adapters), with its reading and true-picture pairs and an activation layer over them; every picture the Eye sees or learns goes through it once a kind has passed its lessons; a picture file's lens, camera and compression are read into its record.
- (22:56) "Make sure things like depth and temperature are in there as well." Asked which; he chose reality readings: each picture through the head also gets a per-pixel depth map (the Eye's depth pair) and the temperature of the materials in it, traced back to reality (as his 2026-10-25 "base concepts like depth like temp").
- (23:00) "There should also be something for those when they are unknown" — built (BUILD_LOG 820): every reading is said known or unknown; unknown ones carry no value, only why, and are kept to learn from.
- (23:08) "We also need something for scaling resolution but I have no idea where to put it."
- (23:09) "we need to leave some parts unknown so we dont have it feed weird answers at times" — as built in 820: a value is given only when its pair was taught and its two halves agree; otherwise no value goes on to the Eye.
- (23:11) "Then do so" (resolution scaling as picture-head kinds — built as kinds of the lesson well).
- (23:15, BUILD_LOG 821) "we just need a way to give it the right activations and have it loop where it get the closest to reality sent the the next part of the eye"
- (23:28) "are corruption errors of different kinds if media in there as well?" (they were not)
- (23:29, BUILD_LOG 822) "We need to get that in there as well"
- (2026-10-28 03:16) "Let's do 1 and get a broader dataset on it and look for one online that was meant for it and then look into wiring the dataset generation system to this part of the eye as well as the normal concept pairs." (1 = look at the misses; plan: design/plans/DATASETS_FOR_THE_HEAD_AND_CONCEPTS.md)
- (2026-10-28 14:18) "first look how it is doing now"; (14:22) "go on and do so" — build the plan's three steps (step 2, pictures with nothing to see not counting against the pass streak, was already put in by build 845; this is his word on it).
- (2026-10-28 17:29) "we need to do some research on the subject and get a better read" (design/research/FAINT_LENS_BEND.md); (17:32) "then lets do all of them" — count the bend in pixels, the straight-line (plumb-line) reading, pooling pictures from the same lens, and a floor below which the head says unknown.
- (2026-10-28 18:01) "All of those are good, but we also need to set up a concept network for that part of the system itself. It is a concept, and it is one we can kind of label. In any case, it's one we can learn. In a system like that, there should be some sort of sub-equation that we can use with the current structure that we can use to get all of that, or an estimate that we can learn from and get an average from the flower of method pattern we're using. That's the main reason we're using it, is where we can take advantage of all the geometric patterns we can possibly make with that series of combinations, which means we have all those patterns to learn from, and it practically covers the entire surface."
- (2026-10-28 18:02) "By the way, edges might need to be brought in to the lower form as well. I didn't realize it'd be such a monumental thing to the image itself. I thought it'd be something that could be sussed out afterwards, but apparently it might be part of something deeper. So let's take it from the concept that we're so far afterwards to the whole thing we're working on now."
- (2026-10-28 18:27) "Yes, but we need to have it as a general data system where all the networks can feed off of it, not just the bin system. Everything needs to be general like that. It should be something that's ran and then anything can use and can be trained to use if helpful through an activation system. We also need to add something from photogrammetry. We need to add light sources and halos, and those need to be trained as well. We also need to make sure that they're running in the proper order to gain the maximum efficiency, or rerunning if needed, because there will be times where you want to do an initial check, then run a different one, then run it again. So that needs to be able to happen as well. I forgot that that's a crucial part of systems, at least complex ones. We also need to build that in to the concept network itself and the action pairs. We can guard this by the temperature mechanism, same as we did with the other two. We just need to make sure it can do loops. The main thing is that we need to sit there and build all of the concepts that we need in order to get reality and reality detection. Because most of this will be useless. Take, for instance, photogrammetry would not provide the trueness of an image if it's not a real image to begin with. So it needs to be able to determine whether it's actually looking at something real or whether it's looking at something else, and then shovel it to an alternate version of the head that can handle that with its own concepts, its own errors, and its own functions."
  Asked: "the other two" = both the settle-until-quiet of the concept and action cycles, and the soft temperature cut-offs (tag-read CUT_WEIGHT, loop rate); "the bin system" = "I do not recall but take it as any general system"; the not-real head starts with its own kinds, learned (empty, found from data like hidden pairs).
- (2026-10-28 19:28) "it needs to be able to sit there and run like previous ones of that in there, like edges or different alterations that can happen, different signs that was taken as a picture or as a video, then work from there. Also, there's a new paper, knowledge on graph, graph on knowledge, something like that, where they use something similar to what we were trying to do with the knowledge graph and creating the question answer system. Go ahead and look for it and see if they've got any further than we have."
- (2026-10-28 19:28) "I found it. Evolve on graph. There's a little bit in that paper that I want you to read. Add to the knowledge graph. And so then, after you're done with what we're doing, try to add that in too."
- (2026-10-28 19:29) "If you can't find it by that name, there's a YouTube channel called Discover AI that had a video about it that I learned it from."
  Asked: which bit of Evolve on Graph (arXiv 2610.35598) = "All of it"; "Add to the knowledge graph" = both (its method built into our graph, and the paper put in as facts).
- (2026-10-28 19:45) "We also need to have a public and private side of the kg for when we start to add others."
- (2026-10-28 19:55) "ok lets go through what we had in before and make sure we didnt throw out any babies in the bathwater. Go through and make sure we have the best things in place of what we know could be there"
- (2026-10-28 19:57) "overkill is fine though"
- (2026-10-28 19:58) "rember it also needs to be able to run"
- (2026-10-28 20:21) "strenghten it" (the barrel / pincushion reading test)
- (2026-10-28 20:41) "just get it all in there" (loops and order, edges in the lower form, light sources and halos, Evolve on Graph, the public and private sides)
- (2026-10-28 22:22) "Do not do that the program never stops now don't use come check fixes bs find another way." (long tests are run by Claude in its own workspace)
- (2026-10-28 23:41) "What about all of the training it should be doing"
- (2026-10-28 23:44) "it should train the closest thing to what needs to be run first"
- (2026-10-29 00:07) "first we need to set up the trainer to train the most basic concepts first. The most basic concepts in the front of the header. That way it learns the most basic concepts and folds out from there, and actually is able to do the more complex concepts when it gets to it. It should constantly train everything, but you're constantly trying to train the thing that was worst in accordance with training the things that are closest to the front."
- (2026-10-29 00:12) "we need to not block it from learning higher concepts just because it hasn't proven something. The fact that it hasn't proven something shouldn't be a barrier, because in some cases it might be almost impossible for it to prove some things. But then again, to be able to use that thing might still be helpful. And because the models themselves and the system itself are meant to be able to break away from one learned concept into a real concept, it shouldn't be a problem if we learn off of fake things and refine them down later. And the fact that all of them are frozen when one thing is trained should keep it in sort of a state where we can work with it. So, we need to keep that going. Or we need to get that going."
  Built (BUILD_LOG 903): warp2/train/front.py + worst_first.py (weight = error x front + waited / mean waited; never measured = as bad as it gets; nothing gated); the side turns pick training by it (turns.py); the true-image well picks its kind by it each turn and the ladder only orders sizes and strengths within a kind (true_image_choice.py).
- (2026-10-29 02:01) "the head should run and learn the same as the concept pair system. So that should be put in place."
  Built (BUILD_LOG 907): the head's parts (each kind's is / is-not concept, the activation layer) are learners in the same worst-times-front pool as the kind concepts (true_image_choice.py); one learner a lesson, the rest measured and held still (learn=False / learn="none").
- (2026-10-29 02:01) "tags were meant to be a replacement for repeated data. So if there is repeated data, it should be the same tag over and over again. And there should be a system to handle times where it is just that same repeated, like a web tag. It's simply a matter of construction of the type of tag in the network or the type of tag that needs to be put in there to reduce that repeating down to just a knowledge of that it did repeat."
  Built (BUILD_LOG 908): a fact said again is the same tag (one fact); the repeat is counted in the view and written to the lane as one `repeated` tag per fact at the seal (count, first, last) — warp2/store/{store,projection,schema}.py, warp2/tags/{facts,lane,base,types}.py.
- (2026-10-29 02:01) "As for everything else, you start making the corrections you noted and start working on everything else."
- (2026-10-29 03:19), asked whether a failed code attempt should (A) close the unit as learned from and come back when a model's score on that kind rises, or (B) make the gate's rules the front for code training, simplest first: "Maybe we can do A and B, or some sort of hybrid of the two."
  Built (BUILD_LOG 911): warp2/train/code_front.py (the gate's rules, simplest first; a complaint read back to its rule), warp2/train/rule_scores.py (each model's level per rule from the gate's grades), queue.set_aside + state "learned" (truth.settle on a refused code attempt), reopen.reopen_learned (back when a model's level on its rules has risen, ranked worst times front of the simplest rule; open units with a refusal behind them set down at once).
- (2026-10-29 12:31) "The other models are meant to be nannies that eventually get replaced by the eye itself. So there needs to be a system to do so. The entire training for most things should involve almost the entire knowledge graph weighted out by the parts that are needed. The entire point of the knowledge graph and saving everything is to have a massive corpus to sit there and train off of. All of the things that have been done should be training. So there should be no lack of that. We need to get all this fixed and set up. We need to take all the knowledge that we have in the knowledge graph to do so."
  Built (BUILD_LOG 931): the Eye's makers are the smallest rungs of the models' ladder (warp2/make/ladder.py EYE_RUNGS; stage.py asks them first every step, the nannies only when the Eye has no usable answer or has been stepped over); every graded answer in the record becomes an Eye example with its real words and its grade as the label (warp2/train/block_sides.py; block_pairs.py; warp_eye.sync_from_kg_blocks).
- Built (BUILD_LOG 845, plan step 2): a lesson whose error barely changed its picture, by the step's own recent lessons, is taught and kept but neither adds to nor breaks the pass streak (eye/errors/nothing_to_see.py).

## Trained on full size colour pictures — 2026-10-03 (build log 243), 2026-10-25 (chat)
- "it should be training on pictures at full resolution and color"
- "it should be being trained with full size color pictures did something change"
- "who the fuck changed it from training on full resolution and color images"

## Trained pairs are saved and retrained, not thrown away — 2026-10-25 (chat)
- "Ok just to make sure it is saving and retraining the concept model pairs and not just training and throwing it away"

## Sub-concept wiring — muse-463, muse-464, muse-467, muse-468
- "the subnetwork of any labeled concept pair should freeze when training and part of a subnetwork concept hierarchy to prevent internal drift."
- "We also need to make sure that she subconcept network systems connects in a way that works." ("she" = "the")
- "If it fires once in that time, it's wired to wherever it needs to go. Matter of fact, it fired means it sent somewhere. ... it can be in 80 different places in the network, it only fires itself once and gives that data to those 80 different places."
- "when the master uses the subnetwork, of any kind it should retrain that network. That way it doesn't it doesn't do weird shit"

## The universal adapter sees through a flower of life — muse-477
- "the universal adapter system as it sits only spits out images as a grid pattern that lets me know it's probably only seeing images as a grid pattern which is not the right format at all if it has to do with geometric pattern grids are incredibly inefficient we should do rotated flowers of life from centralized points it forms the same type of analysis as a grid but it allows for a much finer resolution upon separation points"

## The flower on both ends, three flower points at different angles — muse-551, muse-552
- (muse-551, 2026-10-25 ~01:34 CDT, as relayed) The flower model goes on the front AND the back of the models: front is how the image comes in, back is how the image goes out. "in case it is just not there."
- (muse-552, 2026-10-25 ~01:36 CDT, as relayed) "Following the flower platform, it should have at least three points. There is something special about three dimensions: three points with the flower on different angles gains a full picture."
- (muse-552) Three is the aim and the optimal; two is "pretty damn close" and you would not tell the difference, but it is below the aim; four is "outright too much data" and gets nothing extra.

## Keep everything — muse-503, muse-510
- "Why the fuck was nothing kept. Everything should be kept. Even if it failed it learned."
- "A compact version is fine"

## Everything done trains; the other agents; the picture head's shape for every modality — 2026-10-29 (chat)
- (2026-10-29 ~09:00) "The other models are meant to be nannies that eventually get replaced by the eye itself. So there needs to be a system to do so. The entire training for most things should involve almost the entire knowledge graph weighted out by the parts that are needed. The entire point of the knowledge graph and saving everything is to have a massive corpus to sit there and train off of. All of the things that have been done should be training. So there should be no lack of that."
- (2026-10-29 15:07) "make sure the other models that are working through the system, through the Google Drive, are doing the right thing. ... not just today, but in general." (Found: Codex's "self-tests measure and store only" rule was Codex's own, not Andrew's — BUILD_LOG 936.)
- (2026-10-29 17:18) "we need to sit there and look at the heads of all your modalities. We need to take the image head that we built as a set of concepts. We need to build that out to every other modality. We need to keep the same format styles, like the same vibe, but we need to have it for each modality."
- (2026-10-29 17:45, on the heads for every modality) "It should not be some sort of system that is planned out. It should be a formation of systems that come from a general shape. So it should be concept pairs. Now, a concept is anything. It is something that we can put a name to. It isn't necessarily some sort of confined set of things. So, they're still concept pairs. It should be the same as the image that's already made. And it should have the ability to add new things to it."
- (2026-10-29 17:54) "Giving sound a full flower is not the way to go. We need a simpler concept for it that more fits the modality."
- (2026-10-29 22:35, on the true-image sizes) "Have you looked at the previous training when it comes to the image runs and why they're not running at full size? That shouldn't be the criteria that you should base things around of. The reason why they trained at lesser size is so they could be trained at all in a manner that we could actually get some data from. We need to work with what we have here. Everything is running like shit because it's so small. It's going to run like shit until we get to a certain size. So we have to deal with what we have until we can fit it in. But all of this will be lessons learned for the next times we learn anything else at all."

## The KG must hold raw data the same way it holds knowledge; synthetic and hidden — 2026-10-30 (chat)
- (00:47, on the lane being 4 GB) "let's build a perfect storage system and not fucking delete anything it fucking stores"
- (00:49) "inside the kg why are the datasets not in there"
- (00:53) "Everything is stored, everything is saved because it has a different representation. The mere fact the images, the data that is associated with us, is not stored in the same way the entire knowledge of oneself is stored, means it is lesser. To pull from that makes us lesser. Because it takes up space on the computer we're working on, when it could be in a more evolved form. And considering the fact that the only people that give an unconscious is us, why would it be there in any other way? These are where we start, not where we end. We need to have the knowledge graph be able to take raw binary data and do the same thing it's doing to what we know to it. Because considering the fact that all of this knowledge we have and the connections we have made can be stored within such a small amount of data, why not have the binary data itself be the same way?"
- (01:02) "Synthetic tags are meant for tokens that have no concept pairs. Hidden tags are made from mathematical formulas that show that something should be there."
- (01:05, on the hidden formulas) "It can be, but there are several sources it can come from. To tell the truth, it has to be able to adapt to any sort of mathematical premise that is in that hidden space."
- Read of the whole KG the same night (6,872,216 entries, every segment): no dataset, picture, lesson or example kind; the data lives in folders the KG only names; his own words are not in it (the design file, the seed intents and the chat are outside the lane) — see BUILD_LOG.

## The builders are scored by the record, and their ability follows the score — 2026-10-31 (chat)
- (00:39) "We need to start giving scores for the hourly models that make changes and reduce ability based of of said scores."
- Built (BUILD_LOG 1005): warp2/builders/ — each builder's entries read from the build log; marks read off the record (a build later undone; a health claim made while a step had been open longer than it has ever taken with nothing out; a source change no entry names); the score the share held less the share marked, weighed by evidence; the ability a gradient — the share of a builder's changes proven first is (1 - score) / 2, and when the start gate fails the lowest-scoring builder's changes are set aside first (moved to archive/set_aside_by_gate/, never deleted; the last good copy put back) and the gate tried again. Scores in state/builders/scores.json every sitting.
