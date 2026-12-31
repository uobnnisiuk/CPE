"""Post-seal, public G1 only. Exhaust minutes, not the space of visit sequences."""
from itertools import combinations
import sys

from cpe.generative.worker import exact
from cpe.plant import encode, require, version
from cpe.studio import linked_worker
from study_movement153 import outcomes
from study_window235 import study as window


G1 = "1185c8d3f7450345bdecd524f49e1111d917d5f64ac15c7785d96f1b47bbee76"
FEES, MAXIMUM = "visit_fees", "maximum_visits"
MINUTES = range(1441)


def expected(xs):
    # Independent tariff table: each started paid tier adds 150 cents.
    # Work out the numbering criterion separately from duration, not from fees.
    return {FEES:[150*sum(m>cut for cut in (20,50,80,110)) for m in xs],
            MAXIMUM:[i for i,m in enumerate(xs,1) if m>110]}


def intervals(values):
    spans = []
    for x in sorted(values):
        if spans and x==spans[-1][1]+1:
            spans[-1][1] = x
        else:
            spans.append([x,x])
    return spans


def inspect(order, versions, inputs):
    """Original linked inspector, both interfaces, no inference from incomplete runs."""
    cases = {k:[dict(args=[xs],expected=expected(xs)[k]) for xs in inputs.values()]
             for k in (FEES,MAXIMUM)}
    accepted = {FEES:{},MAXIMUM:{}, "both_outputs":{}}
    for label,source in versions.items():
        hits = outcomes(order,source,cases)
        require(hits is not None,"incomplete linked inspection")
        for offset,k in enumerate((FEES,MAXIMUM)):
            accepted[k][label] = {m for i,m in enumerate(inputs,1)
                                  if offset*len(inputs)+i in hits}
        accepted["both_outputs"][label] = accepted[FEES][label] & accepted[MAXIMUM][label]
    return accepted


def summarize(hits):
    groups = {}
    for api,data in hits.items():
        others = data["source"] | data["recipient"] | data["neither"]
        series = dict(data,only_together=data["both"]-others,lost=others-data["both"])
        groups[api] = {k:dict(count=len(v),inclusive=intervals(v)) for k,v in series.items()}
    return groups


def packed(versions, single):
    """Read actual outputs, including differences between two failing implementations.

    Cover the minutes once in increasing order across 73 legal lists. Compare the
    two answers per position, and compare correctness with the singleton screen.
    """
    visits = [list(MINUTES[i:i+20]) for i in range(0,len(MINUTES),20)]
    observations, statistics = {}, {}
    for label,text in versions.items():
        cents, numbers = [], []
        agreement = 0
        for start in range(0,len(visits),8):
            chunk = visits[start:start+8]
            result = linked_worker.sample(text,dict(names=[FEES,MAXIMUM],probes=chunk))
            require(result is not None and len(result)==len(chunk),"missing packed observations")
            for xs,row in zip(chunk,result,strict=True):
                fees,ids = row[FEES],row[MAXIMUM]
                require(type(fees) is list and len(fees)==len(xs) and type(ids) is list
                        and all(type(x) is int for x in fees+ids)
                        and ids==sorted(set(ids)) and all(1<=i<=len(xs) for i in ids),
                        "unusable position mapping")
                cents.extend(fees)
                numbers.extend(i in ids for i in range(1,len(xs)+1))
                agreement += exact(ids,[i for i,f in enumerate(fees,1) if f==600])
        observations[label] = {FEES:cents,MAXIMUM:numbers}
        truth = {FEES:{m for m in MINUTES if cents[m]==expected([m])[FEES][0]},
                 MAXIMUM:{m for m in MINUTES if numbers[m]==(m>110)}}
        statistics[label] = dict(consistent_reports=agreement,
            changed_correctness={k:intervals(v ^ single[k][label]) for k,v in truth.items()})
    differences = {}
    for a,b in combinations(versions,2):
        differences[a+" vs "+b] = {}
        for k in (FEES,MAXIMUM):
            changed = {m for m in MINUTES if observations[a][k][m]!=observations[b][k][m]}
            differences[a+" vs "+b][k] = dict(count=len(changed),inclusive=intervals(changed))
    return dict(lists=len(visits),positions=len(MINUTES),statistics=statistics,
                different_at_minute=differences)


def study():
    report,order,versions = window()
    require(version(order)==G1 and [a["name"] for a in order["api"]]==[FEES,MAXIMUM],
            "different G1")
    require(all(exact(expected(t["args"][0])[a["name"]],t["expected"])
                for a in order["api"] for t in a["tests"]),"public tariff disagreement")
    single = inspect(order,versions,{m:[m] for m in MINUTES})
    by_minute = {"[m]":summarize(single)}
    for title,make in (("[0,m,140]",lambda m:[0,m,140]),
                       ("[111,m]",lambda m:[111,m]),
                       ("[m,141]",lambda m:[m,141])):
        by_minute[title] = summarize(inspect(order,versions,{m:make(m) for m in MINUTES}))
    # One prefix per legal length, including empty, repeats and a reversed pair.
    sequence = [141,111,0,20,21,49,50,51,79,80,81,109,110,139,140,1440,111,141,0,20]
    lengths = inspect(order,versions,{n:sequence[:n] for n in range(len(sequence)+1)})
    return dict(order=G1,variants={k:r["product"] for k,r in report["variants"].items()},
                by_minute=by_minute,sequence=sequence,by_prefix_length=summarize(lengths),
                packed=packed(versions,single))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
