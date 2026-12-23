"""An optional L1 contract. All domain calculations come from the model."""
from ..plant import decode, require


def message(request, signature, spec):
    # The public signature and output labels are fixed, the intermediate is not.
    inputs = spec["args"]
    intermediate = "values"
    while intermediate in inputs or intermediate == spec["name"]:
        intermediate += "_"
    fields = list(spec["tests"][0]["expected"])
    columns = ["intermediate"] + ["out_" + key for key in fields]
    text = request + (
        f"\nFunction: {signature}\nReturn JSON. Each string is ONE Python expression only. "
        f"Put a list comprehension over the inputs in intermediate. It will be assigned to {intermediate}. "
        f"Then use {intermediate} and the inputs in the expressions for each out_ field. "
        "Expressions must handle empty inputs. Python builtins only. No assignment, "
        "imports, test data, input mutation, comments or statements.\nKeys: " + ", ".join(columns))
    schema = dict(type="object", properties={k: dict(type="string") for k in columns},
                  required=columns, additionalProperties=False)
    return dict(format="json", text=text, schema=schema,
                binding=dict(signature=signature, local=intermediate, fields=fields))


def contained(value):
    """One numeric slot cannot close its wrapper or comment out a later field.

    Intentionally exclude string literals, continuations and multi-line input.
    The isolated worker still owns Python parsing, authorisation and testing.
    """
    if type(value) is not str or not value.strip() or "<|" in value:
        return False
    closing = {"(": ")", "[": "]", "{": "}"}
    stack = []
    for char in value:
        if not char.isascii() or not char.isprintable() or char in "'\"#;\\":
            return False
        if char in closing:
            stack.append(closing[char])
        elif char in ")]}" and (not stack or stack.pop() != char):
            return False
    return not stack


def render(msg, response):
    """Assemble untrusted source as data. The same isolated worker retains veto."""
    binding = msg["binding"]
    data = decode(response.encode())
    require(type(data) is dict and data.keys() == msg["schema"]["properties"].keys()
            and all(map(contained, data.values())), "expression contract")
    first = f"    {binding['local']} = ({data['intermediate']})"
    items = [f"{k!r}: ({data['out_'+k]})" for k in binding["fields"]]
    return binding["signature"] + "\n" + first + "\n    return {" + ", ".join(items) + "}\n"
