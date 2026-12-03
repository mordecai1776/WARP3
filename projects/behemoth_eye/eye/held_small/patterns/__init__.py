# WARP3/projects/behemoth_eye/eye/held_small/patterns/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/__init__.py
#  Used by   : python (the package marker).
#  Uses      : nothing.
#  Description:
#    PATTERNS THAT MAKE WHAT IS KEPT SMALLER, AND THE FINDER THAT LOOKS FOR
#    THEM. A pattern is one way a table of values can be kept as smaller
#    tables that give every value back to the bit. The finder tries each
#    pattern on a table, then tries them all again on each pattern's own
#    tables, until a further step gains nothing - the gain ends it; no depth
#    is set. The patterns are a SET that is handed to the finder: the three
#    here are the base to start from, and a pattern found for one kind of
#    thing is added to the set without touching the others.
#      table.py          - a table of values (kept bit for bit) or of whole
#                          numbers, rows by columns;
#      ordered.py        - float values as whole numbers in the same order,
#                          one for one, and back;
#      own_width.py      - whole numbers kept each at the width it needs
#                          (exact; a candidate form, not yet one of the
#                          book's numbered forms);
#      sizes.py          - what a table takes as it is, exactly;
#      found.py          - how a table ended up kept, and the values back;
#      same_parts.py     - pattern: the same part in many places (clusters);
#      grouped_values.py - pattern: a set of grouped bases + differences at
#                          a point of resolution (nodes);
#      lines.py          - the lines parts are laid in so near parts lie
#                          side by side;
#      near_parts.py     - pattern: each part from a near part as its base,
#                          one step deep (clusters);
#      finder.py         - the finder.
#    Nothing here changes a book. It measures and proves; keeping what it
#    finds is the epochs' work (eye/held_small/epochs.py), to follow.
#    Crosses between the levels (his word of 16:20) were measured first,
#    2026-11-13, on the Eye's rows and across families of all three books:
#    the same part is hardly ever in two different tables (under 0.2
#    percent); what IS shared is single values - every layer of a house
#    model draws on one small set of values. So a cross is not yet a
#    pattern here; one set of values for a whole kind is the first to add.
#  User intention (Andrew, 2026-11-13):
#    15:48 "when you run into nonmatching you should find the average bases
#    to a point of resolution and then measure differences form those bases.
#    Then those will have more repeats. Both at the node levels and in
#    clusters then take the averages bases of those to a point of resolution
#    and do it all over again until there is no more gain form the system"
#    15:54 "it should be a set of grouped bases"
#    16:20 "You should also have crosses between all of these levels to add
#    further reductions"
#    16:23 "Also the pattern should go over what is already there as well"
#    16:45 "we are looking for patterns to reduce space the method is just
#    the base we will start with. There should be more we can use but they
#    will probably be individual for most things until we reach a point then
#    we will start to see real gain. At some point we will have looking for
#    them built into the warp."
#    BUILD_LOG 1611c.
# ============================================================================
"""Patterns that make what is kept smaller, and the finder that looks for them."""
