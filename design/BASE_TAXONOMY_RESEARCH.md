# WARP2/design/BASE_TAXONOMY_RESEARCH.md
# Base taxonomy of what can be in a picture, and a depth map as its own concept
# Written 2026-10-25 (Claude) for Andrew's order. Research only; nothing here is built yet.

## Andrew's words (2026-10-25)
"We need to find the base taxonomy of what can be in images look in to the science of drawing and classification of minerals chemical makeup species and breed and anything else related to the classification of anything visual or the creation of said thing also we need to train a depth map for images as well that should be its own concept and should be a good place to start from in image creation do some research and lets pause the cat image until we can learn enough parts to make it."

## The main finding, in one line
Every field that sorts visual things, from art and vision science to minerals and living things, works from the simple to the complex in the same order:
marks and edges → flat shapes → depth and surfaces → solid forms (parts) → materials → whole things → kinds.
Your "edges and curves to parts" order matches it.

- Marr's theory of vision has three stages, 2-D sketch → 2.5-D sketch (depth and the way each surface faces) → 3-D model. A 2024 study found deep networks build their picture in that same order.
- Biederman's "recognition by components": things are known by a small set of simple solid parts (geons, fewer than 36). They are told apart by edge facts that hold from any angle: curved or straight, parallel or not, where edges meet and stop, and symmetry. The hollows where two parts meet mark where one part ends. With 24 parts, three-part combinations alone give about 306 billion objects. The parts work like letters of an alphabet.

## The layers (each one is a concept family; each is built from the one before)

### 1. Light and colour (from the pixels)
- Value: light to dark. It carries a picture even without colour.
- Colour, Munsell's three measures, spaced by how people actually see:
  - hue: 5 main ones (red, yellow, green, blue, purple) and 5 between them;
  - value: 0 black to 10 white;
  - chroma: how strong the colour is.
- Warm colours seem to come forward; cool colours seem to go back.

### 2. Marks: lines, edges, texture
- Kinds of line:
  - contour: the edge of a thing;
  - implied: the eye completes it;
  - axis: an imagined line through a thing.
- Line direction: straight or curved; upright, flat or slanting.
- Corners and meeting points: where edges meet and stop. These are what tell parts apart.
- Texture: real or drawn. It looks finer as it gets farther away (a depth cue).

### 3. Flat shapes
- A shape is made where a line closes on itself, or by an area of colour, value or texture.
- It has length and width only.
- Symmetry: mirror, radial (around a centre), or none.

### 4. Depth and surfaces (the 2.5-D layer — the depth map lives here)
- Depth cues in one picture:
  - occlusion: what covers is in front;
  - relative size;
  - height in the picture;
  - lines meeting toward a far point (perspective);
  - texture getting finer;
  - shading (bulging or hollow);
  - haze with distance.
- The parts of light on a form:
  - highlight;
  - direct light;
  - halftone;
  - core shadow (the turning edge);
  - reflected light;
  - cast shadow;
  - occlusion shadow (darkest, where the form touches).
- A picture can be split into what a surface is (its own colour, "albedo") and how it is lit (shading). Depth and surface direction come with that split.

### 5. Solid forms (parts)
- Artists build everything from 3 or 4 forms: sphere, box, cylinder and cone. Each can be stretched, tapered, bent or twisted.
- Biederman's parts are the same idea, made exact by the edge facts in the main finding.

### 6. Materials: what a surface is made of (mineral science gives the best words)
Mineralogy sorts by sight, so its terms suit any material:
- Clarity: transparent, translucent, opaque.
- Luster: metallic; glassy, dull/earthy, resinous, waxy, greasy, pearly, silky.
- Habit (how it grows):
  - cubic, octahedral;
  - tabular (flat);
  - acicular (needles);
  - fibrous;
  - dendritic (branching);
  - botryoidal (grape-like bunches).
- Breaking: cleavage (flat planes) or fracture (conchoidal, like glass, or splintery).
- The 7 crystal systems, the shapes crystals take:
  - cubic, tetragonal, orthorhombic;
  - hexagonal, trigonal;
  - monoclinic, triclinic.
