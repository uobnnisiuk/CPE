"""Archive a stopped pair without normalizing it into a production run or granting release."""
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from bench_playbook import LEDGER
from cpe.plant import audit, decode, digest, encode, read, require, save_new, version


def collect(root, dest):
    dest.mkdir()
    buf = BytesIO()
    with ZipFile(buf,"w") as z:
        for arm in ("loom","refit"):
            folder = root/"live"/arm/"task"
            pending = folder/".pending/job"
            job = pending if pending.is_dir() else folder/"runs/job"
            hashes = audit(job)
            for f in sorted({"manifest.json",*hashes}):
                require(f in LEDGER and f!="permit.json", "not a stopped study")
                z.writestr(ZipInfo(arm+"/"+f), read(job/f), compress_type=ZIP_DEFLATED)
            z.writestr(ZipInfo(arm+"/input.json"),read(folder/"input.json"),compress_type=ZIP_DEFLATED)
    save_new(dest/"unreleased.zip",buf.getvalue())
    # A failed first call to produce did not return a benchmark meter.
    save_new(dest/"closure.json",encode(dict(archive=digest(buf.getvalue()),loom="studio ledger drift",
            refit=decode(read(root/"cost.json")), campaign=False, delivered=False)))


def accounting(dest):
    meta = decode(read(dest/"closure.json"))
    raw = read(dest/"unreleased.zip")
    require(digest(raw)==meta["archive"] and not meta["campaign"] and not meta["delivered"], "not quarantined")
    out = {}
    order = read(Path("examples/e73y/task.json"))
    with ZipFile(BytesIO(raw)) as z:
        for arm in ("loom","refit"):
            def data(key):
                return z.read(arm+"/"+key)
            require(data("input.json")==order,"order mismatch")
            manifest = decode(data("manifest.json"))
            require(set(manifest)<=LEDGER and "permit.json" not in manifest and
                    all(digest(data(k))==v for k,v in manifest.items()), "quarantine mismatch")
            goal = decode(data("objective.json"))
            stats = decode(data("summary.json"))
            events = list(map(decode,data("events.jsonl").splitlines()))
            for name,field in (("Inference","inference_ns"),("Tool","test_ns")):
                require(sum(e["details"]["elapsed_ns"] for e in events if e["event"]==name)==stats[field],
                        "missing cost")
            material = decode(data("g3.json"))["material"]
            revisions = []
            if material:
                ws = material["workspace"]
                for item in ws["versions"]:
                    source = ws["shelf"][item["name"]]
                    require(version(source)==item["digest"], "unbound revision")
                    revisions.append(dict(id=item["name"],candidate=item["digest"],
                                          local=item["check"]["verdict"]))
            counts = [e["details"]["result"]["executions"] for e in events
                      if e["event"]=="Tool" and e["details"]["device"]=="edit-experiments/1"]
            out[arm] = dict(stats=stats,versions=revisions,batch_runs=counts,
                            equipment=version([goal["installation"],goal["limits"]]),
                            inference_meter_only=arm=="loom",delivered=False)
    return out


if __name__=="__main__":
    dest = Path("records/e73y")
    if len(sys.argv)>1:
        collect(Path(sys.argv[1]),dest)
    sys.stdout.buffer.write(encode(accounting(dest)))


def add_stops(out):
    """Keep censored costs and interrupted orders visible outside completed trial pairs."""
    pair = accounting(Path("records/e73y"))
    require(all(r["equipment"]==out["equipment"] for r in pair.values()),"equipment")
    report = out["including_stops"] = {"stopped":pair}
    for label,arm in (("control","loom"),("experiment","refit")):
        subtotal = out["strata"][label]
        report[label] = {k:subtotal[k]+pair[arm]["stats"][k] for k in
                         ("calls","tools","input_tokens","output_tokens","inference_ns","test_ns","intervention")}
        report[label].update(orders=subtotal["orders"]+1,delivered=subtotal["delivered"])
