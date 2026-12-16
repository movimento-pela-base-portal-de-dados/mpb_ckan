import ckan.plugins.toolkit as toolkit
from ckan.lib import authenticator
from flask import Blueprint

from ckanext.mpb import constants as c

SEARCH_ENDPOINT = f"{c.DATASET_TYPE}.search"


def add_search_rule(sender, blueprint):
    if blueprint.name != c.DATASET_TYPE:
        return
    blueprint.deferred_functions.insert(
        0,
        lambda state: state.app.add_url_rule(
            c.SEARCH_PATH,
            SEARCH_ENDPOINT,
            defaults={"package_type": c.DATASET_TYPE},
            strict_slashes=False,
        ),
    )


def add_activity_rules(state):
    for endpoint, path in c.ACTIVITY_PATHS.items():
        state.app.add_url_rule(path, endpoint)


def activity_blueprint():
    blueprint = Blueprint("mpb_activity_paths", __name__)
    blueprint.record(add_activity_rules)
    return blueprint


def redirect_dataset_pages():
    endpoint = toolkit.request.endpoint
    if endpoint == "dataset.search":
        path = c.SEARCH_PATH
    elif endpoint == "dataset.read":
        path = toolkit.url_for(f"{c.DATASET_TYPE}.read", id=toolkit.request.view_args["id"])
    elif endpoint in c.ACTIVITY_PATHS and toolkit.request.path.startswith("/dataset/"):
        path = toolkit.url_for(endpoint, **toolkit.request.view_args)
    else:
        return None
    query = toolkit.request.query_string.decode()
    return toolkit.redirect_to(path + (f"?{query}" if query else ""))


def remove_pages():
    if toolkit.request.endpoint in c.REMOVED_ENDPOINTS:
        return toolkit.abort(404)
    return None


def require_login():
    if toolkit.request.endpoint in c.LOGIN_REQUIRED_ENDPOINTS and toolkit.current_user.is_anonymous:
        return toolkit.redirect_to("user.login", came_from=toolkit.request.full_path.rstrip("?"))
    return None


def require_delete_access():
    if toolkit.request.endpoint not in c.DELETE_ENDPOINTS:
        return None
    try:
        toolkit.check_access(
            "package_delete",
            {"user": toolkit.current_user.name},
            {"id": toolkit.request.view_args["id"]},
        )
    except toolkit.NotAuthorized:
        return toolkit.abort(403)
    except toolkit.ObjectNotFound:
        return None
    return None


def require_password_to_delete_user():
    if toolkit.request.endpoint != "user.delete" or toolkit.current_user.is_anonymous:
        return None
    edit_page = toolkit.url_for("user.edit", id=toolkit.request.view_args["id"])
    if toolkit.request.method != "POST":
        return toolkit.redirect_to(edit_page)
    user = authenticator.ckan_authenticator(
        {
            "login": toolkit.current_user.name,
            "password": toolkit.request.form.get("old_password", ""),
            "check_captcha": False,
        }
    )
    if user is None or user.id != toolkit.current_user.id:
        toolkit.h.flash_error("Senha incorreta. A conta não foi excluída.")
        return toolkit.redirect_to(edit_page)
    return None


def redirect_about_page():
    if toolkit.request.endpoint == "home.about":
        return toolkit.redirect_to(toolkit.url_for("home.index") + f"#{c.ABOUT_ANCHOR}")
    return None
