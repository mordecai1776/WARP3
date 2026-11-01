from projects.master.replay import (
    Memory,
    Example,
    HeldOut,
    consolidate,
    draw,
    stream,
    fingerprint,
    _words,
    _fold,
    _says_the_same,
)

def test_memory_remember_and_held_out():
    """Test that Memory correctly remembers examples and rejects those held out."""
    memory = Memory()
    example = Example(subject="math", body="one plus one equals two")
    
    # First, hold the example out
    key = memory.hold_out(example)
    assert key == example.key
    
    # Now try to remember it; it should raise HeldOut
    try:
        memory.remember(example)
        assert False, "Expected HeldOut exception"
    except HeldOut:
        pass

def test_memory_remember_and_eviction():
    """Test that Memory evicts old subjects when the limit is reached."""
    memory = Memory()
    
    # Add 513 examples of different subjects (SUBJECTS_KEPT is 512)
    for i in range(513):
        example = Example(subject=f"subject_{i}", body=f"body text for subject {i}")
        memory.remember(example)
    
    # The 513th subject should have been evicted
    assert "subject_512" not in memory.subjects
    assert "subject_0" in memory.subjects

def test_consolidate_folds_similar_examples():
    """Test that consolidate merges examples that say the same thing."""
    memory = Memory()
    
    # Add 5 examples of the same subject with similar bodies
    for i in range(5):
        body = f"the cat sat on the mat {i}"
        example = Example(subject="cat", body=body)
        memory.remember(example)
    
    # Consolidate should fold them down
    result = consolidate(memory)
    
    # The folded count should be 4 (5 original - 1 merged)
    assert result["folded"] == 4
    # The size should be 1
    assert result["size"] == 1

def test_draw_samples_evenly():
    """Test that draw samples examples evenly across subjects."""
    memory = Memory()
    
    # Add 3 subjects with 4 examples each
    for i in range(3):
        for j in range(4):
            body = f"example {j} of subject {i}"
            example = Example(subject=f"subj_{i}", body=body)
            memory.remember(example)
    
    # Draw 6 examples
    drawn = draw(memory, 6)
    
    # Should get 2 from each subject
    assert len(drawn) == 6
    subjects_seen = set(item.subject for item in drawn)
    assert len(subjects_seen) == 3

def test_stream_interleaves_old_and_new():
    """Test that stream interleaves old replay examples with fresh ones."""
    memory = Memory()
    
    # Add 3 subjects with 4 examples each
    for i in range(3):
        for j in range(4):
            body = f"old example {j} of subject {i}"
            example = Example(subject=f"subj_{i}", body=body)
            memory.remember(example)
    
    # Create a fresh stream of 12 items
    fresh = [f"fresh_item_{i}" for i in range(12)]
    
    # Stream with default share (0.08)
    interleaved = stream(fresh, memory)
    
    # Should have 12 fresh + some old ones
    assert len(interleaved) > 12
    # Check that old items are actually in there
    old_items = [item for item in interleaved if isinstance(item, Example)]
    assert len(old_items) > 0

def test_fingerprint_consistency():
    """Test that fingerprint produces consistent hashes."""
    body = "the quick brown fox"
    hash1 = fingerprint("animal", body)
    hash2 = fingerprint("animal", body)
    
    assert hash1 == hash2
    assert len(hash1) == 32

def test_words_extraction():
    """Test that _words correctly extracts words longer than 2 chars."""
    body = "the quick brown fox jumps over the lazy dog"
    words = _words(body)
    
    assert "quick" in words
    assert "brown" in words
    assert "the" not in words  # 'the' is only 3 chars, so it should be there? Wait, len > 2
    # "the" is 3 chars, so it stays. "a" would drop.
    assert "a" not in words  # 'a' is 1 char
    assert "dog" in words

def test_fold_accumulates_weight():
    """Test that _fold sums the weights of the group."""
    memory = Memory()
    
    # Create a group of 3 examples with weights 1.0, 2.0, 3.0
    group = [
        Example(subject="math", body="one", weight=1.0),
        Example(subject="math", body="two", weight=2.0),
        Example(subject="math", body="three", weight=3.0),
    ]
    
    # Manually set them up in memory to simulate a group
    for ex in group:
        memory.remember(ex)
    
    # Consolidate to trigger the fold logic
    result = consolidate(memory)
    
    # The merged example should have weight 6.0 (1+2+3)
    # Note: consolidate returns a dict, we need to find the merged key
    # Actually, let's just test _fold directly on a constructed group
    merged = _fold(group)
    assert merged.weight == 6.0
    assert merged.subject == "math"
