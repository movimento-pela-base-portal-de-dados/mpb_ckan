from ckanext.mpb import constants as c
from ckanext.mpb import privacy, thematic


def _as_list(value):
    if value in (None, ""):
        return []
    return value if isinstance(value, list) else [value]


def _field_value(field, package):
    name = field["field_name"]
    if name == "tag_string":
        return sorted(tag["name"] for tag in package.get("tags") or [])
    if name == "license_id":
        return _as_list(package.get("license_title") or package.get("license_id"))
    if name == "tema":
        titles = thematic.tema_titles()
        return [titles.get(item, item) for item in _as_list(package.get(name))]
    choices = {choice["value"]: choice["label"] for choice in field.get("choices") or []}
    return [choices.get(item, item) for item in _as_list(package.get(name))]


def _resource_label(resource):
    filename = (resource.get("url") or "").rstrip("/").rsplit("/", 1)[-1]
    name = resource.get("name") or filename
    return f"{name} ({filename})" if filename and filename != name else name


def _resource_rows(old, new):
    old_resources = {res["id"]: res for res in old.get("resources") or []}
    new_resources = {res["id"]: res for res in new.get("resources") or []}
    rows = []
    for res_id in [*old_resources, *(i for i in new_resources if i not in old_resources)]:
        before = old_resources.get(res_id)
        after = new_resources.get(res_id)
        if before and after and all(before.get(k) == after.get(k) for k in c.CHANGES_RESOURCE_KEYS):
            continue
        rows.append(
            {
                "label": c.CHANGES_RESOURCE_LABEL,
                "before": [_resource_label(before)] if before else [],
                "after": [_resource_label(after)] if after else [],
            }
        )
    return rows


def package_changes(old, new):
    rows = []
    for field in privacy._schema()["dataset_fields"]:
        if field["field_name"] in c.CHANGES_HIDDEN_FIELDS:
            continue
        before, after = _field_value(field, old), _field_value(field, new)
        if before != after:
            rows.append({"label": field["label"], "before": before, "after": after})
    if old.get("private") != new.get("private"):
        rows.append(
            {
                "label": c.CHANGES_VISIBILITY_LABEL,
                "before": [c.CHANGES_VISIBILITY[bool(old.get("private"))]],
                "after": [c.CHANGES_VISIBILITY[bool(new.get("private"))]],
            }
        )
    return rows + _resource_rows(old, new)
