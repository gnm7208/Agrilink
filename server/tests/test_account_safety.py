"""Password resets, sign-ins that outlive a password, and what search gives away."""

import re
from unittest.mock import patch

import pytest

from extensions import visitor_address

NEW_PASSWORD = "AnotherPass456!@#"


@pytest.fixture
def live(app, monkeypatch):
    """The app as it runs for real: not in development, and with no mail server."""
    monkeypatch.setitem(app.config, "TESTING", False)
    monkeypatch.setitem(app.config, "DEBUG", False)
    return app


def test_live_sign_up_does_not_hand_out_the_verification_link(live, client, sample_user_data):
    data = client.post("/api/auth/register", json=sample_user_data).get_json()
    assert "verification_link" not in data
    assert data["email_verification_required"] is False
    login = client.post("/api/auth/login", json=sample_user_data).get_json()
    assert "email_not_verified" not in login


def test_live_reset_says_so_when_it_cannot_send(live, client, create_user):
    create_user()
    res = client.post("/api/auth/request-password-reset", json={"email": "test@example.com"})
    assert res.status_code == 503


def test_reset_is_emailed_and_ends_other_sign_ins(app, client, create_user, sample_user_data):
    create_user()
    login = {"email": "test@example.com", "password": sample_user_data["password"]}
    other = app.test_client()
    token = other.post("/api/auth/login", json=login).get_json()["token"]
    bearer = {"Authorization": f"Bearer {token}"}
    assert other.get("/api/auth/me").get_json()["authenticated"]

    with patch("routes.auth.send_password_reset_email") as mail:
        client.post("/api/auth/request-password-reset", json={"email": "test@example.com"})
    address, link = mail.call_args[0]
    assert address == "test@example.com"
    reset = re.search(r"/reset-password\?token=(.+)$", link).group(1)
    res = client.post("/api/auth/reset-password", json={"token": reset, "password": NEW_PASSWORD})
    assert res.status_code == 200

    assert not other.get("/api/auth/me").get_json()["authenticated"]
    assert not client.get("/api/auth/me", headers=bearer).get_json()["authenticated"]
    login["password"] = NEW_PASSWORD
    assert client.post("/api/auth/login", json=login).status_code == 200


def test_search_does_not_match_part_of_an_email(auth_client, second_user):
    client, _ = auth_client

    def found(q):
        users = client.get("/api/users/search", query_string={"q": q}).get_json()["users"]
        return [u["username"] for u in users]

    assert found("second@ex") == []
    assert found("Second@Example.com") == ["seconduser"]
    assert found("secondu") == ["seconduser"]
    assert found("%%") == []


def test_limits_count_each_visitor(app, monkeypatch):
    sent = {"CF-Connecting-IP": "41.90.1.2"}
    with app.test_request_context(headers=sent, environ_base={"REMOTE_ADDR": "10.0.0.1"}):
        monkeypatch.delenv("RENDER", raising=False)
        assert visitor_address() == "10.0.0.1"
        monkeypatch.setenv("RENDER", "true")
        assert visitor_address() == "41.90.1.2"
