def _payload(email, role=None):
    body = {
        "email": email,
        "full_name": "New Person",
        "password": "a-strong-pass",
    }
    if role is not None:
        body["role"] = role
    return body


def test_register_as_trekker_succeeds(client):
    response = client.post(
        "/api/v1/auth/register", json=_payload("t@example.com", "trekker")
    )
    assert response.status_code == 201
    assert response.json()["role"] == "trekker"


def test_register_as_organizer_succeeds(client):
    response = client.post(
        "/api/v1/auth/register", json=_payload("o@example.com", "organizer")
    )
    assert response.status_code == 201
    assert response.json()["role"] == "organizer"


def test_register_as_admin_is_rejected(client):
    response = client.post(
        "/api/v1/auth/register", json=_payload("a@example.com", "admin")
    )
    assert response.status_code == 422


def test_register_without_role_defaults_to_trekker(client):
    response = client.post(
        "/api/v1/auth/register", json=_payload("d@example.com")
    )
    assert response.status_code == 201
    assert response.json()["role"] == "trekker"
