import pytest

@pytest.mark.parametrize("input_str, expected_output", [
    ("test_input", "test_output"),
])
def test_function(input_str, Expected_Output):
    assert artifact.process(input_str) == Expected_Output