- Chemical make-up: the Strunz classes of minerals:
  - elements, sulfides, halides, oxides;
  - carbonates and nitrates, borates, sulfates, phosphates;
  - silicates, organic.
  - Chemistry decides colour and luster (metals look metallic, for example), so the class is a parent of how it looks.

### 7. Whole things and their kinds
- Living things, in ranks:
  - domain, kingdom, phylum, class, order, family, genus, species;
  - below species: subspecies (for example the house cat, Felis silvestris catus), variety, form, cultivar (plants) and breed (animals).
  - A breed differs from its parent kind by small part and texture changes: ear shape, coat length and pattern, face length. So breeds come last, after the parts are known.
- Things not alive: minerals and rocks (as above), water, sky, land.
- Made things: by what they are for, and what they are made of (layer 6).

### 8. Arrangement (how a picture is put together)
- Balance (mirror, uneven, radial).
- Emphasis.
- Proportion: each part's size against the whole.
- Rhythm and movement.
- Unity.

## Making pictures goes in the same order
How artists draw:
1. the big shapes and the layout;
2. the build of each thing from basic forms, set in perspective;
3. light and shadow on those forms;
4. material and texture;
5. detail.

That makes the depth map a good first step for making a picture. It holds the layout and the forms before any colour. The painter can draw depth first, then shading, then colour and material, then detail.

## Depth map as its own concept
- What it is: how far each point of the picture is, near to far. The way each surface faces comes from it.
- Why it is a good start: it is Marr's middle layer. It is what turns edges into parts, and it is the first step in making a picture.
- How to get exact depth to learn from. Depth Anything V2 (2024) found that exact depth from rendered (synthetic) scenes taught better than measured depth from real photos. A large model taught on renders then labelled real photos for smaller models.
  - The warp already renders scenes in Blender (state/visual_learning/blender_random.jsonl: about 2 to 8 seconds a render). Blender can save an exact depth image with each render (its Z pass). That gives our own exact depth to learn from, with no outside model.
  - Real photos: depth for them could come later from what our own depth concept learned on renders, or from an outside depth model used as a teacher. That second way brings in an outside model, so it is Andrew's call.
- As a concept: a tiny PopUp concept pair, like every concept. It reads the edge and shape concepts and feeds the parts concepts and the painter.

## Order to learn in
1. Edges and curves.
2. Corners and meeting points.
3. Flat shapes.
4. Depth (depth map) and surface direction.
5. The parts of light and shadow.
6. The basic forms: sphere, box, cylinder, cone, and how they bend and taper.
7. Materials (luster, clarity, habit).
8. Parts of things: eye, ear, nose, mouth, paw, leg, tail, fur.
9. Whole things.
10. Kinds: species, then breed.

The cat comes back when its parts (8) are learned. Its saved request is kept in state/centering_image/inbox/paused/ with its round-39 progress.

## Sources
- Elements and principles of art: https://faculty.fiu.edu/~harrisk/Notes/Aesthetics/The%20Elements%20and%20Principles%20of%20Art.htm
- Recognition by components (geons): https://en.wikipedia.org/wiki/Recognition-by-components_theory
- Networks build 2-D, 2.5-D, then 3-D, like Marr: https://arxiv.org/abs/2411.16148v1
- Depth Anything V2: https://huggingface.co/papers/2406.09414
- Depth cues: https://pressbooks.cuny.edu/sensationandperception/chapter/oculomotor-and-monocular-depth-cues/
- Light and shadow on a form: https://www.thedrawingsource.com/light-and-form.html
- Building from basic forms: https://proko.com/course-lesson/structure-basics-making-things-look-3d/notes
- Mineral identification by sight: https://saalck.pressbooks.pub/geology-lab-manual/chapter/lab-3-mineral-identification-2/
- Strunz classes: https://webmineral.com/help/StrunzClass.shtml
- Munsell colour: https://en.wikipedia.org/wiki/Munsell_color_system
- Taxonomic ranks: https://www.newworldencyclopedia.org/entry/Taxon
