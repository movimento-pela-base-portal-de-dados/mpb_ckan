from pathlib import Path

LICENSES_PATH = Path(__file__).parent / "licenses.json"
DEFAULT_LICENSE_ID = "cc-by-4.0"
DEFAULT_SITE_LOGO = "/logo-mpb.png"

PORTAL_DEFAULTS = {
    "ckan.site_title": "Portal de Dados Movimento pela Base",
    "ckan.site_logo": DEFAULT_SITE_LOGO,
    "ckan.site_description": "Dados abertos publicados pelo Movimento pela Base.",
    "ckan.site_about": (
        "O Portal de Dados Movimento pela Base reúne conjuntos de dados "
        "publicados pelo Movimento pela Base e por organizações parceiras."
    ),
    "licenses_group_url": LICENSES_PATH.as_uri(),
}

CKAN_DEFAULTS = {
    "ckan.site_title": "CKAN",
    "ckan.site_logo": "/base/images/ckan-logo.png",
    "ckan.site_description": "",
    "ckan.site_about": "",
    "licenses_group_url": "",
}

ORGANIZATION_NAME = "ckanext.mpb.organization.name"
ORGANIZATION_TITLE = "ckanext.mpb.organization.title"
PIPELINE_USER_NAME = "ckanext.mpb.pipeline_user.name"
PIPELINE_USER_EMAIL = "ckanext.mpb.pipeline_user.email"

DEFAULT_ORGANIZATION_NAME = "movimento-pela-base"
DEFAULT_ORGANIZATION_TITLE = "Movimento pela Base"
DEFAULT_PIPELINE_USER_NAME = "mpb-pipelines"

PIPELINE_USER_CAPACITY = "editor"

DATASET_TYPE = "pesquisa"
SEARCH_PATH = "/pesquisas/"
ACTIVITY_PATHS = {
    "activity.package_activity": "/pesquisa/activity/<id>",
    "activity.package_changes": "/pesquisa/changes/<id>",
    "activity.package_changes_multiple": "/pesquisa/changes_multiple",
    "activity.package_history": "/pesquisa/<id>/history/<activity_id>",
    "activity.resource_history": "/pesquisa/<id>/resources/<resource_id>/history/<activity_id>",
}
RESOURCE_VIEW_ENDPOINTS = frozenset(
    f"{blueprint}.{view}"
    for blueprint in (f"{DATASET_TYPE}_resource", "dataset_resource", "resource")
    for view in ("views", "view", "edit_view")
)
GROUP_MEMBER_ENDPOINTS = frozenset(
    f"group.{view}"
    for view in ("members", "manage_members", "member_new", "member_delete", "member_dump")
)
REMOVED_ENDPOINTS = frozenset(
    {
        "user.request_reset",
        "user.perform_reset",
        "datapusher.resource_data",
        *RESOURCE_VIEW_ENDPOINTS,
        *GROUP_MEMBER_ENDPOINTS,
    }
)
DELETE_ENDPOINTS = frozenset({f"{DATASET_TYPE}.delete", "dataset.delete"})
LOGIN_REQUIRED_ENDPOINTS = frozenset(
    {
        "group.index",
        "group.read",
        "group.about",
        "group.admins",
        "organization.index",
        "organization.read",
        "organization.about",
        "organization.admins",
        f"{DATASET_TYPE}.groups",
        "activity.group_activity",
        "activity.group_changes",
        "activity.group_changes_multiple",
        "activity.organization_activity",
        "activity.organization_changes",
        "activity.organization_changes_multiple",
        "feeds.group",
        "feeds.organization",
        *ACTIVITY_PATHS,
        *DELETE_ENDPOINTS,
    }
)
ABOUT_ANCHOR = "sobre"

PESQUISA_FACETS = {
    "groups": "Grupo temático",
    "vocab_alavanca": "Alavanca",
    "vocab_etapa": "Etapa de ensino",
    "tipo_estudo": "Tipo de estudo",
    "ano": "Ano",
}
MULTIVALUED_FACETS = {"vocab_alavanca": "alavanca", "vocab_etapa": "etapa"}
CHOICE_FACETS = {
    "vocab_alavanca": "alavanca",
    "vocab_etapa": "etapa",
    "tipo_estudo": "tipo_estudo",
}

CATALOG_PATH = Path(__file__).parent / "catalog.yaml"
SCHEMA_PATH = Path(__file__).parent / "schemas" / "pesquisa.yaml"

SOLR_DATASET_DICTS = {"data_dict", "validated_data_dict"}
ACTIVITY_ACTIONS = (
    "activity_show",
    "package_activity_list",
    "recently_changed_packages_activity_list",
    "dashboard_activity_list",
    "user_activity_list",
    "group_activity_list",
    "organization_activity_list",
)

PREFIX_MIN_LENGTH = 3
SEARCH_QUERY_PARSER = "edismax"
SOLR_SPECIAL_CHARS = r'([+\-&|!(){}\[\]^"~*?:\\/])'
SOLR_OPERATORS = ("AND", "OR", "NOT")
STRUCTURED_QUERY_CHARS = ':"'

CHANGES_HIDDEN_FIELDS = frozenset({"owner_org"})
CHANGES_RESOURCE_KEYS = ("name", "url", "format")
CHANGES_RESOURCE_LABEL = "Arquivo"
CHANGES_VISIBILITY_LABEL = "Visibilidade"
CHANGES_VISIBILITY = {True: "Privada", False: "Pública"}
