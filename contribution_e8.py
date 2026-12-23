"""Secondary diagnosis on the frozen search. No held cases, candidate execution or reselection."""
from pathlib import Path
from zipfile import ZipFile

from cpe.plant import decode, encode, require
from results_e7 import delta, observations


def report(z):
    result = {}
    for task, src in (("moss", "e8/moss"), ("violet", "e7/external/violet")):
        api = decode(Path("examples/"+src+".json").read_bytes())["interface"]
        common = None
        for mode in ("original", "sample", "guide"):
            group = "original" if mode == "original" else "search"
            run = mode+"-"+task
            path = group+"/runs/"+run+"/events.jsonl"
            events = [decode(line) for line in z.read(path).splitlines()]

            def details(kind):
                return [e["details"] for e in events if e["event"] == kind]

            tests = [d for d in details("Tested") if d["node"] != "qa"]
            calls = details("Inference")
            cells = [observations(t["result"], api) for t in tests]
            hashes = [t["target"] for t in tests]
            selection, = details("Selection")
            best = (details("FinalChoice") or [selection])[0]["winner"]-1
            require(len(hashes) == len(calls) == 3 and 0 <= best < len(hashes), "saved trial count")
            if mode != "original":
                pair = [(d["message"], d["seed"], d["response"]) for d in calls[:2]]
                if common is None:
                    common = pair
                require(pair == common, "unmatched prefix")
            basis = selection["winner"]-1 if mode == "guide" else None
            result[run] = dict(passed=[sum(v.values()) for v in cells], winner=best+1,
                               temperatures=[d["message"]["temperature"] for d in calls],
                               third_input_tokens=calls[-1]["response"]["input"],
                               third_output_tokens=calls[-1]["response"]["output"],
                               third_repeats_first=hashes[-1] == hashes[0],
                               third_repeats_second=hashes[-1] == hashes[1],
                               repair_basis=basis+1 if basis is not None else None,
                               repair_delta=delta(cells[basis], cells[-1]) if basis is not None else None,
                               first_to_best=delta(cells[0], cells[best]),
                               last_to_best=delta(cells[-1], cells[best]))
    return result


if __name__ == "__main__":
    with ZipFile("records/e8/traces.zip") as archive:
        print(encode(report(archive)).decode(), end="")
