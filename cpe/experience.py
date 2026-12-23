"""Offline IMP. Evidence comes from an independently replayed, scored cohort."""
from . import stock
from .plant import Halt, decode, digest, read, require, version
from .qualification import inspect_term


def acquire(sources, parent=None):
    """An accepted order is a source of hypotheses, never a license to ship.

    sources is the QA adapter's iterator, not an order API. It supplies the
    pinned order, supplemental QA, verified run directory and external verdict.
    """
    old = stock.validate(parent)["entries"] if parent is not None else {}
    epoch = parent["epoch"]+1 if parent else 1
    candidates, origins, observations, additions, skipped = [], {}, {}, {}, []
    for src, qa, path, report, verdict in sources:
        require(report["accepted"] is True and report["delivered"] is True
                and not report["inconclusive"] and report["private"] == "Pass"
                and report["qa_checked"] == 17 and report["public"] == "Pass"
                and digest(read(path/"manifest.json")) == report["manifest"], "unqualified source")
        order = read(src)
        api = decode(order)["interface"]
        g1, g2, g3 = (decode(read(path/(k+".json"))) for k in ("g1", "g2", "g3"))
        record = g2["revisions"][-1]
        require(g2["active"] == version(record) and g3["g2"] == version(g2)
                and g1["inputs"]["order"] == digest(order)
                and g1["inputs"]["assurance"] == digest(read(qa)) == report["approval"]
                and record["terms"] == report["terms"] and record["call"] > 0,
                "not a model-selected source")
        inherited = record.get("assets", {}).get("selected", {})
        # Conservative. Loss of any relied-on process suspends the whole
        # source order's additions, even if they could work on their own.
        parents = sorted({k for match in inherited.values() for k in match["ids"]})
        require(not inherited or (parent and g1["inputs"]["stock"] == version(parent)),
                "different parent edition")
        for field, text in record["terms"].items():
            source = dict(order=digest(order), run=path.name, field=field, parents=parents,
                          g1=version(g1), g2=version(g2), active=g2["active"], g3=version(g3),
                          approval=report["approval"], proof=digest(read(path/"evidence.json")),
                          manifest=report["manifest"], external=verdict, product=report["delivery"])
            ref = version(source)
            origins[ref] = source
            if field in inherited:
                skipped.append(dict(origin=ref, reason="already supplied"))
                continue
            try:
                term = stock.portable(api, text)
                key = stock.identity(term)
                candidates.append(dict(origin=ref, id=key, term=term))
                if key in old or key in additions:
                    skipped.append(dict(origin=ref, reason="known or withdrawn"))
                    continue
                proof = inspect_term(term, api, decode(read(qa))["policy"], field)
            except Halt as exc:
                skipped.append(dict(origin=ref, reason=str(exc)))
                continue
            observations[version(proof)] = proof
            additions[key] = dict(term=term, parents=parents, origin=ref,
                                  evidence=version(proof), epoch=epoch)
    require(additions, "no qualified additions")
    proposal = dict(parent=version(parent) if parent else None, origins=origins, candidates=candidates)
    review = dict(proposal=version(proposal), observations=observations, skipped=skipped,
                  qualified=additions)
    return proposal, review, stock.edition(parent, additions, version(review))
