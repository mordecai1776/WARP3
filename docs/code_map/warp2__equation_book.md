# `warp2/equation_book`

27 files of code (2,075 lines), 5 test files (322 lines). Made by `bench/code_map.py` from each file's own header.

> The equation book: a file's binary as one number, kept as the recipe that makes it.

## Code

### `warp2/equation_book/__init__.py` (37 lines)

THE EQUATION BOOK (claude/equation_book_plan_2026_11_14.md, step 2). A file's binary is taken as ONE NUMBER; the number is written in the base that makes it cheapest (its digits are the file's bits taken w at a time); and what is kept is a RECIPE that makes those digits - rules applied one on another's output, with end transforms - written as binary, plus what is left over. Read back, the recipe gives the same number, so the same file, bit for bit. A plain fallback (no recipe) means nothing is ever kept bigger than the number itself and a few bytes of heading.

- **Used by:** warp2/equation_book/* and its tests (the package).
- **Uses:** nothing.
- **User intention:** 15:34 "store number in equations instead of by compression ... keep a book of the best"; 15:59 "The only things that matter are storage space and time to generate from storage"; 16:16 "transformations after equations ... if that equals out to the number, then it fits"; 17:06 "for storage we should store the file as a binary"; 17:08 "the binary as a number".

### `warp2/equation_book/bits.py` (80 lines)

The small measures everything else counts with: a signed whole number folded to an unsigned one (0, -1, 1, -2 ... as 0, 1, 2, 3 ...) and back; how many bits each unsigned number needs; and whole numbers of any size written seven bits a byte (put / take) - the corpus's varint stops at 63 bits, and a 64-bit digit's setting can need all 64. Whole numbers are int64 and wrap the way two's complement does, so a rule that wraps on the way in wraps back the same way on the way out - exact.

- **Used by:** warp2/equation_book/{packed,written,keep}.py; tests.
- **Uses:** numpy.
- **User intention:** "The only things that matter are storage space and time to generate from storage" - space is counted in bits, by these.

### `warp2/equation_book/digits.py` (72 lines)

A FILE'S BINARY AS ONE NUMBER, WRITTEN IN BASE 2^w. The file's bits, the first byte's highest bit first, are one whole number. Written in base 2^w its digits are the bits taken w at a time, the most significant first (with nought bits in front to fill the first digit). w = 8 gives the file's bytes, w = 16 its bytes in pairs, and so on; any w from 1 to 64 can be asked for. Back: the digits give the number, and the file's length in bytes (kept beside it) says how many leading noughts the file had, so the same bytes come back.

- **Used by:** warp2/equation_book/keep.py; tests.
- **Uses:** numpy.
- **User intention:** "for storage we should store the file as a binary"; 17:08: "the binary as a number".

### `warp2/equation_book/keep.py` (100 lines)

THE DOORS. keep_bytes: a file's binary is taken as one number; the number is written in each natural base 2^w (w = 1, 2, 4 ... 64 bits a digit) and the cheapest chain of rules is found for its digits in each; the base and chain that come out smallest are written as binary - or the file itself, as it is, when nothing is smaller (the plain fallback: never more than the file and a few bytes of heading). keep_values: the same for a list of whole numbers (each a 64-bit digit). Whatever is written is read back and compared before it is given out - if it does not come back the same, it is an error, never a guess. File layout: "EQB" and a version byte; a kind byte (0 the file as it is, 1 a file as one number, 2 a list of numbers); for 0 the length and the bytes; for 1 the length and the width w; then the chain (written.py). Space is what chooses.

- **Used by:** warp2/corpus/levels.py (keep_values / values_back - the corpus's fourth way, BUILD_LOG 1650c); the doors still to be wired: files kept as one number (keep_bytes / bytes_back, for the books of held things); tests.
- **Uses:** warp2/equation_book/{bits,digits,search,written}.py; numpy.
- **User intention:** "for storage we should store the file as a binary"; 17:08: "the binary as a number"; 15:59: "The only things that matter are storage space and time to generate from storage."

### `warp2/equation_book/kept_files.py` (143 lines)

A FILE KEPT BY FUNCTION, UNDER ITS OWN NAME. `write` keeps a file's bytes as the function book's recipe for the one number they are (keep_bytes) and puts that in place of the file; `read` gives the bytes back - unfolding a kept file, or reading a file not kept yet as it is, so every reader works the same before, during and after the files are kept. A file bigger than a CHUNK is not taken as one number: it is cut into chunks, each kept as its own number, written one after another (the numbers side by side make the whole - Andrew 2026-11-15 13:31: "It shouldn't try to do it all in one chunk. At first, it should use smaller chunks"), so no file needs more memory or time than a chunk does, and the chunks can be kept at once by several processes.

- **Used by:** warp2/store/small_kg/{pack,names,build}.py (every file of the small KG), warp2/tags/dehydrated/book.py (the book's pages), warp2/tags/dehydrated/small_bytes.py (a segment's own file).
- **Uses:** warp2/equation_book/keep.py, warp2/util.py (atomic_write_bytes); warp2/pieces_book/one_file.py (back_one - only when a file bears the pieces book's mark).
- **User intention:** "The dehydrated smaller kg should be stored in the functions by compression by function system that we already made." (13:25): "taking the raw binaries of the files ... then turning them into numbers, then storing that number with a function."

### `warp2/equation_book/packed.py` (137 lines)

A LIST OF WHOLE NUMBERS AS BINARY, BIT-PACKED IN BLOCKS. Each number is kept as how far it is above the list's lowest number (the lowest kept once), in blocks of B numbers, each block at the width its widest number needs - so a run of small leftovers takes few bits and a run of noughts takes none. B is whichever power of two makes the whole smallest, worked out before anything is written (size_of), so the search can price a leftover without writing it. Read back exactly. Layout: count; lowest (folded); B; one byte per block (its width); then every number's bits, highest first, end to end, padded to a byte.

- **Used by:** warp2/equation_book/{search,written}.py; tests.
- **Uses:** warp2/equation_book/bits.py (fold, unfold, widths, put, take); numpy.
- **User intention:** "for storage we should store the file as a binary" - the leftover of every recipe is kept this way.

### `warp2/equation_book/rules/__init__.py` (26 lines)

THE EQUATION BOOK'S RULES - each one a way to make a list of digits from smaller parts, one file a family: rule.py       - what every rule is (fit, rebuild, id) and its hints runs.py       - a run from a to b earlier.py    - each digit from the one p places before (minus, or XOR) end.py        - end transforms on that rule's output (negated, masked) book.py       - a book of the distinct digits and the entry at each place mostly.py     - mostly one digit, and the places that differ factor.py     - a shared factor (the shape stretched) order.py      - float order (the same digit written another way) swap.py       - byte swap (a lowest-byte-first value read the right way) signed.py     - signed reading (two's complement) vocabulary.py - every rule by id, and the hints rules are fitted with

- **Used by:** warp2/equation_book/rules/* (the package).
- **Uses:** nothing.
- **User intention:** "We just start with the obvious and lead into the more exotic as we go and keep track of the cheapest to a known point."

### `warp2/equation_book/rules/adjust.py` (59 lines)

ADJUSTMENTS BY PATTERN. A repeating run of amounts (its length a row width found from the digits, or 2 to 8) is taken off the digits; kept are the amounts (the pattern) and what is left. Adjustments by signature - single digits put right - are what the Mostly rule keeps of what is left after.

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/{rule,price}.py; numpy.
- **User intention:** "adjustments that can be done by pattern or by signature"; 16:42: "the adjustments need to be able to happen before and after the shifts" - as a rule of the book it can stand before or after a shift.

### `warp2/equation_book/rules/book.py` (41 lines)

A BOOK OF THE DISTINCT DIGITS. Every distinct digit once, in order (kept as the steps between them), and which entry stands at each place. The places are the part a further rule may make (they often run or repeat).

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/rule.py; numpy.
- **User intention:** "keep a book of the best" - at the smallest scale, a book of the values themselves.

### `warp2/equation_book/rules/division.py` (77 lines)

THE CHAIN OF DIVISION. The digits are those of r divided by b, worked out digit by digit: each step the remainder times the digit base is divided by b, the whole part is the digit and the remainder goes on. Kept are b, the remainder it starts on, the digit width, and what is left (noughts when the digits follow the division all the way).

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/{rule,price}.py; numpy.
- **User intention:** "You store the number in the point in the equation in the long division that leads to the next number ... We are basically following chains of division"; 21:08: the divisor and the remainder are the two numbers.

### `warp2/equation_book/rules/earlier.py` (111 lines)

EACH DIGIT FROM THE ONE p PLACES BEFORE. p = 1 is the digit before (a difference; applied again, any polynomial); p = a row's width is the digit above; p = a block's length is the same place one block before. Two ways to take the earlier digit away: subtract it (Earlier), or XOR it (XorEarlier - arithmetic that is not standard, no carries). The distances p tried are the ones at which the digits repeat most (Hints), each priced exactly; the cheapest is kept. Rebuilt a row of p at a time, every row at once (a running sum, or a running XOR, down the columns).

- **Used by:** warp2/equation_book/rules/{vocabulary,end}.py.
- **Uses:** warp2/equation_book/rules/rule.py, warp2/equation_book/ packed.py (size_of); numpy.
- **User intention:** "use the shape of equations and shift them to where we need them"; 16:11: "We also don't need to be limited to standard numbers or representations or standard laws of mathematics."

### `warp2/equation_book/rules/end.py` (98 lines)

END TRANSFORMS: the earlier-digit rule's OUTPUT is transformed at the end, and then compared with the digit - if it equals the digit it fits, if it comes near the difference is kept. Negated - each digit from MINUS the one p before (a run that flips sign every step costs almost nothing). Masked  - each digit from the one p before XOR a mask, the mask being the commonest XOR between digits p apart (a run that flips the same bits every step costs almost nothing). Both rebuild a row of p at a time with every row at once: an alternating running sum; a running XOR with the mask on every other row.

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/{rule,earlier}.py; numpy.
- **User intention:** "Another thing is transformations after equations. So we can sit there and have equations done and then have them transformed at the end. And if that equals out to the number, then it fits."

### `warp2/equation_book/rules/factor.py` (44 lines)

A SHARED FACTOR. Every digit is the lowest digit plus a common factor times a smaller number (the shape stretched); kept are the lowest, the factor, and the smaller numbers (the part a further rule may make).

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/rule.py; numpy.
- **User intention:** "use the shape of equations and shift them to where we need them" - a stretch is one such shift.

### `warp2/equation_book/rules/insert.py` (93 lines)

INSERTS. Some digits are taken out of the list so the rest can be made by a further rule, and put back in when the list is read. Three kinds: PLACED (the gaps between them and the digits are kept), TRIGGERED (they stand right after every digit of one set value in the rest - only that value and the digits are kept), REPEAT (each is a copy of the digit before it - only the gaps are kept).

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/{rule,price}.py; numpy.
- **User intention:** "is this with the triggered and other kinds of inserts as well"; 00:34: "triggers for repeats to add in data blocks"; 15:17: the function system inserted in the numbers wherever we want through inserts.

### `warp2/equation_book/rules/maths.py` (107 lines)

THE OTHER MATHS BETWEEN BOXES. Each digit is made from the two before it by one operation - their product, the one before times a set number, its square, their difference, the bigger, the smaller - and which operation is used follows a repeating pattern (length 1 to 3). Kept are the pattern, the set number, and what is left (the starters and the adjustments).

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/{rule,price}.py; numpy.
- **User intention:** "it can use any math rules to any combination of the boxes to create the next boxes and can be stored as a signature for it or as a repeating pattern"; 16:20: "test it with all other math operations".

### `warp2/equation_book/rules/mostly.py` (47 lines)

MOSTLY ONE DIGIT. The commonest digit stands everywhere except at a few places; kept are that digit, the gaps between the places that differ, and what stands there (the part a further rule may make).

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/rule.py; numpy.
- **User intention:** "systems were a part of the output is taken and had a equation done to them" - the places that differ are taken out and made on their own.

### `warp2/equation_book/rules/order.py` (59 lines)

FLOAT ORDER - another way of writing the same digit. When a digit is 16, 32 or 64 bits wide it may be a floating-point number; its bits are rewritten as a whole number that keeps the float's order (negative floats flipped below the positive ones), every bit kept. Nothing is gained by this alone - what it opens is that floats near each other become whole numbers near each other, so the earlier-digit rules after it leave small differences. The search prices it by what can follow.

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/rule.py; numpy.
- **User intention:** "We also don't need to be limited to standard numbers or representations".

### `warp2/equation_book/rules/pattern.py` (104 lines)

THE ADD-AND-SUBTRACT PATTERN. Each digit is made from the three digits before it, each of them added, subtracted or left out, and which of those 26 ways is used follows a repeating pattern down the list (its length found from the digits, 1 to 4). Kept are the pattern (the signature) and what is left after it (the part a further rule may make); the first three digits stand in what is left as the starters.

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/rule.py; numpy.
- **User intention:** "the pattern of add and subtract as a signature or repeating pattern was what I said at the start"; 16:07: at least three columns, any combination of them, in a repeating pattern or by signature; 16:59: "lets get all of this going in the warp and include everything".

### `warp2/equation_book/rules/price.py` (47 lines)

QUICK PRICES AND WRAPPING the column rules share: the bits the widest of some digits needs (a quick price for choosing among ways before the search prices the winner exactly), and a whole number brought into the file's 64 bits.

- **Used by:** warp2/equation_book/rules/{shift,adjust,insert,maths,division}.py.
- **Uses:** numpy.
- **User intention:** "lets get all of this going in the warp and include everything"; 17:08: "add in all of it to compression by formula".

### `warp2/equation_book/rules/rule.py` (62 lines)

What every rule of the equation book is: a way to make a list of digits from smaller parts. `fit` takes the digits and gives the rule's settings and its parts (one of which - `follow` - the search may go on to make from a further rule: rules applied one on another's output); `rebuild` takes the settings and the parts and gives the digits back exactly. A rule's id is its one byte in the binary file, so ids never change once given.

- **Used by:** every rule in warp2/equation_book/rules/; warp2/equation_book/ {search,written}.py.
- **Uses:** numpy.
- **User intention:** "we can nest them where several can exist in one and then fold out like a file system"; 16:16 "transformations after equations".

### `warp2/equation_book/rules/runs.py` (70 lines)

A RUN FROM A TO B. Digit i is a + i * step, the step a fraction with a power-of-two bottom (top / 2^k), and what is kept is the run's settings and each digit's difference from the run. The step is found from the digits (least squares); the bottom is whichever of a few powers of two leaves the smallest difference, priced exactly.

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/rule.py, warp2/equation_book/ packed.py (size_of); numpy.
- **User intention:** "the continual results of a linear equation form point a to b with an amount add or subtracted".

### `warp2/equation_book/rules/shift.py` (91 lines)

THE SHIFT. The digits put in another order before anything else is made of them: reversed, one in k first (each lane together), the two halves woven, or sorted with the order kept. It gains nothing alone - what follows it does - so the search prices it by the chain made after it. Every shift is undone exactly from its settings (and, for sorted, the kept order).

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/{rule,price}.py; numpy.
- **User intention:** "the ability to shift one number into another number in any way ... allows for any number that we have to be shifted into one we dont"; 16:31: a shift at the beginning and a shift after; 01:25: advantage shuffles that lead to known ways to make things better.

### `warp2/equation_book/rules/signed.py` (48 lines)

SIGNED READING - the same digit read as a signed whole number (two's complement): a digit whose top bit is set is the digit less 2^w. In the file-as-one-number view every digit is unsigned, so a value and its negative are far apart (900 and 64,636 for 16 bits); read signed they are 900 and -900, and the rules after it (minus the one before, a run) see what they are. Like float order it is a READING: one reading per chain, after any byte swap; it gains nothing alone and is priced by the chain that can follow it.

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/rule.py; numpy.
- **User intention:** "We also don't need to be limited to standard numbers or representations".

### `warp2/equation_book/rules/swap.py` (52 lines)

BYTE SWAP - the same digit with its bytes the other way round. A file's binary is read as one number from its first byte, but most files on Windows and from numpy write each value's lowest byte first; read as one number, every such value's bytes come out reversed and no run or repeat shows. Swapping each 16, 32 or 64-bit digit's bytes back opens the rules that follow (it gains nothing alone, so the search prices it by the whole chain after it). Swapping twice gives the digit back.

- **Used by:** warp2/equation_book/rules/vocabulary.py.
- **Uses:** warp2/equation_book/rules/rule.py; numpy.
- **User intention:** "We also don't need to be limited to standard numbers or representations"; 17:08: "the binary as a number".

### `warp2/equation_book/rules/vocabulary.py` (103 lines)

THE VOCABULARY - every rule the book can use, found by its id (its byte in the binary file), and the hints a search gives the rules: the width of one digit and the distances at which the digits repeat most. Those distances come from the digits themselves (the autocorrelation of the digits and of their steps, each worked out once by FFT): the distance 1, and every peak that stands above a typical distance by more than chance, at least half as far as the strongest, and is not a multiple of a nearer peak - so a row's width or a block's length is found without being told. A new rule joins by being listed here with a new id; ids already given never change.

- **Used by:** warp2/equation_book/{search,written}.py.
- **Uses:** warp2/equation_book/rules/{rule,runs,earlier,end,book,mostly, factor,order,signed,swap,pattern,shift,adjust,insert,maths, division}.py; numpy.
- **User intention:** "We just start with the obvious and lead into the more exotic as we go"; 16:11 "Any alteration".

### `warp2/equation_book/search.py` (71 lines)

THE CHEAPEST CHAIN OF RULES. Every rule is fitted to the digits and priced exactly in the bytes it would be written in (its id, settings, the parts it keeps, and the part a further rule may make, as it stands). The cheapest is taken only when it is smaller than the digits kept plain; then the same is done to the part it leaves to be made, and so on, each rule on the last one's output, for as long as that gains. A rule that only rewrites the digits one for one (float order) is priced by the whole chain that can follow it, since it gains nothing alone. Nothing is set: it ends because every step must leave a smaller part than the one it was given.

- **Used by:** warp2/equation_book/keep.py; tests.
- **Uses:** warp2/equation_book/{packed,written}.py, warp2/equation_book/rules/vocabulary.py; numpy.
- **User intention:** "start with the obvious and lead into the more exotic as we go and keep track of the cheapest to a known point"; 15:59: "The only things that matter are storage space and time to generate from storage."

### `warp2/equation_book/written.py` (96 lines)

A CHAIN OF RULES AS BINARY, AND BACK. Layout: how many steps; then each step - its rule's id (one byte), how many settings and each setting (folded, seven bits a byte), how many parts, which part a further rule makes (+1; 0 for none), and every other part bit-packed (packed.py); then, when the last step leaves a part to be made (or there is no step), that leftover bit-packed. Read back: the leftover is put in its step's place, the step rebuilds its digits, and so on back to the first step - the same digits, exactly. step_size prices a step in exactly the bytes it is written in, so the search compares what will really be kept.

- **Used by:** warp2/equation_book/{keep,search}.py; tests.
- **Uses:** warp2/equation_book/{bits,packed}.py, warp2/equation_book/rules/vocabulary.py (BY_ID); numpy.
- **User intention:** "for storage we should store the file as a binary".

## Tests

- `warp2/equation_book/tests/__init__.py` - The tests of the equation book: every file and every list of numbers comes back bit for bit, a file made by a rule is kept as that rule, and every rule rebuilds exactly what it fitted.
- `warp2/equation_book/tests/test_a_lanes_shift_costs_the_same_for_any_lane_count.py` - The shift's "one in k first" order is the same order as joining each lane at[lane::k] (what every kept file was written with), for small and far lane counts, and making it for a lane count near half the list costs about what it costs for a few lanes (BUILD_LOG 2439: the old loop made a slice per lane, a third of the web picture's minutes).
- `warp2/equation_book/tests/test_each_rule_of_the_equation_book_rebuilds_what_it_fitted.py` - Every rule in the vocabulary, fitted to digits it applies to, rebuilds exactly those digits from its settings and parts - on small values, on values that wrap at the int64 edges, and as a written chain read back.
- `warp2/equation_book/tests/test_the_equation_book_finds_the_rule_a_file_was_made_by.py` - A file made by a rule is kept as that rule: noughts, a run written lowest byte first (byte swap, then a run), repeated text, a run that flips sign every step (an end transform: negated), rows that flip the same bits every time (an end transform: masked), mostly-nought floats.
- `warp2/equation_book/tests/test_the_equation_book_gives_every_file_back_bit_for_bit.py` - Every file comes back the same, bit for bit - empty, one byte, leading nought bytes, random, any digit width; every list of numbers too, the int64 extremes included; and nothing is ever kept bigger than the file and a few bytes of heading.
