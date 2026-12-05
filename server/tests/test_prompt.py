# tests/test_prompt.py
from agent.profile import load_profile
from agent.prompt import build_system_prompt


def test_prompt_contains_business_and_rules():
    prompt = build_system_prompt(load_profile("glow_clinic"))
    assert "Glow Skin Clinic" in prompt
    assert "medical advice" in prompt
    assert "search_knowledge" in prompt
    assert "verify_caller" in prompt