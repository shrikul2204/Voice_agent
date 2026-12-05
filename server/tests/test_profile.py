import pytest

from agent.knowledge import load_chunks
from agent.profile import load_profile
from backend.db import slot_times


def test_load_clinic_profile():
    p = load_profile("glow_clinic")
    assert p["name"] == "Glow Skin Clinic"
    assert p["slot_minutes"] == 60


def test_missing_business_raises():
    with pytest.raises(FileNotFoundError):
        load_profile("does_not_exist")


def test_kb_loads_from_profile_folder():
    chunks = load_chunks(load_profile("glow_clinic")["kb_dir"])
    assert len(chunks) >= 8


def test_slot_times():
    assert len(slot_times("10:00", "16:00", 60)) == 7
    assert slot_times("09:00", "11:00", 30) == ["09:00", "09:30", "10:00", "10:30", "11:00"]