# `warp2/numbers`

4 files of code (578 lines), 2 test files (177 lines). Made by `bench/code_map.py` from each file's own header.

> The number book: the least known way to make a number, nested, in the warp's own compression.

## Code

### `warp2/numbers/__init__.py` (21 lines)

THE NUMBER BOOK. One place for "the least it takes to generate a number", kept so that a number already in the book costs a pointer, a number made from numbers in the book costs a few bytes, and the book itself is kept in the warp's own compression.

- **Used by:** warp2/numbers/{form,book,least}.py and their tests; whatever keeps a number by what makes it rather than by its digits.
- **Uses:** nothing.
- **User intention:** "we also need to save the least to generate a number and we need to store that in a nested form that is compressed in its own compression." 2026-11-16 17:47: "first the entire system with the numbers in a book holding each number's shortest known generation." 2026-11-17 00:53: "find that form, save it to the number in the book, then it is a matter of just mining them out."

### `warp2/numbers/book.py` (240 lines)

THE BOOK OF NUMBERS AND THE LEAST IT TAKES TO MAKE EACH. One entry a number: the least form found for it (least.py), one after another, with NOTHING SAYING HOW LONG AN ENTRY IS - every form is read from its own bytes and says where it ends, so forms written one after another are read one after another (as a set of numbers is in ratio_set.py). Measured 2026-11-29 on real numbers of the warp: a length before each entry was a whole byte against numbers that are one to four bytes, which is most of what the book costs on small numbers. THE WAYS ARE A SIGNATURE, NOT A BYTE EACH.

- **Used by:** warp2/numbers/tests/; whatever keeps numbers by what makes them (the compression mine and the creation work next).
- **Uses:** warp2/numbers/{form,least}.py; warp2/equation_book/ kept_files.py (read and write - THE BOOK'S OWN FILE IS KEPT BY THE FUNCTION BOOK, which is the warp's own compression); warp2/tags/dehydrated/varint.py; (stdlib) pathlib.
- **User intention:** "we also need to save the least to generate a number and we need to store that in a nested form that is compressed in its own compression." 2026-11-16 17:47: "the numbers in a book holding each number's shortest known generation." BUILD_LOG 2437.

### `warp2/numbers/form.py` (178 lines)

THE WAYS A NUMBER MAY BE WRITTEN DOWN, AND WHAT EACH COSTS. Every form begins with one byte saying which way it is, so a form read on its own says what it is; everything after that is the way's own parts, each a whole number in as few bytes as it needs. * plain  - the number itself. The floor: no way may be kept that is bigger than this, so the book never makes a number cost more. * book   - a POINTER to a number the book already holds. This is the whole reason for the book: a number met twice is paid for once (Andrew, 2026-11-17 03:36: "a pointer of 30 can point to over a quintillion numbers or known saved things"). * sum, times, power - the number made from numbers THE BOOK ALREADY HOLDS: a + b, a * b + c, a ** b + c. These are the nesting: the parts are pointers, and what they point at is itself a form, so reading a number walks down through the book.

- **Used by:** warp2/numbers/{book,least}.py; warp2/numbers/tests/.
- **Uses:** warp2/tags/dehydrated/varint.py (the warp's own way of writing a whole number in as few bytes as it needs, and of folding one that may be negative); warp2/equation_book/keep.py (a number's own bytes kept as the rules that make them) - brought in only when that way is read or written.
- **User intention:** "we also need to save the least to generate a number and we need to store that in a nested form that is compressed in its own compression." BUILD_LOG 2437.

### `warp2/numbers/least.py` (139 lines)

THE LEAST IT TAKES TO GENERATE A NUMBER. Every way the warp has of saying a number is written out for this number, priced in the bytes it would take, READ BACK TO CHECK IT IS THE VERY SAME NUMBER, and the smallest is the one kept. The number written plainly is always one of them, so the book can never make a number cost more than itself. IT IS A SEARCH, NOT A FORMULA, AND IT IS BOUNDED BY TIME, NOT BY A COUNT. The book is walked from its largest number downwards, because a large part leaves a small one to say, and the walk stops when the seconds it was given are spent. So a cheap caller gets the cheap ways and a mine that has an hour gets the deep ones, from the same code, with no number set anywhere.

- **Used by:** warp2/numbers/book.py (Book.keep); warp2/numbers/tests/.
- **Uses:** warp2/numbers/form.py (the ways a number may be written and what each costs); (stdlib) time.
- **User intention:** "we also need to save the least to generate a number and we need to store that in a nested form that is compressed in its own compression." 2026-11-17 00:53: a form that gives back more than is put in, saved to the number in the book. 2026-11-16 16:29: "what is wasted in making a number and how long it takes do not matter at all." BUILD_LOG 2437.

## Tests

- `warp2/numbers/tests/__init__.py` - 
- `warp2/numbers/tests/test_the_least_way_to_make_a_number_is_kept_in_a_nested_book.py` - THE NUMBER BOOK.
