"""Trust gates: public register cannot create admins, and open routes require login."""
import os
import tempfile

os.environ["USE_LOCAL_STORAGE"] = "1"
os.environ["JWT_SECRET_KEY"] = "trust-test-secret-key-not-for-production"
os.environ["ENABLE_DEMO_LOGIN"] = "1"
os.environ["SEED_SAMPLE_DOCS"] = "0"
os.environ["DEMO_PRELOAD"] = "0"

import src.auth as auth
from src.auth import UserManager


def _use_temp_store():
    folder = tempfile.mkdtemp(prefix="trust-")
    auth.USERS_FILE = os.path.join(folder, "users.json")
    auth.PASSWORD_HISTORY_FILE = os.path.join(folder, "password_history.json")
    auth.ensure_data_dir()
    return folder


def test_register_ignores_requested_admin_role():
    _use_temp_store()
    from fastapi.testclient import TestClient
    from src.api import app

    client = TestClient(app)
    response = client.post(
        "/auth/register",
        json={
            "first_name": "Pat",
            "email": "pat.trust@example.com",
            "password": "Correct-Horse-1!",
            "role": "admin",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["role"] == "user"
    stored = UserManager.get_user_by_email("pat.trust@example.com")
    assert stored["role"] == "user"


def test_ask_and_conversations_require_login():
    from fastapi.testclient import TestClient
    from src.api import app

    client = TestClient(app)
    ask = client.post("/ask", json={"query": "What is in the documents?"})
    assert ask.status_code in (401, 403)
    stream = client.post("/ask/stream", json={"query": "What is in the documents?"})
    assert stream.status_code in (401, 403)
    conversations = client.get("/conversations")
    assert conversations.status_code in (401, 403)
    history = client.get("/history")
    assert history.status_code in (401, 403)


def test_password_reset_does_not_return_token():
    _use_temp_store()
    UserManager.create_user(
        email="reset.trust@example.com",
        password="Correct-Horse-1!",
        role="user",
        first_name="Reset",
    )
    from fastapi.testclient import TestClient
    from src.api import app

    client = TestClient(app)
    response = client.post("/auth/password-reset/request", json={"email": "reset.trust@example.com"})
    assert response.status_code == 200
    assert not response.json().get("token")


def test_conversations_are_scoped_to_the_signed_in_user():
    _use_temp_store()
    from fastapi.testclient import TestClient
    from src.api import app
    import src.history as history

    folder = tempfile.mkdtemp(prefix="trust-conv-")
    history.CONVERSATIONS_FILE = os.path.join(folder, "conversations.json")

    client = TestClient(app)
    for email, name in (("one.trust@example.com", "One"), ("two.trust@example.com", "Two")):
        created = client.post(
            "/auth/register",
            json={
                "first_name": name,
                "email": email,
                "password": "Correct-Horse-1!",
                "role": "user",
            },
        )
        assert created.status_code == 200, created.text

    def token_for(email):
        login = client.post("/auth/login", json={"email": email, "password": "Correct-Horse-1!"})
        assert login.status_code == 200, login.text
        return login.json()["access_token"]

    token_one = token_for("one.trust@example.com")
    token_two = token_for("two.trust@example.com")
    created = client.post(
        "/conversations",
        json={"title": "One only"},
        headers={"Authorization": f"Bearer {token_one}"},
    )
    assert created.status_code == 200, created.text
    conversation_id = created.json()["id"]

    listed = client.get("/conversations", headers={"Authorization": f"Bearer {token_two}"})
    assert listed.status_code == 200
    ids = [item["id"] for item in listed.json()["conversations"]]
    assert conversation_id not in ids

    stolen = client.get(
        f"/conversations/{conversation_id}",
        headers={"Authorization": f"Bearer {token_two}"},
    )
    assert stolen.status_code == 404
