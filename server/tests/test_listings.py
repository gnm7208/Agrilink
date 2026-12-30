"""
Tests for produce listings.

Covers: /api/listings (list, create, update, close, reopen, delete), reporting one,
and account deletion.
"""

from datetime import timedelta

import pytest

from extensions import db
from models import Listing
from utils.timeutils import utcnow

URL = "/api/listings"
MAIZE = {
    "kind": "sell",
    "crop": "Maize",
    "quantity": 20,
    "unit": "90kg bag",
    "price": 3200,
    "location": "Nakuru",
}


@pytest.fixture
def other(app, second_user):
    """A second signed-in person, in a session of their own."""
    client = app.test_client()
    response = client.post(
        "/api/auth/login", json={"email": "second@example.com", "password": "SecurePass123!@#"}
    )
    assert response.status_code == 200
    return client


def _create(client, **change):
    return client.post(URL, json={**MAIZE, **change})


def _open(client, **params):
    return client.get(URL, query_string=params).get_json()["listings"]


def _expire(app, listing_id):
    with app.app_context():
        db.session.get(Listing, listing_id).expires_at = utcnow() - timedelta(days=1)
        db.session.commit()


def test_anyone_can_browse_but_not_post(auth_client, app):
    client, user_id = auth_client
    response = _create(client)
    assert response.status_code == 201
    anonymous = app.test_client()
    assert _create(anonymous).status_code == 401
    [listing] = _open(anonymous)
    assert listing["user_id"] == user_id
    assert (listing["username"], listing["status"]) == ("testuser", "open")
    assert "email" not in listing


def test_filters(auth_client):
    client, _ = auth_client
    _create(client)
    _create(client, kind="buy", crop="Beans", location="Eldoret", price=None)
    assert [row["crop"] for row in _open(client)] == ["Beans", "Maize"]
    assert [row["crop"] for row in _open(client, kind="buy")] == ["Beans"]
    assert [row["crop"] for row in _open(client, crop="mai")] == ["Maize"]
    assert [row["crop"] for row in _open(client, location="eldo")] == ["Beans"]
    # A wildcard is a character to look for, not a pattern.
    assert _open(client, crop="%") == []


@pytest.mark.parametrize(
    ("change", "word"),
    [
        ({"kind": "swap"}, "kind"),
        ({"crop": "  "}, "crop"),
        ({"crop": 7}, "crop"),
        ({"crop": "x" * 61}, "crop"),
        ({"quantity": 0}, "quantity"),
        ({"quantity": True}, "quantity"),
        ({"quantity": "20"}, "quantity"),
        ({"price": -1}, "price"),
        ({"price": float("nan")}, "price"),
        ({"location": None}, "location"),
        ({"image_url": "javascript:alert(1)"}, "image_url"),
    ],
)
def test_bad_listings_are_refused_with_the_reason(auth_client, change, word):
    client, _ = auth_client
    response = _create(client, **change)
    assert response.status_code == 400
    assert word in response.get_json()["error"]


def test_closing_hides_and_reopening_shows(auth_client):
    client, _ = auth_client
    listing_id = _create(client).get_json()["id"]
    assert client.post(f"{URL}/{listing_id}/close").get_json()["status"] == "closed"
    assert _open(client) == []
    assert [row["status"] for row in _open(client, mine=1)] == ["closed"]
    assert client.post(f"{URL}/{listing_id}/reopen").get_json()["status"] == "open"
    assert len(_open(client)) == 1


def test_old_listings_stop_showing_until_renewed(auth_client, app):
    client, _ = auth_client
    listing_id = _create(client).get_json()["id"]
    _expire(app, listing_id)
    assert _open(client) == []
    assert _open(client, mine=1)[0]["status"] == "expired"
    client.post(f"{URL}/{listing_id}/reopen")
    assert len(_open(client)) == 1


def test_editing_keeps_the_kind_and_owner(auth_client):
    client, user_id = auth_client
    listing_id = _create(client).get_json()["id"]
    response = client.put(
        f"{URL}/{listing_id}", json={**MAIZE, "kind": "buy", "user_id": 99, "quantity": 5}
    )
    listing = response.get_json()
    assert (listing["quantity"], listing["kind"], listing["user_id"]) == (5, "sell", user_id)
    assert client.put(f"{URL}/{listing_id}", json={**MAIZE, "unit": ""}).status_code == 400


def test_only_the_owner_can_change_a_listing(auth_client, other):
    client, _ = auth_client
    listing_id = _create(client).get_json()["id"]
    assert other.put(f"{URL}/{listing_id}", json=MAIZE).status_code == 403
    assert other.post(f"{URL}/{listing_id}/close").status_code == 403
    assert other.post(f"{URL}/{listing_id}/reopen").status_code == 403
    assert other.delete(f"{URL}/{listing_id}").status_code == 403
    assert _open(other, mine=1) == []
    assert client.delete(f"{URL}/{listing_id}").status_code == 200
    assert client.delete(f"{URL}/{listing_id}").status_code == 404


def test_mine_needs_a_session(client):
    assert client.get(URL, query_string={"mine": 1}).status_code == 401


def test_there_is_a_limit_on_open_listings(auth_client, app, monkeypatch):
    monkeypatch.setattr("routes.listings.MAX_OPEN_PER_USER", 1)
    client, _ = auth_client
    first = _create(client).get_json()["id"]
    assert "Close one first" in _create(client).get_json()["error"]
    client.post(f"{URL}/{first}/close")
    assert _create(client).status_code == 201


def test_a_listing_can_be_reported(auth_client, other):
    client, _ = auth_client
    listing_id = _create(client).get_json()["id"]
    report = {"target_type": "listing", "target_id": listing_id, "reason": "spam"}
    assert other.post("/api/reports", json=report).status_code == 201
    assert client.post("/api/reports", json=report).status_code == 400


def test_admins_see_what_was_reported_and_can_remove_it(admin_client, other):
    admin, _ = admin_client
    listing_id = _create(other).get_json()["id"]
    admin.post(
        "/api/reports",
        json={"target_type": "listing", "target_id": listing_id, "reason": "spam"},
    )
    [report] = admin.get("/api/admin/reports").get_json()["reports"]
    assert "Maize" in str(report)
    assert (
        admin.delete(f"/api/admin/listings/{listing_id}", json={"reason": "scam"}).status_code
        == 200
    )
    assert _open(admin) == []
    log = admin.get("/api/admin/audit-log").get_json()["entries"]
    assert log[0]["action"] == "delete_listing"


def test_deleting_the_account_removes_its_listings(auth_client, app, sample_user_data):
    client, _ = auth_client
    _create(client)
    response = client.delete("/api/auth/me", json={"password": sample_user_data["password"]})
    assert response.status_code == 200, response.get_json()
    with app.app_context():
        assert Listing.query.count() == 0
