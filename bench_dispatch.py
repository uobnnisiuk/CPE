"""E38 production only. Apply the same supplemental QA after proposing each solution."""
from pathlib import Path
import resource
import sys
from time import monotonic_ns, process_time_ns

from cpe.generative import dispatch
from cpe.plant import decode, digest, encode, read, require, save_new


def cpu():
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return process_time_ns() + round((children.ru_utime + children.ru_stime)*1e9)


def run(root):
    src = Path(__file__).resolve().parent/"examples/e38"
    root.mkdir(mode=0o700)
    policies = ["fixed", "adaptive"]
    for policy in policies:
        (root/policy).mkdir(mode=0o700)
    for case in decode(read(src/"manifest.json"))["orders"]:
        key = case["key"]
        for policy in policies:
            base = root/policy/key
            begin, ticks = monotonic_ns(), cpu()
            raw, qa = (read(start/(key+".json")) for start in (src, src/"checks"))
            require(digest(raw) == case["sha256"], "unknown work order")
            row = dispatch.produce(base, raw, qa, case["assurance"], policy)
            before = monotonic_ns()
            receipt = dispatch.verify(base, raw, case["assurance"], policy)
            require(receipt["status"] == ("Verified" if row["status"] == "Delivered"
                                          else row["status"]), "verification")
            row.update(verification_ns=monotonic_ns()-before, cpu_ns=cpu()-ticks,
                       manifest=digest(read(base/"runs/job/manifest.json")), elapsed_ns=monotonic_ns()-begin)
            save_new(base.with_suffix(".json"), encode(row))
            print(key, policy, row, flush=True)
        policies.reverse()


if __name__ == "__main__":
    run(Path(sys.argv[1]))
