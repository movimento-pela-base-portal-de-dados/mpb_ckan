import pytest
from ckan.tests import factories
from ckan.tests.helpers import call_action

from ckanext.mpb.constants import SEARCH_PATH
from ckanext.mpb.search import expand_prefix_search, prefix_query
from ckanext.mpb.tests.test_schema import SCHEMA_OPTION, _pesquisa


@pytest.mark.parametrize(
    "q,expected",
    [
        ("gui", "(gui OR gui*)"),
        ("Gui munic", "(Gui OR Gui*) (munic OR munic*)"),
        ("gu", "gu"),
        ("de guia", "de (guia OR guia*)"),
        ("guia OR revisão", "(guia OR guia*) OR (revisão OR revisão*)"),
        ("C++", r"(C\+\+ OR C\+\+*)"),
        ("title:guia", None),
        ('"guia para"', None),
        ("   ", None),
    ],
)
def test_prefix_query(q, expected):
    assert prefix_query(q) == expected


def test_expand_prefix_search_keeps_explicit_parser():
    params = {"q": "gui", "defType": "lucene"}
    assert expand_prefix_search(dict(params)) == params


def test_expand_prefix_search_ignores_empty_query():
    assert expand_prefix_search({"q": ""}) == {"q": ""}


@pytest.mark.ckan_config("ckan.plugins", "mpb scheming_datasets")
@pytest.mark.ckan_config("scheming.dataset_schemas", SCHEMA_OPTION)
@pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index")
@pytest.mark.parametrize(
    "q,found",
    [
        ("gu", False),
        ("gui", True),
        ("Gui", True),
        ("gui munic", True),
        ("municipais", True),
        ("revisão currículos", True),
        ("gui xyz", False),
    ],
)
def test_search_matches_word_prefixes(q, found):
    organization = factories.Organization()
    call_action(
        "package_create",
        context={"user": factories.Sysadmin()["name"]},
        **_pesquisa(
            organization["id"],
            name="guia-curriculos",
            title="Guia para revisão de currículos municipais",
        ),
    )

    result = call_action("package_search", q=q)

    assert (result["count"] == 1) is found


@pytest.mark.ckan_config("ckan.plugins", "mpb scheming_datasets")
@pytest.mark.ckan_config("scheming.dataset_schemas", SCHEMA_OPTION)
@pytest.mark.ckan_config("ckan.datasets_per_page", 1)
@pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index")
def test_search_page_paginates_in_portuguese(app):
    organization = factories.Organization()
    sysadmin = factories.Sysadmin()
    for name in ("pesquisa-um", "pesquisa-dois"):
        call_action(
            "package_create",
            context={"user": sysadmin["name"]},
            **_pesquisa(organization["id"], name=name),
        )

    body = app.get(SEARCH_PATH, query_string={"page": 2}).get_data(as_text=True)

    assert "Mostrando 2–2 de 2 pesquisas" in body
    assert "‹ Anterior" in body
    assert "»" not in body
