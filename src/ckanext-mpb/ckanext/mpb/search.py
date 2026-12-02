import re

from ckanext.mpb import constants as c

SPECIAL = re.compile(c.SOLR_SPECIAL_CHARS)


def term_clause(term):
    if term in c.SOLR_OPERATORS:
        return term
    escaped = SPECIAL.sub(r"\\\1", term)
    if len(term) < c.PREFIX_MIN_LENGTH:
        return escaped
    return f"({escaped} OR {escaped}*)"


def prefix_query(q):
    if any(char in q for char in c.STRUCTURED_QUERY_CHARS):
        return None
    terms = q.split()
    return " ".join(term_clause(term) for term in terms) if terms else None


def expand_prefix_search(search_params):
    q = (search_params.get("q") or "").strip()
    if not q or search_params.get("defType"):
        return search_params
    expanded = prefix_query(q)
    if expanded:
        search_params["q"] = expanded
        search_params["defType"] = c.SEARCH_QUERY_PARSER
    return search_params
