"""Match the two forced probes to the original E102 controls. No double-counting."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require
from study_e102_series import audit_order, series


def comparison(era, key, pin, mode):
    root = Path("records")/era
    receipts = decode(read(root/"results.json"))
    g = receipts["arms"][mode][key]
    archive = root/(mode+".zip")
    require(digest(read(archive)) == receipts["archives"][mode], "wrong run archive")
    d = decode(read(root/"comparison.json"))["orders"][key][mode]
    config, first, history = audit_order(root,key,pin,mode,g,d)
    with ZipFile(archive) as z:
        data = decode(z.read(key+"/runs/job/g3.json"))["material"]
        nodes = (data or {}).get("trial_graph",{}).get("nodes",{}).values()
        plan = [n["value"] for n in nodes if n["kind"]=="scope"]
        projections = [n["value"] for n in nodes if n["kind"]=="projection" and n["value"]]
    row = dict(era=era, mode=mode, transcript=history, first=g["grades"]["first"]["passed"],
               selected=data["attempts"][-1]["selected"] if data else None,
               selected_pass=d["current"], shipped=d["delivered"], used=d["used"], plan=plan,
               projections=projections)
    return (config,first,g["grades"]["first"]["product"]),row,d["resources"]


def report():
    baseline = series("e103")
    require(baseline==decode(read(Path("records/e103/series.json"))),"changed prior series")
    total = Counter(baseline["all_runs"])
    root = Path("examples/e104")
    prior = Path("examples/e102")
    orders = decode(read(root/"manifest.json"))["orders"]
    require(orders == decode(read(prior/"manifest.json"))["orders"] and
            read(root/"criteria.json") == read(prior/"criteria.json"), "not a matched follow-up")
    after = {}
    for spec in orders:
        key, pin = spec["key"], spec["sha256"]
        require(pin==digest(read(root/(key+".json"))), "changed order")
        control, rows = [], []
        for era,mode in (("e102","roam"),("e102","grounded"),("e104","measure")):
            match, row, resources = comparison(era,key,pin,mode)
            if era=="e104":
                for field in list(total):
                    total[field]+=resources[field]
            control.append(match)
            rows.append(row)
        require(control[0]==control[1]==control[2], "different installation, limit or first draft")
        after[key] = dict(first_call=control[0][1],first_product=control[0][2],arms=rows)
    return dict(first_encounters=baseline["fresh_pairs"],all_runs=total,follow_up=after)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
