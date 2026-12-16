"""
Tests for plugin.py.

Tests are written using the pytest library (https://docs.pytest.org), and you
should read the testing guidelines in the CKAN docs:
https://docs.ckan.org/en/2.9/contributing/testing.html

To write tests for your extension you should install the pytest-ckan package:

    pip install pytest-ckan

This will allow you to use CKAN specific fixtures on your tests.

For instance, if your test involves database access you can use `clean_db` to
reset the database:

    import pytest

    from ckan.tests import factories

    @pytest.mark.usefixtures("clean_db")
    def test_some_action():

        dataset = factories.Dataset()

        # ...

For functional tests that involve requests to the application, you can use the
`app` fixture:

    from ckan.plugins import toolkit

    def test_some_endpoint(app):

        url = toolkit.url_for('myblueprint.some_endpoint')

        response = app.get(url)

        assert response.status_code == 200


To temporary patch the CKAN configuration for the duration of a test you can use:

    import pytest

    @pytest.mark.ckan_config("ckanext.myext.some_key", "some_value")
    def test_some_action():
        pass
"""

import re
from pathlib import Path

import pytest
from ckan.plugins import plugin_loaded
from ckan.tests import factories, helpers

import ckanext.mpb.plugin as plugin
from ckanext.mpb import constants, theme
from ckanext.mpb.tests.test_schema import SCHEMA_OPTION, _pesquisa


@pytest.mark.ckan_config("ckan.plugins", "mpb")
@pytest.mark.usefixtures("with_plugins")
def test_plugin():
    assert plugin_loaded("mpb")


def test_plugin_registers_theme_resources(monkeypatch):
    calls = []

    monkeypatch.setattr(
        plugin.toolkit,
        "add_template_directory",
        lambda config, directory: calls.append(("templates", config, directory)),
    )
    monkeypatch.setattr(
        plugin.toolkit,
        "add_public_directory",
        lambda config, directory: calls.append(("public", config, directory)),
    )
    monkeypatch.setattr(
        plugin.toolkit,
        "add_resource",
        lambda directory, name: calls.append(("resource", directory, name)),
    )
    monkeypatch.setattr(
        plugin.theme,
        "register_core_theme",
        lambda: calls.append(("theme",)),
    )

    config = {}
    plugin.MpbPlugin().update_config(config)

    assert calls == [
        ("templates", config, "templates"),
        ("public", config, "public"),
        ("resource", "assets", "mpb"),
        ("theme",),
    ]


@pytest.mark.ckan_config("ckan.plugins", "mpb")
@pytest.mark.usefixtures("with_plugins")
def test_home_page_uses_portal_assets_and_texts(app):
    body = app.get("/").body

    assert "ckanext-mpb/" in body and "-mpb.css" in body
    assert 'href="/custom.css"' not in body
    assert 'placeholder="Ex.: matrículas no ensino médio"' in body


def test_portal_defaults_replace_ckan_defaults():
    config = {
        "ckan.site_title": "CKAN",
        "ckan.site_logo": "/base/images/ckan-logo.png",
    }

    plugin.apply_portal_defaults(config)

    assert config == constants.PORTAL_DEFAULTS


def test_portal_defaults_fill_missing_options():
    config = {}

    plugin.apply_portal_defaults(config)

    assert config == constants.PORTAL_DEFAULTS


def test_portal_defaults_keep_configured_values():
    configured = {
        "ckan.site_title": "Portal de Homologação",
        "ckan.site_logo": "/logo-mpb.svg",
        "ckan.site_description": "Descrição de homologação",
        "ckan.site_about": "Sobre o portal de homologação",
        "licenses_group_url": "file:///etc/ckan/licenses.json",
    }
    config = dict(configured)

    plugin.apply_portal_defaults(config)

    assert config == configured


@pytest.mark.ckan_config("ckan.plugins", "mpb")
@pytest.mark.usefixtures("with_plugins")
def test_css_fonts_are_served_locally(app):
    css = (Path(plugin.__file__).parent / "assets" / "css" / "typography.css").read_text()
    fonts = re.findall(r'url\("(/fonts/[^"]+\.woff2)"\)', css)

    assert {"Source Serif Pro", "Open Sans"} <= set(re.findall(r'font-family: "([^"]+)"', css))
    assert fonts
    for font in fonts:
        assert app.get(font).status_code == 200


def test_core_rem_values_follow_10px_root():
    css = ".a{font-size:.875rem;padding:0.5rem 1rem;width:calc(1.375rem + 1.5vw)}.x2rem{}"

    assert theme.scale_rem(css) == (
        ".a{font-size:1.4rem;padding:0.8rem 1.6rem;width:calc(2.2rem + 1.5vw)}.x2rem{}"
    )


