"""Every decision a person makes is kept with who made it, and the owner can export it."""
from app.accounts import required_role
from tests.conftest import HDR
from tests.test_learning import fake_post, local


def test_a_decision_is_kept_with_who_made_it(make_app):
    app = make_app()
    hq = app.extensions["hq"]
    post = fake_post(hq["store"], "Cozy rainy day")
    c = local(app)
    assert c.post(f"/api/posts/{post['id']}/reject", json={}, headers=HDR).status_code == 200
    rows = c.get("/api/audit", headers=HDR).get_json()["audit"]
    assert rows and rows[0]["actor"] == "this computer" and "Reject" in rows[0]["message"] and rows[0]["post_id"] == post["id"]


def test_the_audit_can_be_exported_as_a_file_that_is_safe_in_a_spreadsheet(make_app):
    app = make_app()
    store = app.extensions["hq"]["store"]
    store.log("owner", None, "=HYPERLINK(\"http://x\")", actor="boss@example.com")
    r = local(app).get("/api/audit?format=csv", headers=HDR)
    assert r.mimetype == "text/csv" and "attachment" in r.headers["Content-Disposition"]
    body = r.get_data(as_text=True)
    assert "boss@example.com" in body and "'=HYPERLINK" in body


def test_only_an_owner_may_read_the_audit_behind_the_hub():
    assert required_role("GET", "/api/audit") == "owner"
    assert required_role("GET", "/api/state") == "viewer"
