def test_login_refresh_logout_and_current_user(client, db_session, admin_user):
    login = client.post(
        "/auth/login",
        json={"email": "ADMIN@example.com", "password": "admin-password"},
    )
    assert login.status_code == 200
    tokens = login.json()
    assert tokens["token_type"] == "bearer"

    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "admin@example.com"
    assert me.json()["roles"] == ["admin"]

    refreshed = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    assert refreshed.json()["refresh_token"] != tokens["refresh_token"]

    # Rotation revokes the old refresh token.
    assert client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401
    assert client.post("/auth/logout", json={"refresh_token": refreshed.json()["refresh_token"]}).status_code == 204
    assert client.post("/auth/refresh", json={"refresh_token": refreshed.json()["refresh_token"]}).status_code == 401


def test_login_rejects_bad_credentials(client, admin_user):
    response = client.post("/auth/login", json={"email": admin_user.email, "password": "not-it"})
    assert response.status_code == 401


def test_current_user_requires_bearer_token(client):
    assert client.get("/auth/me").status_code == 401


def test_browser_session_cookie_restores_and_logout_revokes_it(client, admin_user):
    origin = "https://netbot.test"
    browser = {"X-Netbot-Browser": "1"}
    assert client.get(f"{origin}/auth/session", headers=browser).status_code == 204
    login = client.post(
        f"{origin}/auth/login", headers=browser,
        json={"email": admin_user.email, "password": "admin-password"},
    )
    assert login.status_code == 200
    cookie = login.headers["set-cookie"]
    assert cookie.startswith("__Host-netbot_session=")
    assert all(attribute in cookie for attribute in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"))
    assert "no-store" in login.headers["cache-control"]
    assert client.get(f"{origin}/auth/me").status_code == 401
    assert client.get(f"{origin}/auth/session").status_code == 204
    restored = client.get(f"{origin}/auth/session", headers=browser)
    assert restored.status_code == 200
    assert restored.json() == login.json()
    assert "no-store" in restored.headers["cache-control"]

    response = client.post(
        f"{origin}/auth/logout", json={"refresh_token": restored.json()["refresh_token"]},
    )
    assert response.status_code == 204
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert client.get(f"{origin}/auth/session", headers=browser).status_code == 204
    stale_cookie = {"Cookie": cookie.split(";", 1)[0], **browser}
    assert client.get(f"{origin}/auth/session", headers=stale_cookie).status_code == 401
