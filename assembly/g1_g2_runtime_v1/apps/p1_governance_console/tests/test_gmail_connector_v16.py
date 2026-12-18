"""Fail-closed Gmail OAuth lifecycle tests; these never authenticate a real account."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, urlparse
import sys

from fastapi.testclient import TestClient

_APPS_DIR = Path(__file__).resolve().parents[2]
if str(_APPS_DIR) not in sys.path:
    sys.path.insert(0, str(_APPS_DIR))

from p1_governance_console.backend.api import create_app
from p1_governance_console.adapters.gmail_connector_v16 import (
    GMAIL_READONLY_SCOPE,
    REQUESTED_SCOPES,
    build_authorization_url,
    new_pkce_pair,
    new_state,
)


class _LoopbackClient:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            scope["client"] = ("127.0.0.1", 49152)
        await self.app(scope, receive, send)


def _client(tmp_path):
    app = create_app(db_path=tmp_path / "registry.sqlite")
    return TestClient(_LoopbackClient(app), base_url="http://localhost:8413")


def test_google_authorization_request_uses_minimal_readonly_scope_and_form_post():
    state = new_state()
    verifier, challenge = new_pkce_pair()
    query = parse_qs(urlparse(build_authorization_url(
        "lab.apps.googleusercontent.com",
        "http://localhost:8413/api/v16/gmail/oauth/callback",
        state,
        challenge,
    )).query)
    assert query["response_type"] == ["code"]
    assert query["response_mode"] == ["form_post"]
    assert query["state"] == [state]
    assert query["code_challenge_method"] == ["S256"]
    assert query["access_type"] == ["offline"]
    scopes = query["scope"][0].split()
    assert scopes == list(REQUESTED_SCOPES)
    assert GMAIL_READONLY_SCOPE in scopes
    assert not any(scope.endswith(("gmail.modify", "gmail.send")) for scope in scopes)
    assert verifier and challenge


def test_gmail_is_not_connected_or_exposed_as_capability_before_real_consent(tmp_path):
    client = _client(tmp_path)
    connection = client.get("/api/v16/gmail/connection?environment=CLIENT")
    assert connection.status_code == 200
    assert connection.json()["connected"] is False
    assert connection.json()["client_secret_configured"] is False
    assert client.get("/api/v16/gmail/capabilities?environment=CLIENT").json()["capabilities"] == []
    result = client.post("/api/v13/connectors/test-lab", json={"app_id": "APP-GMAIL", "environment": "CLIENT"}).json()
    assert result["ok"] is False
    assert result["real_connection_observed"] is False
    assert result["error"] == "GMAIL_ACCOUNT_NOT_AUTHENTICATED"


def test_gmail_oauth_configuration_requires_google_owned_client_secret(tmp_path):
    client = _client(tmp_path)
    response = client.post("/api/v16/gmail/config", json={
        "environment": "CLIENT",
        "client_id": "founder-owned.apps.googleusercontent.com",
        "client_secret": "",
    })
    assert response.status_code == 422
    assert response.json()["detail"]["reason"] == "GOOGLE_WEB_OAUTH_CLIENT_SECRET_REQUIRED"
    assert client.get("/api/v16/gmail/connection?environment=CLIENT").json()["configured"] is False


def test_gmail_oauth_callback_rejects_non_form_post_and_invalid_state(tmp_path):
    client = _client(tmp_path)
    wrong_content_type = client.post("/api/v16/gmail/oauth/callback?code=secret-value&state=state", content="")
    assert wrong_content_type.status_code == 415
    invalid_state = client.post("/api/v16/gmail/oauth/callback", data={"code": "not-a-real-code", "state": "unknown"})
    assert invalid_state.status_code == 400
    assert "secret-value" not in invalid_state.text
    assert client.get("/api/v16/gmail/capabilities?environment=CLIENT").json()["capabilities"] == []


def test_github_connector_fails_closed_without_a_user_token(tmp_path):
    client = _client(tmp_path)
    status = client.get("/api/v16/github/connection?environment=CLIENT")
    assert status.status_code == 200
    assert status.json()["connected"] is False
    assert status.json()["capabilities"] == []
    invalid = client.post("/api/v16/github/connect", json={"environment": "CLIENT", "token": "short"})
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["reason"] == "GITHUB_FINE_GRAINED_TOKEN_INVALID"
    denied = client.get("/api/v16/github/repositories?environment=CLIENT")
    assert denied.status_code == 409
    assert denied.json()["detail"]["reason"] == "GITHUB_ACCOUNT_NOT_AUTHENTICATED"
    contents = client.get("/api/v16/github/repositories/owner/repo/contents?environment=CLIENT")
    assert contents.status_code == 409
    assert client.post("/api/v13/connectors/test-lab", json={"app_id": "APP-GITHUB", "environment": "CLIENT"}).json()["real_connection_observed"] is False


def test_google_client_secret_is_dpapi_protected_and_never_returned(tmp_path):
    client = _client(tmp_path)
    secret = "p1-lab-client-secret-998877"
    response = client.post("/api/v16/gmail/config", json={
        "environment": "CLIENT",
        "client_id": "lab-client.apps.googleusercontent.com",
        "client_secret": secret,
    })
    assert response.status_code == 200
    assert secret not in response.text
    assert "client_secret" not in response.json()
    assert response.json()["client_secret_configured"] is True
    assert response.json()["environment"] == "CLIENT"
    vault = (tmp_path / "secrets_vault.json").read_text(encoding="utf-8")
    assert secret not in vault
    assert "ciphertext" in vault
    assert client.get("/api/v16/gmail/connection?environment=CLIENT").json()["connected"] is False
    catalog = client.get("/api/v13/connectors/catalog?environment=CLIENT").json()
    gmail = next(app for app in catalog["apps"] if app["app_id"] == "APP-GMAIL")
    assert gmail["readiness_state"] == "USER_CONSENT_REQUIRED"


def test_gmail_configuration_isolated_by_selected_environment_and_catalog_status(tmp_path):
    client = _client(tmp_path)
    saved = client.post("/api/v16/gmail/config", json={
        "environment": "FOUNDER",
        "client_id": "founder-lab.apps.googleusercontent.com",
        "client_secret": "founder-synthetic-secret-0987654321",
    })
    assert saved.status_code == 200
    assert saved.json()["environment"] == "FOUNDER"
    assert client.get("/api/v16/gmail/connection?environment=CLIENT").json()["configured"] is False
    founder = client.get("/api/v16/gmail/connection?environment=FOUNDER").json()
    assert founder["configured"] is True and founder["client_secret_configured"] is True
    assert founder["connected"] is False
    catalog = client.get("/api/v13/connectors/catalog?environment=FOUNDER").json()
    gmail = next(app for app in catalog["apps"] if app["app_id"] == "APP-GMAIL")
    assert gmail["readiness_state"] == "USER_CONSENT_REQUIRED"
    client_catalog = client.get("/api/v13/connectors/catalog?environment=CLIENT").json()
    github = next(app for app in client_catalog["apps"] if app["app_id"] == "APP-GITHUB")
    assert github["readiness_state"] == "TOKEN_CONFIGURATION_REQUIRED"


def test_github_repo_associations_cannot_cross_client_and_founder_projects(tmp_path):
    client = _client(tmp_path)
    client_project = client.post("/api/v16/projects", json={"environment": "CLIENT", "name": "Client P1", "objective": "Read-only repository review"})
    assert client_project.status_code == 200
    project_id = client_project.json()["project"]["project_id"]
    assert client_project.json()["project"]["environment"] == "CLIENT"
    founder_projects = client.get("/api/v16/projects?environment=FOUNDER").json()["projects"]
    assert project_id not in {project["project_id"] for project in founder_projects}
    forbidden = client.post("/api/v16/projects", json={"environment": "FOUNDER", "name": "Wrong scope"})
    assert forbidden.status_code == 403
    founder_project_id = founder_projects[0]["project_id"]
    cross_scope_link = client.post("/api/v16/github/associate", json={
        "environment": "CLIENT", "project_id": founder_project_id, "owner": "octocat", "repo": "Hello-World",
    })
    assert cross_scope_link.status_code == 404
    traversal = client.get("/api/v16/github/repositories/owner/repo/contents?environment=CLIENT&path=../secret")
    assert traversal.status_code == 422


def test_oauth_client_configuration_persists_across_restart_without_authentication(tmp_path):
    db_path = tmp_path / "restart-registry.sqlite"
    first = TestClient(_LoopbackClient(create_app(db_path=db_path)), base_url="http://localhost:8413")
    secret = "p1-restart-lab-client-secret-42"
    saved = first.post("/api/v16/gmail/config", json={
        "environment": "CLIENT", "client_id": "restart-lab.apps.googleusercontent.com", "client_secret": secret,
    })
    assert saved.status_code == 200
    second = TestClient(_LoopbackClient(create_app(db_path=db_path)), base_url="http://localhost:8413")
    restored = second.get("/api/v16/gmail/connection?environment=CLIENT").json()
    assert restored["configured"] is True
    assert restored["client_secret_configured"] is True
    assert restored["connected"] is False
    assert second.get("/api/v16/gmail/connection?environment=FOUNDER").json()["configured"] is False
    assert secret not in (tmp_path / "secrets_vault.json").read_text(encoding="utf-8")


def test_gmail_configuration_returns_safe_dpapi_failure_reason(tmp_path, monkeypatch):
    import p1_governance_console.backend.api as api_module

    def fail_store(*args, **kwargs):
        raise RuntimeError("OS_SECRET_STORE_OPERATION_FAILED")

    monkeypatch.setattr(api_module, "put_secret", fail_store)
    client = _client(tmp_path)
    response = client.post("/api/v16/gmail/config", json={
        "environment": "CLIENT",
        "client_id": "lab.apps.googleusercontent.com",
        "client_secret": "synthetic-secret-for-dpapi-error",
    })
    assert response.status_code == 503
    assert response.json()["detail"]["reason"] == "OS_SECRET_STORE_OPERATION_FAILED"
    assert "synthetic-secret" not in response.text
    assert client.get("/api/v16/gmail/connection?environment=CLIENT").json()["configured"] is False


def test_gmail_body_helpers_self_sent_check_and_text_extraction():
    import base64
    from p1_governance_console.adapters import gmail_connector_v16 as g

    me = "moi@example.test"
    assert g.is_self_sent({"from": "Moi <moi@example.test>", "to": "moi@example.test"}, me)
    assert not g.is_self_sent({"from": "moi@example.test", "to": "moi@example.test, autre@example.test"}, me)
    assert not g.is_self_sent({"from": "autre@example.test", "to": "moi@example.test"}, me)
    assert not g.is_self_sent({"from": "moi@example.test", "to": "moi@example.test", "cc": "x@example.test"}, me)
    assert not g.is_self_sent({"from": "moi@example.test", "to": ""}, me) and not g.is_self_sent({"from": "a@b.c", "to": "a@b.c"}, "")

    enc = lambda t: base64.urlsafe_b64encode(t.encode()).decode().rstrip("=")
    multipart = {"mimeType": "multipart/alternative", "parts": [
        {"mimeType": "text/plain", "body": {"data": enc("Bonjour\naccent é")}},
        {"mimeType": "text/html", "body": {"data": enc("<p>HTML ignoré</p>")}},
        {"mimeType": "application/pdf", "filename": "secret.pdf", "body": {"data": enc("PIÈCE JOINTE")}}]}
    assert g.extract_text_body(multipart) == "Bonjour\naccent é"
    html_only = {"mimeType": "text/html", "body": {"data": enc("<style>x{}</style><p>Un &amp; deux</p><br>trois")}}
    out = g.extract_text_body(html_only)
    assert "Un & deux" in out and "trois" in out and "x{}" not in out


def test_gmail_body_route_is_founder_only_and_requires_connection(tmp_path):
    from fastapi.testclient import TestClient
    from p1_governance_console.backend.api import create_app

    class _L:
        def __init__(self, app):
            self.app = app

        async def __call__(self, scope, receive, send):
            if scope["type"] == "http":
                scope["client"] = ("127.0.0.1", 49152)
            await self.app(scope, receive, send)

    c = TestClient(_L(create_app(db_path=tmp_path / "registry.sqlite")), base_url="http://localhost:8413")
    assert c.get("/api/v16/gmail/messages/abc123/text", params={"environment": "CLIENT"}).status_code == 403
    assert c.get("/api/v16/gmail/messages/../text", params={"environment": "FOUNDER"}).status_code in (404, 422)
    assert c.get("/api/v16/gmail/messages/abc123/text", params={"environment": "FOUNDER"}).status_code in (401, 409, 423, 503)  # non connecté


def test_github_branches_and_tree_read_only_helpers(monkeypatch):
    from p1_governance_console.adapters import github_connector_v16 as gh

    calls = []

    def fake_get(token, resource, params=None):
        calls.append((resource, params))
        if resource.endswith("/branches"):
            return [{"name": "main"}, {"name": "travail"}]
        if resource.endswith("/commits"):
            return [{"commit": {"committer": {"date": "2026-12-01T00:00:00Z" if params["sha"] == "main" else "2026-12-17T00:00:00Z"}}}]
        if "/compare/" in resource:
            return {"ahead_by": 12, "behind_by": 3}
        if "/git/trees/" in resource:
            return {"tree": [{"type": "blob", "path": "a.py", "size": 10}, {"type": "tree", "path": "d"}, {"type": "blob", "path": "d/b.md", "size": 5}], "truncated": False}
        return {"default_branch": "main"}

    monkeypatch.setattr(gh, "github_get", fake_get)
    res = gh.list_branches("x" * 30, "o", "r")
    assert [b["name"] for b in res["branches"]] == ["travail", "main"]  # la plus récente d'abord
    work = res["branches"][0]
    assert work["ahead_of_default"] == 12 and work["behind_default"] == 3 and not work["is_default"] and res["branches"][1]["is_default"]
    tree = gh.repository_tree("x" * 30, "o", "r", "travail")
    assert tree["file_count"] == 2 and tree["total_bytes"] == 15 and tree["truncated"] is False
    for bad in ("../x", "/abs", "a b", "", "x" * 201):
        assert not gh.valid_ref(bad), bad
    assert all(c[0].startswith("/repos/") for c in calls)  # uniquement des lectures de dépôt
