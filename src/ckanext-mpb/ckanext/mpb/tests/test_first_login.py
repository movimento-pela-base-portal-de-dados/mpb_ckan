import datetime

import ckan.model as model
import pytest
from ckan.plugins import toolkit
from ckan.tests import factories
from flask import session
from flask_login import login_user

from ckanext.mpb import first_login

pytestmark = pytest.mark.usefixtures("clean_db", "with_plugins")


def _user(last_active=None):
    user = model.User.get(factories.User()["name"])
    user.last_active = last_active
    return user


def test_first_login_redirects_once_to_profile_edit(app):
    user = _user()
    with app.flask_app.test_request_context():
        login_user(user)
        first_login.mark_first_login(app.flask_app, user=user)

        response = first_login.redirect_first_login()

        assert response.status_code == 302
        assert response.location.endswith(toolkit.url_for("user.edit", id=user.name))
        assert first_login.redirect_first_login() is None


def test_returning_user_is_not_redirected(app):
    user = _user(last_active=datetime.datetime.utcnow())
    with app.flask_app.test_request_context():
        login_user(user)
        first_login.mark_first_login(app.flask_app, user=user)

        assert first_login.SESSION_KEY not in session
        assert first_login.redirect_first_login() is None


def test_login_page_has_no_password_reset_link(app):
    response = app.get(toolkit.url_for("user.login"))

    assert toolkit.url_for("user.request_reset") not in response.body


def test_register_page_uses_portal_form_and_labels(app):
    headers = {"Authorization": factories.SysadminWithToken()["token"]}
    url = toolkit.url_for("user.register")

    body = app.get(url, headers=headers).body

    assert "Nova conta" in body
    assert "Senha provisória" in body
    assert "Criar conta" in body

    data = {
        "name": "maria-silva",
        "email": "maria@example.org",
        "password1": "senha-provisoria",
        "password2": "outra-senha",
        "save": "",
    }
    body = app.post(url, headers=headers, data=data).body

    assert 'data-field-label="Confirmar senha"' in body
    assert "Password1" not in body
    assert model.User.get("maria-silva") is None


def test_user_edit_page_for_own_profile(app):
    user = factories.UserWithToken()
    url = toolkit.url_for("user.edit", id=user["name"])

    body = app.get(url, headers={"Authorization": user["token"]}).body

    assert "Editar meu perfil" in body
    assert "Senha atual" in body
    assert "Sua senha" not in body
    assert "Excluir conta" not in body


def test_sysadmin_needs_own_password_to_edit_another_user(app):
    user = factories.User()
    headers = {"Authorization": factories.SysadminWithToken()["token"]}
    url = toolkit.url_for("user.edit", id=user["name"])

    body = app.get(url, headers=headers).body

    assert f"Editar perfil de {user['display_name']}" in body
    assert "Excluir conta" in body

    data = {
        "name": user["name"],
        "email": "outro@example.org",
        "old_password": "senha-errada",
        "save": "",
    }
    body = app.post(url, headers=headers, data=data).body

    assert 'data-field-label="Sua senha"' in body
    assert model.User.get(user["name"]).email != "outro@example.org"


def test_password_form_keeps_profile_data(app):
    user = factories.UserWithToken(
        password="senha-antiga", fullname="Maria da Silva", about="Pesquisadora"
    )
    url = toolkit.url_for("user.edit", id=user["name"])
    data = {
        "name": user["name"],
        "fullname": "Maria da Silva",
        "email": user["email"],
        "about": "Pesquisadora",
        "image_url": "",
        "old_password": "senha-antiga",
        "password1": "senha-nova-123",
        "password2": "senha-nova-123",
        "save": "password",
    }

    app.post(url, headers={"Authorization": user["token"]}, data=data, follow_redirects=False)

    saved = model.User.get(user["name"])
    assert saved.validate_password("senha-nova-123")
    assert saved.fullname == "Maria da Silva"
    assert saved.about == "Pesquisadora"


@pytest.mark.parametrize(
    ("password", "state"), [("", "active"), ("errada", "active"), ("senha-do-admin", "deleted")]
)
def test_deleting_user_requires_own_password(app, password, state):
    user = factories.User()
    sysadmin = factories.SysadminWithToken(password="senha-do-admin")

    app.post(
        toolkit.url_for("user.delete", id=user["id"]),
        headers={"Authorization": sysadmin["token"]},
        data={"old_password": password},
        follow_redirects=False,
    )

    assert model.User.get(user["id"]).state == state
