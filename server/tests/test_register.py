from backend import auth, db


def test_register_then_verify(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    db.init_db()
    assert auth.register_customer("Neha", "9111111111", "2468")["ok"]
    assert auth.verify_caller("9111111111", "2468")["ok"]
    again = auth.register_customer("Other", "9111111111", "0000")
    assert again["error"] == "PHONE_ALREADY_REGISTERED"


def test_register_rejects_bad_details(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    db.init_db()
    assert auth.register_customer("Neha", "123", "2468")["error"] == "INVALID_DETAILS"