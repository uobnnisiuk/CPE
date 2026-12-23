"""Software bindings for an externally specified, multi-field result."""
import json

from ..plant import require

HELPERS = ("part_1", "part_2", "part_3")


def function(api, name, fields):
    labels = {key: api["fields"][key] for key in fields}
    spec = api["spec"] + "\nReturn a dictionary with exactly these fields: " + json.dumps(
        labels, ensure_ascii=False)
    return dict(name=name, args=api["args"], uses=[], spec=spec,
                tests=[dict(args=t["args"], expected={k: t["expected"][k] for k in fields})
                       for t in api["tests"]])


def public(order, identifier):
    api = order["interface"]
    require(set(order) == {"request", "interface"} and type(api) is dict
            and set(api) == {"name", "args", "spec", "tests", "fields"}
            and len(json.dumps(order)) < 6400, "external API")
    fields = api["fields"]
    require(type(fields) is dict and 3 <= len(fields) <= 4
            and all(identifier(k) and type(v) is str and v.strip() for k, v in fields.items())
            and type(api["spec"]) is str and api["spec"].strip()
            and identifier(api["name"]) and api["name"] not in HELPERS
            and type(api["args"]) is list and all(a not in (*HELPERS, api["name"])
                                                  for a in api["args"]), "external schema")
    require(type(api["tests"]) is list and all(
        type(t) is dict and set(t) == {"args", "expected"}
        and type(t["expected"]) is dict and t["expected"].keys() == fields.keys()
        for t in api["tests"]), "external coverage")
    return function(api, api["name"], fields)


def brief(api):
    return {k: v for k, v in api.items() if k != "tests"}


def parts(api, groups):
    return {name: function(api, name, fields)
            for name, fields in zip(HELPERS[:len(groups)], groups, strict=True)}


def adapter(api, names):
    # Pure wiring only. All field values come from the generated producers.
    args = ", ".join(api["args"])
    values = ", ".join(f"**{name}({args})" for name in names)
    return f"def {api['name']}({args}):\n    return {{{values}}}\n"
