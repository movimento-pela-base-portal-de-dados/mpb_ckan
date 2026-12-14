from ckanext.mpb.changes import package_changes


def _rows(old, new):
    return {row["label"]: (row["before"], row["after"]) for row in package_changes(old, new)}


def test_choice_fields_use_labels():
    rows = _rows({"tema": "conteudos_competencias"}, {"tema": "implementacao_bncc"})

    assert rows == {"Grupo temático": (["Conteúdos e competências"], ["Implementação da BNCC"])}


def test_unchanged_package_has_no_rows():
    package = {"title": "Pesquisa", "etapa": ["educacao_infantil"], "tags": [{"name": "bncc"}]}

    assert package_changes(package, dict(package)) == []


def test_tags_visibility_and_resources():
    old = {
        "tags": [{"name": "bncc"}],
        "private": False,
        "resources": [
            {"id": "1", "name": "Relatório", "url": "http://x/relatorio.pdf", "format": "PDF"}
        ],
    }
    new = {
        "tags": [{"name": "bncc"}, {"name": "curriculo"}],
        "private": True,
        "resources": [],
    }

    rows = _rows(old, new)

    assert rows["Palavras-chave"] == (["bncc"], ["bncc", "curriculo"])
    assert rows["Visibilidade"] == (["Pública"], ["Privada"])
    assert rows["Arquivo"] == (["Relatório (relatorio.pdf)"], [])
