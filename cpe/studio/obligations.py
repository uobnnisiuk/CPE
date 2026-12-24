"""L3 proposes an evidence-production scope using references to G1, never replacement prose."""
import re

from ..plant import decode, require, version


def parts(request):
    # Keep the original customer wording, including ambiguous or joint conditions.
    return {str(i):s for i,s in enumerate(re.split(r"(?<=[.?!])\s+|\n+", request.strip(), maxsplit=23), 1)}


def ask(request):
    clauses = parts(request)
    props = dict(primary=dict(type="string", enum=list(clauses)),
                 related=dict(type="string", enum=["none", *clauses]),
                 extent=dict(type="string", enum=["many", "one", "unclear"]))
    text = ("Allocate work between a data analyst and a later writer. Which sentence most directly "
            "defines the requested companion table? Give its ID in primary. In related give the ID "
            "of another sentence essential for calculating the rows, or none. Does the TABLE need "
            "many rows (each category, source, etc.), one row, or is it unclear? Do not confuse "
            "a single recommendation in the prose with the number of rows needed.\n" +
            "\n".join(k+"  "+s for k,s in clauses.items()))
    return dict(format="json", text=text, schema=dict(type="object", required=list(props),
                properties=props, additionalProperties=False))


def bind(request, response):
    clauses = parts(request)
    item = decode(response.encode())
    require(type(item) is dict and item.keys()=={"primary","related","extent"}
            and all(type(v) is str for v in item.values()) and item["primary"] in clauses
            and (item["related"]=="none" or item["related"] in clauses)
            and item["extent"] in ("many","one","unclear"), "invalid scope proposal")
    ids = {item["primary"],item["related"]}
    return dict(request=version(request), selected={k:s for k,s in clauses.items() if k in ids},
                extent=item["extent"])


def focus(brief, request, selection):
    require(brief.startswith(request) and selection["request"]==version(request), "scope drift")
    clues = {"many":"Check all requested groups. Do not limit the data to the winner.",
             "one":"Check the intended single row.", "unclear":"Check how many rows are needed."}
    return ("Only the supporting table is due at this step. A writer handles the prose later.\n"
            "Relevant customer wording:\n"+"\n".join(selection["selected"].values())+
            "\nTentative coverage guidance, subordinate to the wording: "+clues[selection["extent"]]+
            brief[len(request):])
