import pytest
from active_projects import get_active_project_info


def test_get_active_project_details():
    # Verify that the function correctly retrieves details for an active project
    info = get_active_projection_info("adaptive_layers")
    assert isinstance(info, dict), "The returned value should be a dictionary"
    assert "name" in info, "Details must include the project's name"
    expected_name = "Adaptive Layers By Attention"
    if isinstance(expected_name, str):
        assert info["name"] == expected_name, f"Incorrect project name {info['name']}"
    else:
        assert False, f"Unexpected type for project name: {type(expected_name)}"
    
    assert len(info.get("description", "")) > 0, "Project description should not be empty"
