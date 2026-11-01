import math

try:
    from spot.balance import FluidBalance, best_constant
except ImportError:
    from projects.single_point_of_truth.spot.balance import FluidBalance, best_constant


def test_fluid_balance_weights():
    """Assert that weights return inverse frequency for a balanced positive fraction."""
    cfg = type("Cfg", (), {"balance_tension_gain": 3.0, "balance_tension_ema": 0.02, "balance_spread_scale": 0.05})()
    balance = FluidBalance(cfg)
    
    # With p=0.5, inverse frequency should yield 1.0 for both sides
    w_pos, w_neg = balance.weights(0.5)
    assert w_pos == 1.0
    assert w_neg == 1.0


def test_fluid_balance_weights_edge_cases():
    """Assert that edge cases (near 0 or near 1) fall back to 1:1."""
    cfg = type("Cfg", (), {"balance_tension_gain": 3.0, "balance_tension_ema": 0.02, "balance_spread_scale": 0.05})()
    balance = FluidBalance(cfg)
    
    # Near 0 (1e-6) and near 1 (1-1e-6) should trigger the guard clause
    w_pos, w_neg = balance.weights(1e-6)
    assert w_pos == 1.0
    assert w_neg == 1.0
    
    w_pos, w_neg = balance.weights(1.0 - 1e-6)
    assert w_pos == 1.0
    assert w_neg == 1.0


def test_fluid_balance_anti_collapse():
    """Assert that anti_collapse returns the gain * tension * shortfall."""
    cfg = type("Cfg", (), {"balance_tension_gain": 3.0, "balance_tension_ema": 0.02, "balance_spread_scale": 0.05})()
    balance = FluidBalance(cfg)
    
    # Initial state: tension is 1.0, spread is 0.0
    # Shortfall = scale - spread = 0.05 - 0.0 = 0.05
    # Result = 3.0 * 1.0 * 0.05 = 0.15
    result = balance.anti_collapse(0.0)
    expected = 3.0 * 1.0 * 0.05
    assert result == expected


def test_fluid_balance_observe():
    """Assert that observe updates spread and tension via EMA."""
    cfg = type("Cfg", (), {"balance_tension_gain": 3.0, "balance_tension_ema": 0.02, "balance_spread_scale": 0.05})()
    balance = FluidBalance(cfg)
    
    # Initial state
    assert balance.tension == 1.0
    assert balance.spread == 0.0
    
    # Feed a spread of 0.05
    balance.observe(0.05)
    
    # Spread should update immediately
    assert balance.spread == 0.05
    
    # Tension should move towards target: exp(-0.05/0.05) = exp(-1) ≈ 0.3678
    target = math.exp(-1.0)
    expected_tension = 1.0 + 0.02 * (target - 1.0)
    
    assert abs(balance.tension - expected_tension) < 1e-6


def test_fluid_balance_state():
    """Assert that state returns a dict with rounded values."""
    cfg = type("Cfg", (), {"balance_tension_gain": 3.0, "balance_tension_ema": 0.02, "balance_spread_scale": 0.05})()
    balance = FluidBalance(cfg)
    
    balance.observe(0.05)
    state = balance.state()
    
    assert "balance_tension" in state
    assert "map_spread" in state
    assert "anti_collapse" in state
    
    # Verify types and rounding
    assert isinstance(state["balance_tension"], float)
    assert isinstance(state["map_spread"], float)
    assert isinstance(state["anti_collapse"], float)


def test_best_constant():
    """Assert that best_constant returns 2p - 1 for a given positive fraction."""
    # p=0.5 -> 2*0.5 - 1 = 0.0
    assert best_constant(0.5) == 0.0
    
    # p=0.25 -> 2*0.25 - 1 = -0.5
    assert best_constant(0.25) == -0.5
    
    # p=0.75 -> 2*0.75 - 1 = 0.5
    assert best_constant(0.75) == 0.5