def test_core_theme_is_scaled(app):
    body = app.get("/").get_data(as_text=True)
    href = re.search(r'href="(/webassets/base/[^"]*main\.css)"', body).group(1)

    assert "--bs-body-font-size: 1.4rem" in app.get(href).get_data(as_text=True)


@pytest.mark.ckan_config("ckan.plugins", "mpb scheming_datasets activity")
@pytest.mark.ckan_config("scheming.dataset_schemas", SCHEMA_OPTION)
@pytest.mark.usefixtures("with_plugins")
@pytest.mark.parametrize(
    "path,target",
    [
        ("/dataset/", "/pesquisas/"),
        ("/dataset/?q=bncc&ano=2024", "/pesquisas/?q=bncc&ano=2024"),
        ("/dataset/minha-pesquisa", "/pesquisa/minha-pesquisa"),
        ("/dataset/activity/minha-pesquisa", "/pesquisa/activity/minha-pesquisa"),
    ],
)
def test_dataset_pages_redirect_to_pesquisa_pages(app, path, target):
    response = app.get(path, follow_redirects=False)

    assert response.status_code == 302
    assert response.headers["Location"].endswith(target)


@pytest.mark.ckan_config("ckan.plugins", "mpb scheming_datasets activity")
@pytest.mark.ckan_config("scheming.dataset_schemas", SCHEMA_OPTION)
@pytest.mark.usefixtures("with_plugins", "clean_db")
@pytest.mark.parametrize(
    "path",
    [
        "/group/",
        "/organization/",
        "/organization/uma-organizacao",
        "/organization/about/uma-organizacao",
        "/organization/activity/uma-organizacao",
        "/group/activity/um-grupo",
        "/group/um-grupo",
        "/group/about/um-grupo",
        "/group/admins/um-grupo",
        "/organization/admins/uma-organizacao",
        "/pesquisa/groups/minha-pesquisa",
        "/pesquisa/activity/minha-pesquisa",
        "/pesquisa/delete/minha-pesquisa",
        "/feeds/group/um-grupo.atom",
        "/feeds/organization/uma-organizacao.atom",
    ],
)
def test_restricted_pages_require_login(app, path):
    response = app.get(path, follow_redirects=False)

    assert response.status_code == 302
    assert "/user/login" in response.headers["Location"]
    assert "came_from" in response.headers["Location"]


@pytest.mark.ckan_config("ckan.plugins", "mpb")
@pytest.mark.usefixtures("with_plugins", "clean_db")
@pytest.mark.parametrize("path", ["/group/", "/organization/"])
def test_group_and_organization_lists_open_for_logged_in_users(app, path):
    user = factories.UserWithToken()

    response = app.get(path, headers={"Authorization": user["token"]})

    assert response.status_code == 200


@pytest.mark.ckan_config("ckan.plugins", "mpb scheming_datasets activity")
@pytest.mark.ckan_config("scheming.dataset_schemas", SCHEMA_OPTION)
@pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index")
def test_old_version_links_to_old_resources(app, migrate_db_for):
    migrate_db_for("activity")
    user = factories.UserWithToken(sysadmin=True)
    headers = {"Authorization": user["token"]}
    dataset = factories.Dataset(user=user, **_pesquisa(factories.Organization()["id"]))
    resource = factories.Resource(user=user, package_id=dataset["id"], name="Nome antigo")
    context = {"user": user["name"], "ignore_auth": True}
    activity = helpers.call_action("package_activity_list", context, id=dataset["id"])[0]
    base = f"/pesquisa/{dataset['name']}"
    current_url = f"{base}/resource/{resource['id']}"
    old_url = f"{base}/resources/{resource['id']}/history/{activity['id']}"
    helpers.call_action("resource_patch", context, id=resource["id"], name="Nome novo")

    version = app.get(f"{base}/history/{activity['id']}", headers=headers).body
    assert old_url in version
    assert current_url not in version

    old_resource = app.get(old_url, headers=headers).body
    assert "Nome antigo" in old_resource
    assert "history-notice" in old_resource
    assert f'href="{current_url}"' in old_resource
    assert f"{current_url}/edit" not in old_resource

    helpers.call_action("resource_delete", context, id=resource["id"])
    old_resource = app.get(old_url, headers=headers)
    assert old_resource.status_code == 200
    assert f'href="{current_url}"' not in old_resource.body


