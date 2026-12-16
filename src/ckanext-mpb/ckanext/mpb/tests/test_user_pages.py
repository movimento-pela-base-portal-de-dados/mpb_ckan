import pytest
from ckan.plugins import toolkit
from ckan.tests import factories, helpers

pytestmark = pytest.mark.usefixtures("clean_db", "with_plugins")


def _get(app, endpoint, token, **kwargs):
    return app.get(toolkit.url_for(endpoint, **kwargs), headers={"Authorization": token}).body


def test_member_sees_users_without_email_or_admin_actions(app):
    other = factories.User()
    member = factories.UserWithToken()

    listing = _get(app, "user.index", member["token"])
    profile = _get(app, "user.read", member["token"], id=other["name"])

    assert other["display_name"] in listing
    assert "Nova conta" not in listing
    for body in (listing, profile):
        assert other["email"] not in body
        assert toolkit.url_for("user.edit", id=other["name"]) not in body
    assert "Último acesso" not in profile


def test_sysadmin_manages_users_from_list_and_profile(app):
    other = factories.User()
    sysadmin = factories.SysadminWithToken()

    listing = _get(app, "user.index", sysadmin["token"])
    profile = _get(app, "user.read", sysadmin["token"], id=other["name"])

    assert "Nova conta" in listing
    for body in (listing, profile):
        assert other["email"] in body
        assert toolkit.url_for("user.edit", id=other["name"]) in body
    assert "Nunca acessou" in profile


@pytest.mark.parametrize(
    ("endpoint", "text"),
    [
        ("user.read", "Você ainda não criou nenhuma pesquisa."),
        ("user.read_organizations", "Você não faz parte de nenhuma organização."),
        ("user.read_groups", "Você não faz parte de nenhum grupo temático."),
    ],
)
def test_empty_tabs_in_portuguese(app, endpoint, text):
    user = factories.UserWithToken()

    assert text in _get(app, endpoint, user["token"], id=user["name"])


@pytest.mark.ckan_config("ckan.auth.public_user_details", False)
def test_anonymous_cannot_see_users(app):
    user = factories.User()

    app.get(toolkit.url_for("user.index"), status=403)
    app.get(toolkit.url_for("user.read", id=user["name"]), status=403)


def test_api_tokens_page_lists_and_deletes(app):
    user = factories.UserWithToken()
    headers = {"Authorization": user["token"]}
    token = factories.APIToken(user=user["name"], name="token da pipeline")
    url = toolkit.url_for("user.api_tokens", id=user["name"])

    body = app.get(url, headers=headers).body
    assert "token da pipeline" in body
    assert token["token"] not in body
    assert 'data-module="confirm-action"' not in body

    jti = next(
        item["id"]
        for item in helpers.call_action("api_token_list", user_id=user["name"])
        if item["name"] == "token da pipeline"
    )
    revoke = toolkit.url_for("user.api_token_revoke", id=user["name"], jti=jti)
    assert revoke in body
    app.post(revoke, headers=headers)

    assert "token da pipeline" not in app.get(url, headers=headers).body


def test_new_token_is_shown_once_in_dialog(app):
    user = factories.UserWithToken()
    headers = {"Authorization": user["token"]}
    url = toolkit.url_for("user.api_tokens", id=user["name"])

    body = app.post(url, data={"name": "carga de pesquisas"}, headers=headers).body

    assert 'id="new-token-dialog"' in body
    assert "alert-success" not in body
    assert 'id="new-token-dialog"' not in app.get(url, headers=headers).body
