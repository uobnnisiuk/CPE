"""Reseal forged working evidence on temporary copies; require the original run to replay."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from bench_playbook import cohort, extract
from challenge_studio import exercise, reject
from cpe.plant import audit, decode, digest, encode, read, require
from cpe.studio.runtime import verify


def run(source, records):
    outcomes = exercise(source,records)
    modes = decode(read(source/"manifest.json"))["modes"]
    _,orders = cohort(source,modes)
    for mode in modes:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/mode
            extract(read(records/(mode+".zip")),root,orders)
            for key, order in orders.items():
                room = root/key
                job = room/"runs/job"
                original = read(job/"g3.json")
                doc = decode(original)
                if not doc["material"]:
                    continue
                seal = audit(job)
                before = verify(room,order,mode)
                material = doc["material"]
                if any(n["kind"]=="effect" for n in material["trial_graph"]["nodes"].values()):
                    effect = next(n for n in material["trial_graph"]["nodes"].values() if n["kind"]=="effect")
                    effect["value"]["changed"] = not effect["value"]["changed"]
                    target = "adopted change"
                elif "trace" in material["attempts"][0]:
                    material["attempts"][0]["trace"]["passed"].append(0)
                    target = "public conditions"
                else:
                    nodes = material["trial_graph"]["nodes"]
                    target = next(k for k in ("comparison","binding","application","formulation","replacement","use","change","distance","aim","assembly-use","connection","fragments",
                                               "projection","action","scope","candidate")
                                  if any(n["kind"]==k for n in nodes.values()))
                    next(n for n in nodes.values() if n["kind"]==target)["value"] = "substitution"
                forged = encode(doc)
                (job/"g3.json").write_bytes(forged)
                (job/"manifest.json").write_bytes(encode({**seal,"g3.json":digest(forged)}))
                audit(job)
                reason = reject(lambda:verify(room,order,mode), "studio ledger drift")
                (job/"g3.json").write_bytes(original)
                (job/"manifest.json").write_bytes(encode(seal))
                require(verify(room,order,mode)==before,"changed decision")
                outcomes[mode] = dict(order=key,target=target,rejected=reason,restored=True)
                break
    return outcomes


if __name__=="__main__":
    era = sys.argv[1]
    require(era in ("e100","e101","e102","e103","e104","e105","e106","e107","e108","e109","e110","e111","e112","e113","e114","e115","e116","e117","e118","e119","e121","e122","e123","e124","e125","e126","e127","e128","e129","e130","e131","e132","e133","e134","e135","e136","e137","e138","e139","e140","e141","e142","e143","e144","e145","e146","e147","e148","e149","e150","e151","e152","e153","e154","e155","e156","e157","e158","e159","e160","e161","e162","e163","e164","e165","e166","e167","e168","e169","e170","e171","e172","e173","e174","e175","e176","e177","e179","e180","e182","e183","e184","e186","e187","e189","e190","e191","e193","e196","e200","e202","e203","e205","e206","e208","e209","e210","e212","e213","e215","e216","e218","e220","e222","e224","e226","e228","e230","e232","e234","e236","e238","e239","e241","e243","e245","e247","e249","e251","e253","e255","e257","e259","e261","e263","e265","e267","e269","e271","e273"),"cohort")
    sys.stdout.buffer.write(encode(run(Path("examples")/era,Path("records")/era)))