@pytest.mark.ckan_config("ckan.plugins", "mpb scheming_datasets activity")
@pytest.mark.ckan_config("scheming.dataset_schemas", SCHEMA_OPTION)
@pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index")
def test_activity_tab_is_hidden_from_anonymous_visitors(app, migrate_db_for):
    migrate_db_for("activity")
    organization = factories.Organization()
    user = factories.UserWithToken(sysadmin=True)
    dataset = factories.Dataset(**_pesquisa(organization["id"]))
    activity_url = f"/pesquisa/activity/{dataset['name']}"

    anonymous = app.get(f"/pesquisa/{dataset['name']}").get_data(as_text=True)
    logged_in = app.get(
        f"/pesquisa/{dataset['name']}", headers={"Authorization": user["token"]}
    ).get_data(as_text=True)

    assert activity_url not in anonymous
    assert activity_url in logged_in
    assert f"/pesquisa/groups/{dataset['name']}" not in anonymous
    assert f"/pesquisa/groups/{dataset['name']}" not in logged_in
    assert f'href="/organization/{organization["name"]}"' not in anonymous
    assert f'href="/organization/{organization["name"]}"' not in logged_in


@pytest.mark.ckan_config("ckan.plugins", "mpb")
@pytest.mark.usefixtures("with_plugins")
@pytest.mark.parametrize("path", ["/user/reset", "/user/reset/algum-usuario"])
def test_password_reset_pages_are_removed(app, path):
    assert app.get(path).status_code == 404


@pytest.mark.ckan_config("ckan.plugins", "mpb")
@pytest.mark.usefixtures("with_plugins")
@pytest.mark.parametrize(
    "path",
    [
        "/pesquisa/minha-pesquisa/resource/um-recurso/views",
        "/pesquisa/minha-pesquisa/resource/um-recurso/view",
        "/pesquisa/minha-pesquisa/resource/um-recurso/view/uma-view",
        "/pesquisa/minha-pesquisa/resource/um-recurso/new_view",
        "/pesquisa/minha-pesquisa/resource/um-recurso/edit_view/uma-view",
        "/dataset/minha-pesquisa/resource/um-recurso/views",
    ],
)
def test_resource_view_pages_are_removed(app, path):
    assert app.get(path).status_code == 404


@pytest.mark.ckan_config("ckan.plugins", "mpb")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_group_member_pages_are_removed(app):
    group = factories.Group()
    organization = factories.Organization()
    headers = {"Authorization": factories.UserWithToken(sysadmin=True)["token"]}

    for page in ("members", "manage_members", "member_new", "member_delete", "member_dump"):
        path = f"/group/{page}/{group['name']}"
        assert app.get(path, headers=headers).status_code == 404
        assert app.post(path, headers=headers).status_code in (404, 405)

    for page in ("members", "manage_members"):
        path = f"/organization/{page}/{organization['name']}"
        assert app.get(path, headers=headers).status_code == 200


@pytest.mark.ckan_config("ckan.plugins", "mpb scheming_datasets datastore datapusher")
@pytest.mark.ckan_config("ckan.datapusher.api_token", "token")
@pytest.mark.ckan_config("scheming.dataset_schemas", SCHEMA_OPTION)
@pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index")
def test_datastore_page_is_removed(app):
    organization = factories.Organization()
    dataset = factories.Dataset(**_pesquisa(organization["id"]))
    resource = factories.Resource(package_id=dataset["id"], format="PDF")
    admin = factories.UserWithToken(sysadmin=True)
    path = f"/dataset/{dataset['name']}/resource_data/{resource['id']}"

    for request in (app.get, app.post):
        response = request(path, headers={"Authorization": admin["token"]})
        assert response.status_code == 404


@pytest.mark.ckan_config("ckan.plugins", "mpb scheming_datasets")
@pytest.mark.ckan_config("scheming.dataset_schemas", SCHEMA_OPTION)
@pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index")
def test_delete_page_requires_delete_permission(app):
    organization = factories.Organization()
    dataset = factories.Dataset(**_pesquisa(organization["id"]))
    outsider = factories.UserWithToken()
    admin = factories.UserWithToken(sysadmin=True)
    path = f"/pesquisa/delete/{dataset['name']}"

    assert app.get(path, headers={"Authorization": outsider["token"]}).status_code == 403
    assert app.get(path, headers={"Authorization": admin["token"]}).status_code == 200


@pytest.mark.ckan_config("ckan.plugins", "mpb")
@pytest.mark.usefixtures("with_plugins")
def test_login_page_has_portal_texts(app):
    body = app.get("/user/login").get_data(as_text=True)

    assert '<h1 class="visually-hidden">Entrar</h1>' in body
    assert "Peça a um administrador do portal" in body
    assert "/user/reset" not in body


@pytest.mark.ckan_config("ckan.plugins", "mpb")
@pytest.mark.usefixtures("with_plugins")
def test_error_pages_are_in_portuguese(app):
    response = app.get("/pagina-que-nao-existe")
    body = response.get_data(as_text=True)

    assert response.status_code == 404
    assert "Página não encontrada" in body
    assert "Not Found" not in body
