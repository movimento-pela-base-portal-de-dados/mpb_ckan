from functools import cache

import ckan.model as model

from ckanext.mpb import constants as c
from ckanext.mpb import privacy

PREVIOUS_TEMA = "_mpb_previous_tema"


@cache
def default_titles():
    field = next(
        field for field in privacy._schema()["dataset_fields"] if field["field_name"] == "tema"
    )
    return {choice["value"]: choice["label"] for choice in field["mpb_default_choices"]}


def active_titles():
    groups = model.Session.query(model.Group.name, model.Group.title).filter(
        model.Group.type == "group",
        model.Group.is_organization.is_(False),
        model.Group.state == "active",
    )
    return {name: title or name for name, title in groups}


def tema_titles():
    return {**default_titles(), **active_titles()}


def tema_choices(field=None):
    choices = [{"value": name, "label": title} for name, title in tema_titles().items()]
    return sorted(choices, key=lambda choice: choice["label"].casefold())


def _linked_groups(package):
    return (
        model.Session.query(model.Group)
        .join(model.Member, model.Member.group_id == model.Group.id)
        .filter(
            model.Member.table_name == "package",
            model.Member.table_id == package.id,
            model.Member.state == "active",
            model.Group.type == "group",
            model.Group.state == "active",
        )
        .order_by(model.Group.name)
    )


def track_tema(key, data, errors, context):
    package = context.get("package")
    if package is None:
        return
    saved = package.extras.get("tema")
    setattr(package, PREVIOUS_TEMA, saved)
    if saved and data.get(key) == saved and saved not in active_titles():
        group = _linked_groups(package).first()
        if group:
            data[key] = group.name
        elif saved not in default_titles():
            data[key] = ""


def tema_group(tema):
    group = model.Group.get(tema)
    if tema in default_titles():
        if group is None:
            group = model.Group(name=tema, title=default_titles()[tema], type="group")
            model.Session.add(group)
        group.state = "active"
    if group is None or group.is_organization or group.state != "active":
        return None
    return group


def sync_tema_group(package):
    if package.type != c.DATASET_TYPE:
        return
    tema = package.extras.get("tema")
    previous = package.__dict__.pop(PREVIOUS_TEMA, None)
    group = tema_group(tema) if tema else None
    members = model.Session.query(model.Member).filter_by(table_name="package", table_id=package.id)
    linked = False
    for member in members:
        if group is not None and member.group is group:
            member.state = "active"
            linked = True
        elif previous and previous != tema and member.group.name == previous:
            member.state = "deleted"
    if group is not None and not linked:
        model.Session.add(
            model.Member(
                group=group,
                table_name="package",
                table_id=package.id,
                capacity="public",
                state="active",
            )
        )
