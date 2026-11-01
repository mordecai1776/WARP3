from warp2.ask.logic_learning import LogicProver


def test_boolean_sat_solver():
    """
    Assert that the Boolean SAT solver correctly identifies a satisfying assignment
    for a specific Conjunctive Normal Form (CNF) instance.
    """
    result, message, elapsed_ms = LogicProver.prove_boolean_sat()
    
    assert result is True, f"Expected True, got {result}. Message: {message}"
    assert isinstance(elapsed_ms, float), f"Expected float for elapsed_ms, got {type(elapsed_ms)}"
    assert elapsed_ms > 0, f"Expected positive elapsed time, got {elapsed_ms}"
    assert "SAT solver" in message or "satisfiability" in message.lower(), \
        f"Message should mention SAT or satisfiability: {message}"


def test_forward_chaining_inference():
    """
    Assert that the Forward Chaining prover correctly derives intermediate facts
    and the final goal from a set of axioms and rules.
    """
    result, message, elapsed_ms = LogicProver.prove_forward_chaining()
    
    assert result is True, f"Expected True, got {result}. Message: {message}"
    assert isinstance(elapsed_ms, float), f"Expected float for elapsed_ms, got {type(elapsed_ms)}"
    assert "Forward chaining" in message or "inferred" in message.lower(), \
        f"Message should mention Forward chaining or inferred: {message}"


def test_backward_chaining_resolution():
    """
    Assert that the Backward Chaining prover correctly resolves a goal by grounding
    rules against a set of facts, while handling a negative case for a different subject.
    """
    result, message, elapsed_ms = LogicProver.prove_backward_chaining()
    
    assert result is True, f"Expected True, got {result}. Message: {message}"
    assert isinstance(elapsed_ms, float), f"Expected float for elapsed_ms, got {type(elapsed_ms)}"
    assert "Backward chaining" in message or "proved" in message.lower(), \
        f"Message should mention Backward chaining or proved: {message}"
