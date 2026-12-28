"""Frozen cohort production. Admission tests are run separately after all candidates seal."""
from pathlib import Path
import sys
from time import monotonic_ns
from cpe.plant import digest, encode, read, require, save_new
from bench_playbook import cohort, schedule, cpu

PROTOCOL = "studio-bench/1"


def run(source, root, modes, *, resume=False):
    from cpe.studio.runtime import produce, verify, ARMS

    pin, orders = cohort(source, modes)
    from cpe.plant import decode
    from cpe.studio import instruments
    sequence = schedule(modes, orders)
    # Check the whole intake before opening a slot or leaving a partial cohort.
    for raw in orders.values():
        require(len(raw)<=32000,"installation")
        instruments.validate(decode(raw))
    if resume:
        require(root.is_dir() and not root.is_symlink() and not (root/"campaign.json").exists(),
                "can only resume an open campaign")
    else:
        root.mkdir(mode=0o700, parents=True)
    for mode in modes:
        if resume:
            require((root/mode).is_dir() and not (root/mode).is_symlink(), "missing arm")
        else:
            (root/mode).mkdir(mode=0o700)
    for (mode, key), index in sequence.items():
        room = root/mode/key
        begin, ticks = monotonic_ns(), cpu()
        raw = read(source/(key+".json"))
        require(orders[key] == raw, "order drift")
        checkpoint = root/mode/(key+".json")
        if resume and checkpoint.exists():
            ticket = decode(read(checkpoint))
            require((ticket["sequence"], ticket["mode"], ticket["key"], ticket["cohort"],
                     ticket["attachment"], ticket["manifest"]) ==
                    (index, mode, key, pin, digest(raw), digest(read(room/"runs/job/manifest.json"))),
                    "checkpoint drift")
            verify(room, raw, mode)
            continue
        require(not room.exists() and not room.is_symlink(), "preserve interrupted job")
        times = []
        stats = produce(room, raw, mode, times=times) if mode in ARMS or mode in ("openlab","retrywhole","omittrial","isolateunit","tracepair","comparetrial","assembleunits","reprobe","exemplify","keepunit","sharedrule","usecurrent","renewlong","recombine","comparelong","learnlong","planonly","observedpair","replan","rebasefacts","testinput","construct","toolroom","derive","atelier","synthesize","translate","effective","refine","groundcase","constructive","compactcase","progressive","reconstruct","shortcircuit","factor","sharedcase","pivot","relay","fullview","steer","graft","bound","reinvest","varylab","catalog","modeling","relational","carry","composefacts","recompose","purpose","respond","outcome","retaintext","sharedtext","redirectuse","audiencefirst","readback","deliveronly","whole","fork","crosscheck","anticipate","parallelview","roam","rederive","grounded","measure","module","common","retire","reframe","relink","roomier","foothold","sustain","resample","accumulate","isolate","discover","occlude","longtrial","exhibit","spacious","pieces","weave","recover","frontier","amend","outline","relate","deduce","recount","align","ladder") else produce(room, raw, mode)
        start = monotonic_ns()
        require(encode(verify(room, raw, mode)) == encode(stats), "live verification mismatch")
        end = monotonic_ns()
        meter = dict(sequence=index, mode=mode, key=key, cohort=pin, attachment=digest(raw),
                     production_ns=start-begin, verification_ns=end-start, elapsed_ns=end-begin,
                     cpu_ns=cpu()-ticks, manifest=digest(read(room/"runs/job/manifest.json")))
        if times:
            meter["trial_ns"] = [n-begin for n in times]
        save_new(root/mode/(key+".json"), encode(meter))
        print(index, mode, key, stats["status"], stats["calls"], meter["elapsed_ns"], flush=True)
    require(cohort(source, modes) == (pin, orders), "cohort drift")
    save_new(root/"campaign.json", encode(dict(protocol=PROTOCOL, cohort=pin, modes=modes)))


if __name__ == "__main__":
    source = Path(sys.argv[1])
    from cpe.plant import decode
    require(sys.argv[3:] in ([], ["--resume"]), "unknown option")
    run(source, Path(sys.argv[2]), decode(read(source/"manifest.json"))["modes"],
        resume=bool(sys.argv[3:]))
