"""Rebuild post-production statistics at each release. Never repeat an inference."""
import os
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys


def check(era, private=None):
    if era not in ("e121","e122","e123","e124","e125","e126","e127","e128","e129","e130","e131","e132","e133","e134","e135","e136","e137","e138","e139","e140","e141","e142","e143","e144","e145","e146","e147","e148","e149","e150","e151","e152","e153","e154","e155","e156","e157","e158","e159","e160","e161","e162","e163","e164","e165","e166","e167","e168","e169","e170","e171","e172","e173","e174","e175","e176","e177","e178","e179","e180","e181","e182","e183","e184","e185","e186","e187","e188","e189","e190","e191","e192","e193","e194","e195","e196","e197","e198","e199","e200","e201","e202","e203","e204","e205","e206","e207","e208","e209","e210","e211","e212","e213","e214","e215","e216","e217","e218","e219","e220","e221","e222","e223","e224","e225","e226","e227","e228","e229","e230","e231","e232","e233","e234","e235","e236","e237","e238","e239","e240","e241","e242","e243","e244","e245","e247","e249","e251","e253","e255","e257","e259","e261","e263","e265","e267","e269","e271","e273","e272","e254","e256","e258","e260","e262","e264","e266","e268","e270","e252","e246","e248","e250","e274","e275","e276","e277","e278","e279","e280","e281","e282","e283","e284","e285","e286","e287","e288","e289","e290","e291"):
        raise ValueError(era)
    tag = "cpe-"+era+"-v1"
    print(tag,flush=True)
    with TemporaryDirectory() as tmp:
        blob = run(["git","archive","refs/tags/"+tag],stdout=-1,check=True).stdout
        run(["tar","-xf","-"],cwd=tmp,check=True,input=blob)

        if era=="e234":
            # G1 pins all source bytes, including the symbol-table adapter.
            # Restore the exact frozen 3.12 production file in the disposable copy.
            from hashlib import sha256
            path = "cpe/studio/binding.py"
            frozen = "ff96bd1388aa6156645fbb77a19c77fc3001c7e1"
            target = Path(tmp)/path
            original = run(["git","show",frozen+":"+path],stdout=-1,check=True).stdout
            if (sha256(target.read_bytes()).hexdigest()!="08bbdce1afb9d097ee2e5d229590b60a3682930d0b74597bec4ba1d14a307639"
                    or sha256(original).hexdigest()!="162a882b7263f22e2907bdb4b98760d2710d384b2af0fc2ed39eae9604f246cf"):
                raise ValueError("unexpected E234 source history")
            target.write_bytes(original)

        def execute(*args):
            return run(["python3","-B",*args],cwd=tmp,check=True,stdout=-1).stdout

        destination = Path(tmp)/"records"/era
        controls = [private/era] if private else []
        exams = [private/era/"exam"] if private else []
        if era=="e291":
            execute("study_intake291.py")
            print(execute("studio_evidence.py","check",Path("examples")/era,destination,
                          *exams).decode().strip(), flush=True)
            # Replay older policies with their own pinned implementation. Only the
            # immutable input registry was added to that tree in the trial.
            with TemporaryDirectory() as old:
                build = "43fb27be4777e4f3fbdbd6c52955a423cfc58654"
                archive = run(["git","archive",build],stdout=-1,check=True).stdout
                run(["tar","-xf","-"],cwd=old,check=True,input=archive)
                sealed = [private/era/"baseline/exam"] if private else []
                run(["python3","-B","studio_evidence.py","check",Path(tmp)/"examples/e291/baseline",
                     destination/"baseline", *sealed],cwd=old, check=True)
            if execute("study_audit291.py")!=(destination/"comparison.json").read_bytes():
                raise ValueError("changed draft audit or use")
            print("Verified historical material, comparison and downstream decision.",flush=True)
            return
        if era in ("e285","e286","e287","e288","e289","e290"):
            print(execute("studio_evidence.py","check",Path("examples")/era,destination,
                          *exams).decode().strip(),flush=True)
            if era=="e290":
                result = execute("study_priority290.py")
            elif era=="e289":
                result = execute("study_count289.py",era)
            elif era=="e288":
                result = execute("study_use288.py","--check-use")
            else:
                result = execute("study_writer287.py") if era=="e287" else execute("study_measures285.py",era)
            if result!=(destination/"comparison.json").read_bytes():
                raise ValueError("changed scope or measurement")
            print("Verified trial, scope and acceptance.",flush=True)
            return
        if era=="e284":
            for sub in ("", "transfer"):
                registry = [private/era/sub/"exam"] if private else []
                print(execute("studio_evidence.py","check",Path("examples")/era/sub,
                              destination/sub,*registry).decode().strip(), flush=True)
            if execute("study_review284.py")!=(destination/"comparison.json").read_bytes():
                raise ValueError("measurement or delivery drift")
            execute("study_feedback282.py")
            # Use only the preparation operation. Studio replays stay on their own tags.
            execute("-c", "from study_review282 import check_population; check_population()")
            print("Verified E284 populations, studies and assessment chain.", flush=True)
            return
        if era=="e283":
            src = Path("examples")/era
            print(execute("studio_evidence.py","check",src,destination,*exams).decode().strip(),flush=True)
            if execute("study_use283.py")!=(destination/"use.json").read_bytes():
                raise ValueError("different investment, product, or use")
            if private and execute("calibrate_library.py",src,*exams)!=(destination/"calibration.json").read_bytes():
                raise ValueError("calibration")
            if private and execute("study_limits283.py", *exams)!=(destination/"limits.json").read_bytes():
                raise ValueError("secondary measurements")
            if execute("study_layout283.py")!=(destination/"layout.json").read_bytes():
                raise ValueError("public comparison")
            if private and execute("study_layout283.py",*exams)!=(destination/"layout-score.json").read_bytes():
                raise ValueError("assisted comparison")
            print("Verified E283 production and downstream use.",flush=True)
            return
        if era=="e282":
            execute("study_feedback282.py")
            for sub in ("", "allocated"):
                registry = [private/era/sub/"exam"] if private else []
                print(execute("studio_evidence.py","check",Path("examples")/era/sub,
                              destination/sub,*registry).decode().strip(), flush=True)
            if execute("study_review282.py")!=(destination/"comparison.json").read_bytes():
                raise ValueError("measurement or delivery drift")
            print("Verified E282 matched study and assessment chain.", flush=True)
            return
        if era=="e280":
            checks = dict(cost=["study_report280.py","report",destination],
                          sites=["study_sites280.py"],scope=["study_scope280.py"])
            if private:
                checks["cost-score"] = [*checks["cost"],private]
                checks["scope-score"] = ["study_scope280.py",private]
                checks["delta-score"] = ["study_delta276.py",private,era]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E280 retained parts, probes, continuations and costs.",flush=True)
            return
        if era=="e278":
            checks = dict(cost=["study_report276.py","report",destination],
                          contract=["study_contract278.py"],guard=["study_guard278.py"],scope=["study_scope278.py"])
            if private:
                checks["cost-score"] = [*checks["cost"],private]
                checks["scope-score"] = ["study_scope278.py",private]
                checks["delta-score"] = ["study_delta276.py",private,era]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E278 information contracts, unchanged paths, continuations and costs.",flush=True)
            return
        if era in ("e277","e279"):
            scope = "study_scope"+era[1:]+".py"
            checks = dict(cost=["study_report276.py","report",destination], scope=[scope])
            for part in [Path("."),*(destination/"forks").glob("*")]:
                rel = part.relative_to(destination) if part.is_absolute() else part
                print(execute("studio_evidence.py","check",Path("examples")/era/rel,destination/rel,*exams).decode().strip())
            if private:
                checks["cost-score"] = [*checks["cost"],private]
                checks["scope-score"] = [scope,*exams]
                checks["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print(f"Verified {era.upper()} opportunities, costs and continuations.",flush=True)
            return
        if era=="e276":
            checks = dict(cost=["study_report276.py","report",destination],
                          signals=["study_signals276.py"],guard=["study_guard276.py"],scope=["study_scope276.py"])
            if private:
                checks["cost-score"] = [*checks["cost"],private]
                checks["delta-score"] = ["study_delta276.py",private]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E276 early duties, unchanged paths, continuations and costs.",flush=True)
            return
        if era in ("e275","e281"):
            script = "study_unseen281.py" if era=="e281" else "study_compare274.py"
            checks = dict(cost=[script,"report",destination])
            if era=="e281":
                checks["scope"] = ["study_scope281.py"]
                if private:
                    checks["scope-score"] = ["study_scope281.py",*exams]
            for part in [Path("."),*(destination/"forks").glob("*")]:
                rel = part.relative_to(destination) if part.is_absolute() else part
                print(execute("studio_evidence.py","check",Path("examples")/era/rel,destination/rel,*exams).decode().strip())
            if private:
                checks["cost-score"] = [*checks["cost"],*exams]
                checks["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print(f"Verified {era.upper()} opportunities, costs and continuations.",flush=True)
            return
        if era=="e274":
            checks = dict(cost=["study_compare274.py","report",destination])
            checks.update(paths=["study_paths274.py"],peer=["study_peer274.py"])
            # Historical reproduction is assessed only after the new records are sealed.
            execute("-c", """
from pathlib import Path
from cpe.plant import decode,read,require,version
from study_outcome import receipts
from study_location263 import fingerprint
r = Path('records')
_,old,c = receipts(r/'e251','baseretuneb','q2')
_,base,d = receipts(r/'e274','baseretuneb','q2')
_,trial,e = receipts(r/'e274/forks/q2','baseanchorb','q2')
prior = decode(read(r/'e272/live.json'))['251-q2-baseretuneb']
require(old['current']==base['current'] and version(trial)==prior['material']
        and list(map(fingerprint,c))==list(map(fingerprint,d))
        and list(map(fingerprint,prior['calls']))==list(map(fingerprint,e)),'different historical course')
""")
            if private:
                exam = private/"e251"/"exam"
                checks.update({"cost-score":[*checks["cost"],exam],"peer-score":["study_peer274.py",exam]})
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E274 opportunities, costs and continuations.",flush=True)
            return
        if era=="e272":
            checks = dict(margin=["study_margin272.py"],use=["study_use272.py"],
                other=["study_workpiece272.py","check",destination/"other.json"])
            if private:
                checks["use-score"] = ["study_use272.py",private]
                checks["other-score"] = ["study_workpiece272.py","score",destination/"other.json",private]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E272 workpiece choices, admission and costs.",flush=True)
            return
        if era=="e270":
            checks = dict(panel=["study_route270.py"],basis=["study_basis270.py"],flow=["study_flow270.py"])
            if private:
                checks["flow-score"] = ["study_flow270.py",private]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E270 commission scope, assembly and use.",flush=True)
            return
        if era=="e268":
            original = destination.parent/"e267"
            if execute("study_plain267.py","check",original/"plain.json")!=(original/"plain-check.json").read_bytes():
                raise ValueError("ordinary E267 replay")
            checks = dict(window=["study_window268.py"],
                          conditions=["cross_conditions268.py","check",destination/"conditions.json"],
                          choice=["study_choice268.py"])
            if private:
                checks["choice-score"] = ["study_choice268.py",private]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E268 matched commissions, retention, and order-level selection.",flush=True)
            return
        if era=="e266":
            checks = dict(scope=["study_scope266.py"],omit=["study_omit266.py"])
            if private:
                checks["omit-score"] = ["study_omit266.py",private]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E266 retained duties, matched opportunities and scope contrasts.",flush=True)
            return
        if era=="e264":
            checks = dict(access=["study_access264.py"])
            for key in ("pair","known"):
                name = "cross_"+key+"264.py"
                record = destination/(key+".json")
                checks[key] = [name,"check",record]
                if private:
                    checks[key+"-score"] = [name,"assess",record,private]
            for key in ("expose","coupled","branch","span"):
                name = "study_"+key+"264.py"
                checks[key] = [name]
                if private:
                    checks[key+"-score"] = [name,private]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E264 observations, matched replays and four-way comparisons.",flush=True)
            return
        if era=="e262":
            checks = dict(scan=["study_cause262.py"],opportunity=["study_opportunity262.py"])
            for key in ("site","fresh","retry","evidence"):
                name = "cross_"+key+"262.py"
                record = destination/(key+".json")
                checks[key] = [name,"check",record]
                if private:
                    checks[key+"-score"] = [name,"assess",record,private]
            if private:
                checks["scan-score"] = ["study_cause262.py",private]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E262 site, intervention, remake and historical opportunities.",flush=True)
            return
        if era=="e260":
            checks = {"screen":["study_relations260.py"]}
            checks["risk"] = ["study_risk260.py"]
            for script,keys in (("cross_symmetry260.py",("pilot","pairs")),
                                ("cross_freedom260.py",("freedom","ground"))):
                for key in keys:
                    checks[key] = [script,"check",destination/(key+".json"),key]
            repair = destination/"repair.json"
            checks["repair"] = ["cross_repair260.py","check",repair]
            if private:
                checks["repair-score"] = ["cross_repair260.py","assess",repair,private/"e259/exam"]
                checks["risk-score"] = ["study_risk260.py",private]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E260 hypotheses, public contrasts and assisted retry.",flush=True)
            return
        if era=="e258":
            checks = dict(slots=["study_slots258.py"],screen=["study_scope258.py"],
                          revisit=["study_revisit258.py"])
            for variant in ("scope","omit"):
                trial = destination/(variant+".json")
                checks[variant] = ["cross_scope258.py","check",trial,variant]
            if private:
                checks["revisit-score"] = ["study_revisit258.py",private]
                checks["propagation"] = ["study_scope258.py",private/"e257"/"exam"]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E258 archived opportunities, blind questions and matched retries.",flush=True)
            return
        if era=="e256":
            checks = {"sharing":["study_share256.py"]}
            if private:
                checks["sharing-score"] = ["study_share256.py",private]
            for key,source in (("commission","e255"),("selection","e247")):
                script = "cross_"+key+"256.py"
                trial = destination/(key+".json")
                checks[key] = [script,"check",trial]
                if private:
                    checks[key+"-score"] = [script,"assess",trial,private/source/"exam"]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E256 shared output trials, selection and exact replays.",flush=True)
            return
        if era=="e254":
            checks = {"receiver":["study_receiver254.py"],"loss":["study_loss254.py"]}
            if private:
                checks["receiver-score"] = ["study_receiver254.py",private]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E254 fixed-prefix replay and historical loss analysis.",flush=True)
            return
        if era=="e252":
            trial = destination/"shared.json"
            checks = {"shared":["cross_shared252.py","check",trial],
                      "retention":["study_retention252.py"],
                      "review":["study_review252.py"],
                      "scope":["study_scope252.py"]}
            if private:
                checks["shared-score"] = ["cross_shared252.py","assess",trial,private]
            for name,args in checks.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError(name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E252 observation, regrouping and historical coverage.",flush=True)
            return
        if era=="e250":
            trial = destination/"notice.json"
            if execute("cross_notice250.py","check",trial)!=trial.read_bytes():
                raise ValueError("first commissions")
            execute("check_notice250.py")
            if execute("study_cycles250.py")!=(destination/"cycles.json").read_bytes():
                raise ValueError("known duty path")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E250 paired commissioning records and conditional replay.",flush=True)
            return
        if era=="e248":
            inputs = destination/"trials.json"
            if execute("cross_assignment248.py","check",inputs)!=inputs.read_bytes():
                raise ValueError("changed trials or selection")
            if execute("study_assignment248.py")!=(destination/"dispatch.json").read_bytes():
                raise ValueError("changed duties or frozen controls")
            if private and execute("cross_assignment248.py","assess",inputs,private)!=(
                    destination/"scores.json").read_bytes():
                raise ValueError("changed independent outcomes")
            comparison = destination/"writing.json"
            if execute("cross_writing248.py","check",comparison)!=comparison.read_bytes():
                raise ValueError("changed passage or responsibility")
            if execute("study_writing248.py","check",destination)!=(destination/"readings.json").read_bytes():
                raise ValueError("disconnected document review")
            proposal = destination/"preserve.json"
            if execute("cross_preserve248.py","check",proposal)!=proposal.read_bytes():
                raise ValueError("changed known production")
            if private and execute("cross_preserve248.py","assess",proposal,private)!=(
                    destination/"preserve-score.json").read_bytes():
                raise ValueError("changed preservation result")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E248 assignments, order-level selection and matched writing trials.",flush=True)
            return
        if era=="e246":
            inputs = destination/"known.json"
            if execute("cross_role246.py","check",inputs)!=inputs.read_bytes():
                raise ValueError("changed responsibility comparison")
            if execute("study_handoff246.py")!=(destination/"dispatch.json").read_bytes():
                raise ValueError("changed handoff or archived control")
            if private and execute("cross_role246.py","assess",inputs,private)!=(
                    destination/"scores.json").read_bytes():
                raise ValueError("changed independent outcomes")
            comparison = destination/"removed.json"
            if execute("cross_minimum246.py","check",comparison)!=comparison.read_bytes():
                raise ValueError("changed presentation contrast")
            if private and execute("cross_minimum246.py","assess",comparison,private)!=(
                    destination/"removed-score.json").read_bytes():
                raise ValueError("changed presentation outcomes")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified matched preconditions, handoffs and baseline replays.",flush=True)
            return
        if era=="e244":
            inputs = destination/"trials.json"
            if execute("cross_method244.py","check",inputs)!=inputs.read_bytes():
                raise ValueError("changed examples or selection")
            if execute("study_methods244.py")!=(destination/"methods.json").read_bytes():
                raise ValueError("changed use of prior work")
            if private and execute("cross_method244.py","assess",inputs,private)!=(
                    destination/"scores.json").read_bytes():
                raise ValueError("changed post-selection outcomes")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            swap = destination/"swap.json"
            if execute("cross_swap244.py","check",swap)!=swap.read_bytes():
                raise ValueError("changed exchanges")
            if private and execute("cross_swap244.py","assess",swap,private)!=(
                    destination/"swap-score.json").read_bytes():
                raise ValueError("changed paired scores")
            print("Verified matched examples, use conditions and public selection.",flush=True)
            return
        if era=="e242":
            for name,script in (("trials","cross_conditions242.py"),("ready","cross_ready242.py")):
                inputs = destination/(name+".json")
                if execute(script,"check",inputs)!=inputs.read_bytes():
                    raise ValueError("changed commissions or processing conditions")
            if private and execute("cross_ready242.py","assess",destination,private)!=(
                    destination/"scores.json").read_bytes():
                raise ValueError("changed independent scores")
            if execute("study_routes242.py")!=(destination/"routes.json").read_bytes():
                raise ValueError("changed choices or selection")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E242 search, selection, follow-up and matched bookings.",flush=True)
            return
        if era=="e240":
            inputs = destination/"questions.json"
            if execute("cross_question240.py","check",inputs)!=inputs.read_bytes():
                raise ValueError("changed question or response")
            if private and execute("cross_question240.py","assess",inputs,private)!=(
                    destination/"questions-score.json").read_bytes():
                raise ValueError("changed independent scores")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            if execute("study_routes240.py")!=(destination/"routes.json").read_bytes():
                raise ValueError("changed recorded choices")
            if execute("study_distinction240.py",inputs)!=(destination/"distinction.json").read_bytes():
                raise ValueError("changed scope comparison")
            print("Verified E240 matched inputs and public outcomes of twelve real commissions.",flush=True)
            return
        if era=="e237":
            for name,program in (("known","chain"),("scope","scope"),("origin","origin"),
                                 ("domain","domain"),("neighbors","neighbors")):
                argv = ["study_"+program+"237.py"]
                if private and name in ("known","scope"):
                    argv.extend([destination/(name+".json"),private])
                    name += "-score"
                if execute(*argv)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E237 recorded prefixes, relation sources, dependencies and scope.",flush=True)
            return
        if era=="e235":
            for label,program in (("known","study_context235.py"),("ablation","study_ablation235.py"),("window","study_window235.py")):
                argv = [program]
                if private:
                    argv.extend([destination/(label+".json"),private])
                name = label+"-score" if private else label
                if execute(*argv)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            if execute("study_domain235.py")!=(destination/"domain.json").read_bytes():
                raise ValueError("changed domain comparison")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E235 intervention timing, donor removal and receiving context.",flush=True)
            return
        if era=="e233":
            for label,program in (("known","study_reclaim233.py"),("margin","study_margin233.py")):
                argv = [program]
                if private:
                    argv.extend([destination/(label+".json"),private])
                name = label+"-score" if private else label
                if execute(*argv)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E233 matched prefixes, screened proposals and retained closures.",flush=True)
            return
        if era=="e231":
            scripts = dict(focus=["study_focus231.py"],visibility=["study_visibility231.py"],
                           preserve=["study_preserve231.py"],difference=["study_difference231.py"],
                           prefix=["study_prefix231.py"],retention=["study_retention231.py"])
            scripts["prefix-check"] = ["study_prefix231.py",destination/"prefix.json"]
            if private:
                for name in ("visibility","retention"):
                    scripts[name+"-score"] = ["study_"+name+"231.py",destination/(name+".json"),private]
            for name,argv in scripts.items():
                if execute(*argv)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E231 observations, matched requests and retained products.",flush=True)
            return
        if era=="e229":
            branches = destination/"branches.json"
            context = destination/"context.json"
            scripts = dict(preservation=["study_preservation229.py"],
                           branches=["cross_accumulate229.py","check",branches],
                           context=["cross_context229.py","check",context])
            if private:
                scripts["preservation-score"] = ["study_preservation229.py",destination/"preservation.json",private]
                scripts["branches-score"] = ["cross_accumulate229.py","assess",branches,private]
                scripts["context-score"] = ["cross_context229.py","assess",context,private]
            for name,argv in scripts.items():
                if execute(*argv)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E229 historical opportunities, accumulated products and continuations.",flush=True)
            return
        if era=="e227":
            known = destination/"known.json"
            root = destination.parent/"e226"
            continuation = destination/"continuation.json"
            scripts = dict(known=["cross_subject227.py","check",known],
                           opportunity=["study_opportunity227.py"],
                           use=["study_use227.py"],
                           preservation=["study_preservation227.py"],
                           continuation=["cross_continue227.py","check",continuation],
                           transfer=["study_transfer227.py",root])
            if private:
                exam = private/"e226"/"exam"
                scripts["continuation-score"] = ["cross_continue227.py","assess",continuation,private]
                scripts["known-score"] = ["cross_subject227.py","assess",known,exam]
                scripts["transfer-score"] = ["study_transfer227.py",root,exam]
            for name,argv in scripts.items():
                if execute(*argv)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified E227 matched calls, incumbent replays and public transfer attempts.",flush=True)
            return
        if era=="e225":
            scripts = {
                "known": ["study_allocation225.py"],
                "witness": ["cross_witness225.py"],
                "withdraw": ["cross_slot225.py"],
            }
            for name,command in scripts.items():
                path = destination/(name+".json")
                tail = [era,path] if name=="withdraw" else [path]
                if execute(*command,"check",*tail)!=path.read_bytes():
                    raise ValueError("changed "+name)
                if private:
                    exam = private/("e224" if name=="witness" else "e222")/"exam"
                    if execute(*command,"assess",*tail,exam)!=(destination/(name+"-score.json")).read_bytes():
                        raise ValueError("changed "+name+" grades")
            if execute("study_retention225.py")!=(destination/"retention.json").read_bytes():
                raise ValueError("changed retention replay")
            if private and execute("study_retention225.py",private/"e222"/"exam")!=(destination/"retention-score.json").read_bytes():
                raise ValueError("changed retention grades")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified known controls, counterexamples, activity choices and retention.",flush=True)
            return
        if era=="e223":
            for name,script in (("direct","cross_part223.py"),("start","cross_start223.py")):
                path = destination/(name+".json")
                if execute(script,"check",path)!=path.read_bytes():
                    raise ValueError("changed "+name)
                if private:
                    exam = private/"e222"/"exam"
                    if execute(script,"assess",path,exam)!=(destination/(name+"-score.json")).read_bytes():
                        raise ValueError("changed "+name+" grades")
            if private and execute("study_disagreement223.py",exam)!=(destination/"disagreement.json").read_bytes():
                raise ValueError("changed disagreement")
            if execute("study_prefix223.py")!=(destination/"prefix.json").read_bytes():
                raise ValueError("changed order-local reuse")
            if execute("study_partition222.py")!=Path(tmp,"records/e222/partition.json").read_bytes():
                raise ValueError("changed segmentation")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified paired component production, initial slot and archived segmentation.",flush=True)
            return
        if era=="e221":
            model = destination/"model.json"
            scripts = dict(model=["cross_reference221.py","check",model],
                           states=["study_states221.py"],expiry=["study_expiry221.py",model],
                           sensitivity=["study_sensitivity221.py",model],shrink=["study_shrink221.py",model])
            for name,args in scripts.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified check generation, calibration, state covers and isolated counterexamples.",flush=True)
            return
        if era=="e219":
            owners = destination/"owners.json"
            scripts = dict(owners=["cross_owner219.py","check",owners],
                           reuse=["study_reapply219.py"],connect=["study_connect219.py"])
            if private:
                scripts["owners-score"] = ["cross_owner219.py","assess",owners,private/"e218"/"exam"]
                scripts["reuse-score"] = ["study_reapply219.py",private]
                scripts["connect-score"] = ["study_connect219.py",private]
            for name,args in scripts.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified alternative scopes, device controls and archived replay. No releases.",flush=True)
            return
        if era=="e217":
            pairs = destination/"pairs.json"
            scripts = dict(state=["study_retention217.py","state"],
                           behavior=["study_retention217.py","behavior"],
                           replay=["study_delay217.py"],suffix=["study_suffix217.py"],
                           bounds=["study_bounds217.py"],pairs=["cross_delay217.py","check",pairs])
            if private:
                for test in ("state","behavior"):
                    scripts[test+"-score"] = ["study_retention217.py",test,private]
                scripts["replay-score"] = ["study_suffix217.py",private]
                scripts["bounds-score"] = ["study_bounds217.py",private]
                scripts["pairs-score"] = ["cross_delay217.py","assess",pairs,private]
            for name,args in scripts.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified delayed effects, workshop replay and matched local repairs. No releases.",flush=True)
            return
        if era=="e214":
            source = destination/"expect.json"
            if execute("cross_expect214.py","check",source)!=source.read_bytes():
                raise ValueError("changed predictions or labels")
            if private and execute("cross_expect214.py","assess",source,private)!=(destination/"expect-score.json").read_bytes():
                raise ValueError("changed independent observations")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified independent predictions and position controls. No releases.",flush=True)
            return
        if era=="e211":
            scripts = dict(witness=["study_witness211.py"],chain=["study_chain211.py"])
            for test in ("capacity","slot"):
                command = "cross_"+test+"211.py"
                source = destination/(test+".json")
                scripts[test] = [command,"check",source]
                if private:
                    scripts[test+"-score"] = [command,"assess",source,private]
            if private:
                scripts["chain-score"] = ["study_chain211.py",private]
            for name,args in scripts.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified device comparisons, interventions and observations. No releases.",flush=True)
            return
        if era=="e207":
            calls = destination/"projection.json"
            scripts = dict(projection=["cross_projection207.py","check",calls],
                           plans=["study_bridge207.py"],span=["study_span207.py"])
            if private:
                scripts["projection-score"] = ["cross_projection207.py","assess",calls,private]
                scripts["assessment"] = ["study_bridge207.py",destination/"plans.json",private]
                scripts["span-score"] = ["study_span207.py",destination/"span.json",private]
            for name,args in scripts.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified consumer generation, zeroed supplier, shape and span. No releases.",flush=True)
            return
        if era=="e204":
            scripts = dict(plans=["study_salvage204.py"],supply=["study_supply204.py"],
                           probes=["study_controls204.py"])
            if private:
                scripts["assessment"] = ["study_salvage204.py",destination/"plans.json",private]
            for name,args in scripts.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified supply, reconnection, transfer and diagnostic controls. No releases.",flush=True)
            return
        if era=="e201":
            execute("inspect_transfer201.py","check",destination/"equipment.json")
            if execute("audit_transfer201.py",destination/"equipment.json")!=(destination/"audit.json").read_bytes():
                raise ValueError("independent coordinate drift")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified fixture transfer and hold controls without CAD. No releases.",flush=True)
            return
        if era=="e199":
            sessions = destination/"sessions.json"
            if execute("cross_fold199.py","check",sessions)!=sessions.read_bytes():
                raise ValueError("different scan diagnosis")
            fixed = destination/"fixed.json"
            if execute("cross_fold199.py","check-bound",fixed)!=fixed.read_bytes():
                raise ValueError("different fixed outputs")
            if private and execute("study_fold199.py",fixed,private)!=(destination/"bound.json").read_bytes():
                raise ValueError("different fixed results")
            if execute("support_state199.py")!=(destination/"support.json").read_bytes():
                raise ValueError("different supported controls")
            if private and execute("study_fold199.py",sessions,private)!=(destination/"scores.json").read_bytes():
                raise ValueError("different scan results")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified scan diagnosis and supported controls. No releases.",flush=True)
            return
        if era=="e198":
            sessions = destination/"sessions.json"
            if execute("cross_action198.py","check",sessions)!=sessions.read_bytes():
                raise ValueError("different change decisions")
            if private and execute("study_action198.py",sessions,private)!=(destination/"scores.json").read_bytes():
                raise ValueError("different action results")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified the action diagnosis. No releases.",flush=True)
            return
        if era=="e197":
            equipment = destination/"equipment.json"
            execute("inspect_export197.py","check",equipment)
            if execute("cross_handoff197.py","check",equipment,destination/"choices.json")!=(
                    destination/"handoff.json").read_bytes():
                raise ValueError("different defaults or readback")
            if execute("study_default197.py",equipment)!=(destination/"resolution.json").read_bytes():
                raise ValueError("changed evidence for the unit handoff")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified local export and retrieval. No CAD or hardware needed.",flush=True)
            return
        if era=="e195":
            selection = destination/"selection.json"
            if execute("cross_need195.py","check",selection)!=selection.read_bytes():
                raise ValueError("different method lookup")
            if private and execute("study_need195.py",selection,private)!=(destination/"impact.json").read_bytes():
                raise ValueError("different downstream effects")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified bounded method lookup. No releases.",flush=True)
            return
        if era=="e194":
            sessions = destination/"sessions.json"
            if execute("cross_demand194.py","check",sessions)!=sessions.read_bytes():
                raise ValueError("different demand study")
            if private and execute("study_demand194.py",sessions,private)!=(
                    destination/"transfer.json").read_bytes():
                raise ValueError("different retained conditions")
            titles = destination/"titles.json"
            if execute("cross_titles194.py","check",titles)!=titles.read_bytes():
                raise ValueError("changed title study")
            if private and execute("cross_titles194.py","assess",titles,private)!=(
                    destination/"branches.json").read_bytes():
                raise ValueError("different uniform reading")
            if private and execute("study_limits194.py",private)!=(destination/"limits.json").read_bytes():
                raise ValueError("different feasible actions")
            repeat = destination/"repeat.json"
            if execute("cross_repeat194.py","check",repeat)!=repeat.read_bytes():
                raise ValueError("different seed replication")
            if private and execute("cross_repeat194.py","assess",repeat,private)!=(
                    destination/"repeat-check.json").read_bytes():
                raise ValueError("different seed replication measurements")
            execute("inspect_cli194.py","check",destination/"equipment.json")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified paired reading and capability preflight. No releases.",flush=True)
            return
        if era=="e192":
            pilot = destination/"pilot.json"
            if execute("cross_prepare192.py","check",pilot)!=pilot.read_bytes():
                raise ValueError("changed acquisition pilot")
            if private and execute("cross_prepare192.py","assess",pilot,private/"e190"/"exam")!=(
                    destination/"pilot-check.json").read_bytes():
                raise ValueError("changed pilot assessment")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified paired preparation pilot. No releases.",flush=True)
            return
        if era=="e188":
            if private and execute("study_composition188.py",private)!=(destination/"composition.json").read_bytes():
                raise ValueError("different post-seal composition")
            trial = destination/"trial.json"
            if execute("cross_contract188.py","check",trial)!=trial.read_bytes():
                raise ValueError("different contract challenges")
            if private:
                if execute("cross_contract188.py","assess",trial,private)!=(
                        destination/"trial-check.json").read_bytes():
                    raise ValueError("different held-out outcomes")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified known contract challenges. No releases.",flush=True)
            return
        if era=="e185":
            trial = destination/"trial.json"
            if execute("cross_forward185.py","check",trial)!=trial.read_bytes():
                raise ValueError("different forward calculations")
            if private:
                if execute("cross_forward185.py","assess",trial,private/"e184"/"exam")!=(
                        destination/"trial-check.json").read_bytes():
                    raise ValueError("different held-out outcomes")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified known forward calculations. No releases.",flush=True)
            return
        if era=="e181":
            for filename,flags in (("cases",[]),("compact",["--compact"])):
                path = destination/(filename+".json")
                if execute("cross_candidates181.py","check",path,*flags)!=path.read_bytes():
                    raise ValueError("different candidate trial")
                if private:
                    expected = destination/(filename+"-check.json")
                    if execute("cross_candidates181.py","assess",path,private,*flags)!=expected.read_bytes():
                        raise ValueError("different candidate assessment")
            domain = "domain-check" if private else "domain"
            if execute("study_domain181.py",destination/"compact.json",*([private] if private else []))!=(
                    destination/(domain+".json")).read_bytes():
                raise ValueError("different bounded use tests")
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified two paired contract diagnostics. No releases.",flush=True)
            return
        if era=="e178":
            scripts = dict(pilot=["cross_instruction178.py","check",destination/"pilot.json"],
                           implementation=["study_instruction178.py",destination/"pilot.json"],
                           installed=["study_solver178.py"],
                           plot=["cross_representation178.py","check",destination/"plot"])
            if private:
                scripts["independent"] = ["study_instruction178.py",destination/"pilot.json",
                                          private/"e174"/"exam"]
            if os.environ.get("E178_Z3"):
                scripts["5.5.0"] = ["study_solver178.py","--wheel",
                                    Path(os.environ["E178_Z3"]).resolve(strict=True)]
            else:
                print("Optional alternate library omitted (E178_Z3 unset).",flush=True)
            for name, args in scripts.items():
                if execute(*args)!=(destination/(name+".json")).read_bytes():
                    raise ValueError("changed "+name)
            for v in ("312","314"):
                if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                    raise ValueError("missing regression")
            print("Verified diagnostic sessions and pilot runs. No releases.",flush=True)
            return
        print(execute("studio_evidence.py","check","examples/"+era,destination,*exams).decode().strip())
        if era not in ("e131","e132","e133","e134","e135","e136","e137","e138","e139","e140","e141","e142","e143","e144","e145","e146","e147","e148","e149","e150","e151","e152","e153","e154","e155","e156","e157","e158","e159","e160","e161","e162","e163","e164","e165","e166","e167","e168","e169","e170","e171","e172","e173","e174","e175","e176","e177","e179","e180","e182","e183","e184","e186","e187","e189","e190","e191","e193","e196","e200","e202","e203","e205","e206","e208","e209","e210","e212","e213","e215","e216","e218","e220","e222","e224","e226","e228","e230","e232","e234","e236","e238","e239","e241","e243","e245","e247","e249","e251","e253","e255","e257","e259","e261","e263","e265","e267","e269","e271","e273"):
            print(execute("cross_modeling.py","check",era,*controls).decode().strip())
        scripts = {"comparison":["study_freedom.py",destination],
                   "curve":["study_redesign.py",destination],
                   "workshop":["study_workshop.py",era],
                   "modeling":["study_modeling.py",era],
                   "challenges":["challenge_revision.py",era]}
        if era in ("e129","e130"):
            del scripts["modeling"]
            scripts["purpose"] = ["study_purpose.py",era]
            if era=="e129":
                scripts["history"] = ["study_trajectory129.py"]
            else:
                scripts["series"] = ["study_purpose.py","e129","e130"]
        if era=="e131":
            del scripts["modeling"]
            scripts["response"] = ["study_response.py"]
        if era=="e132":
            del scripts["modeling"]
            scripts["outcome"] = ["study_outcome.py"]
            scripts["overview"] = ["study_goal132.py"]
        if era in ("e133","e134","e135","e136","e137","e138","e139","e140","e141","e142","e143","e144","e145","e146","e147","e148","e149","e150","e151","e152","e153","e154","e155","e156","e157","e158","e159","e160","e161","e162","e163","e164","e165","e166","e167","e168","e169","e170","e171","e172","e173","e174","e175","e176","e177"):
            del scripts["modeling"]
            scripts["realization"] = ["study_realization.py",era]
        if private and era in ("e159","e138","e139","e141","e142","e144","e145","e146","e147","e149","e150","e151","e152","e157"):
            scripts["fidelity"] = ["study_fidelity.py",era,*exams]
            if era=="e144":
                scripts["coverage"] = ["study_finite.py",*exams]
            if era in ("e145","e146","e147","e149","e150","e151","e152","e157"):
                scripts["coverage"] = ["study_finite.py",*exams,era]
            if era in ("e141","e142"):
                scripts["ground"] = ["study_ground.py",era,*exams]
        if private and era=="e139":
            scripts["interrupted"] = ["study_interruption.py",private/era/"interrupted"]
        if era=="e144":
            scripts["series"] = ["study_series140.py","141","145"]
            if private:
                scripts["rejection"] = ["study_rejection.py",private]
        if era=="e145":
            scripts["series"] = ["study_series140.py","141","146"]
            scripts["diagnostic"] = ["cross_e145.py","check",destination/"counterfactual.json",*exams]
        if private and era=="e150":
            scripts["contract"] = ["study_contract150.py",private,"e146","e147","e149","e150"]
        if era=="e150":
            scripts["history"] = ["cross_relations.py","check",destination/"paired.json"]
            if private:
                scripts["history"].append(private)
            scripts["diagnostic"] = ["cross_e150.py","check",destination/"counterfactual.json"]
            if private:
                scripts["diagnostic"].append(private/"e149"/"exam")
        if era=="e157":
            scripts["series"] = ["study_series140.py","155","158"]
        if era in ("e152","e153","e157"):
            scripts["units"] = ["study_units152.py",era]
        if private and era=="e153":
            scripts["movement"] = ["study_movement153.py",*exams]
            scripts["previous"] = ["study_movement153.py",private/"e148"/"exam","e148"]
        if era=="e175":
            scripts["series"] = ["study_series140.py","174","176"]
            scripts["sourceuse"] = ["study_audience167.py",era]
        if era=="e174":
            scripts["series"] = ["study_series140.py","174","175"]
            scripts["observations"] = ["study_observation174.py","check",destination/"observations.json"]
            scripts["interaction"] = ["study_interaction174.py"]
            scripts["transfer"] = ["study_transfer174.py"]
            scripts["continuation"] = ["cross_continue174.py","check",destination/"continuation.json"]
            scripts["sibling"] = ["cross_sibling174.py","check",destination/"sibling.json"]
            if private:
                scripts["transfer-check"] = ["study_transfer174.py",*exams]
                scripts["continuation-check"] = ["cross_continue174.py","assess",destination/"continuation.json",*exams]
                scripts["sibling-check"] = ["cross_sibling174.py","assess",destination/"sibling.json",*exams]
            for stem in ("pilot","focused","leaf"):
                scripts[stem] = ["cross_trace174.py","check",destination/(stem+".json")]
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e173":
            scripts["series"] = ["study_series140.py","170","174"]
            scripts["sourceuse"] = ["study_audience167.py",era]
        if era=="e172":
            scripts["series"] = ["study_series140.py","170","173"]
            scripts["mask"] = ["study_mask172.py"]
            scripts["omissions"] = ["study_omission172.py"]
            if private:
                scripts["diagnostic"] = ["study_omission172.py",private]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e171":
            scripts["series"] = ["study_series140.py","170","172"]
            scripts["sourceuse"] = ["study_audience167.py",era]
        if era=="e170":
            scripts["pilot"] = ["study_intervention170.py"]
            scripts["causes"] = ["study_causes170.py"]
            scripts["inside"] = ["study_inside170.py"]
            scripts["interactions"] = ["study_interactions170.py"]
            scripts["application"] = ["study_recombination170.py"]
            scripts["series"] = ["study_series140.py","170","171"]
            if private:
                scripts["prior"] = ["study_intervention170.py",private]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e169":
            scripts["restored"] = ["cross_diff169.py","check",destination/"restored.json"]
            if private:
                scripts["restored"].append(private/"e169"/"exam")
            scripts["returns"] = ["study_returns169.py"]
            scripts["series"] = ["study_series140.py","167","170"]
            scripts["learning"] = ["study_comparison168.py",era]
            scripts["rejected"] = ["cross_partial168.py","check",destination/"rejected.json"]
            if private:
                scripts["rejected"].append(private)
            scripts["diagnostic"] = ["cross_e166.py","check",destination/"diagnostic.json"]
            if private:
                scripts["diagnostic"].append(private/"e166"/"exam")
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e168":
            scripts["parts"] = ["study_parts168.py"]
            scripts["series"] = ["study_series140.py","167","169"]
            scripts["learning"] = ["study_comparison168.py",era]
            scripts["partial"] = ["study_partial168.py"]
            if private:
                scripts["partial_independent"] = ["study_partial168.py",private/"e165"/"exam"]
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e167":
            scripts["series"] = ["study_series140.py","167","168"]
            scripts["sourceuse"] = ["study_audience167.py"]
        if era=="e166":
            scripts["recovery"] = ["cross_e165.py","check",destination/"recovery.json"]
            if private:
                scripts["recovery"].append(private/"e165"/"exam")
            scripts["diagnostic"] = ["cross_e164.py","check",destination/"diagnostic.json"]
            scripts["series"] = ["study_series140.py","163","167"]
            scripts["scope"] = ["study_scope163.py",era]
            scripts["intervention"] = ["study_reach160.py",era]
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e165":
            scripts["series"] = ["study_series140.py","163","166"]
            scripts["scope"] = ["study_scope163.py",era]
            scripts["intervention"] = ["study_reach160.py",era]
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e164":
            scripts["series"] = ["study_series140.py","163","165"]
            scripts["sourceuse"] = ["study_redirect164.py"]
        if era=="e163":
            scripts["series"] = ["study_series140.py","163","164"]
            scripts["scope"] = ["study_scope163.py",era]
            scripts["intervention"] = ["study_reach160.py",era]
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
            scripts["diagnostic"] = ["cross_e163.py","check",destination/"diagnostic.json"]
            if private:
                scripts["diagnostic"].append(private/"e162"/"exam")
        if era=="e162":
            scripts["pair"] = ["study_pair162.py"]
            scripts["tiles"] = ["cross_tiles162.py"]
            scripts["series"] = ["study_series140.py","160","163"]
            scripts["intervention"] = ["study_reach160.py",era]
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e161":
            scripts["series"] = ["study_series140.py","160","162"]
            scripts["operation"] = ["study_operation161.py"]
        if era=="e160":
            scripts["series"] = ["study_series140.py","160","161"]
            scripts["intervention"] = ["study_reach160.py",era]
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e159":
            scripts["series"] = ["study_series140.py","155","160"]
            scripts["current"] = ["study_effective159.py"]
        if era=="e158":
            scripts["series"] = ["study_series140.py","155","159"]
            scripts["diagnostic"] = ["cross_e158.py","check",destination/"counterfactual.json"]
            if private:
                scripts["diagnostic"].append(private)
        if era in ("e155","e158"):
            scripts["reuse"] = ["study_reuse155.py" if era=="e155" else "study_transfer158.py"]
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e156":
            scripts["scope"] = ["study_scope156.py"]
        if private and era in ("e154","e156","e161","e164","e167","e171","e173","e175"):
            scripts["calibration"] = ["panel134.py","--era",era,"check",*controls]
        if era=="e154":
            scripts["series"] = ["study_series140.py","152","155"]
            scripts["passages"] = ["study_passages154.py"]
            scripts["diagnostic"] = ["cross_e152.py","check",destination/"counterfactual.json"]
            if private:
                scripts["diagnostic"].append(private/"e152"/"exam")
                scripts["opportunity-review"] = ["cross_e154.py","check",private/"e154"/"scope"]
            else:
                execute("cross_e154.py","check")
        if era=="e151":
            scripts["series"] = ["study_series140.py","146","152","150"]
            scripts["diagnostic"] = ["cross_e151.py","check",destination/"counterfactual.json",*exams]
        if era=="e149":
            scripts["series"] = ["study_series140.py","146","150"]
        if era=="e148":
            scripts["series"] = ["study_series140.py","146","149"]
        if era=="e146":
            scripts["diagnostic"] = ["cross_e146.py","check",destination/"counterfactual.json"]
            if private:
                scripts["diagnostic"].append(private/"e145"/"exam")
        if era=="e143":
            scripts["diagnostic"] = ["cross_e141.py","check",destination/"counterfactual.json"]
            if private:
                scripts["diagnostic"].append(private/"e138"/"exam")
        if era=="e140":
            scripts["series"] = ["study_series140.py"]
        if era=="e138":
            scripts["diagnostic"] = ["cross_e138.py","check",destination/"counterfactual.json",*exams]
        if era=="e136":
            scripts["series"] = ["study_series135.py","136"]
            scripts["diagnostic"] = ["cross_e136.py","check",destination/"counterfactual.json",*exams]
            scripts["limits"] = ["study_limits136.py",*exams]
        if era=="e135":
            scripts["series"] = ["study_series135.py"]
            scripts["diagnostic"] = ["cross_e133.py","check",destination/"counterfactual.json"]
            if private:
                scripts["diagnostic"].append(private/"e133"/"exam")
        if era=="e134":
            scripts["binding"] = ["study_binding134.py"]
        if private and era=="e134":
            scripts["calibration"] = ["panel134.py","check",*controls]
        if private and era not in ("e133","e135","e136","e137","e138","e139","e140","e141","e142","e143","e144","e145","e146","e147","e148","e149","e150","e151","e152","e153","e155","e157","e158","e159","e160","e162","e163","e165","e166","e168","e169","e170","e172","e174","e176","e177","e179","e180","e182","e183","e184","e186","e187","e189","e190","e191","e193","e196","e200","e202","e203","e205","e206","e208","e209","e210","e212","e213","e215","e216","e218","e220","e222","e224","e226","e228","e230","e232","e234","e236","e238","e239","e241","e243","e245","e247","e249","e251","e253","e255","e257","e259","e261","e263","e265","e267","e269","e271","e273"):
            scripts["axes"] = ["study_axes.py",destination,*controls]
        if era=="e122":
            scripts["series"] = ["study_modeling.py","e121","e122"]
        if era=="e125":
            scripts["history"] = ["study_history125.py"]
        if era=="e128":
            scripts["overview"] = ["study_partial128.py"]
        if era=="e126":
            scripts["series"] = ["study_modeling.py","e125","e126"]
        if era in ("e125","e126","e127","e128") and os.environ.get("E125_SQLGLOT"):
            wheel = Path(os.environ["E125_SQLGLOT"]).resolve(strict=True)
            audit = "audit_columns125.py"
            if era in ("e125","e126"):
                # Only the offline SQL parser bootstrap changes. Replay G3,
                # SQLite and every grade with the original release code.
                audit = "recheck_columns.py"
                (Path(tmp)/audit).write_bytes(run(
                    ["git","show","refs/tags/cpe-e127-v1:audit_columns125.py"],
                    stdout=-1,check=True).stdout)
            scripts["columns"] = [audit,era,wheel]
            if era=="e125":
                scripts["e124-columns"] = [audit,"e124",wheel]
        elif era in ("e125","e126","e127","e128"):
            print("Optional SQLGlot analysis skipped (E125_SQLGLOT unset).",flush=True)
        if era=="e273":
            scripts = dict(recipient=["study_recipient273.py"],
                           production=["study_source273.py","report",destination],
                           decisions=["study_source273.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["recipient-score"] = ["study_recipient273.py",private]
                scripts["decisions-score"] = ["study_source273.py","audit",destination,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_source273.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e271":
            scripts = dict(reuse=["cross_use271.py","check",destination/"reuse.json"],
                           production=["study_completion271.py","report",destination],
                           decisions=["study_completion271.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["reuse-score"] = ["cross_use271.py","score",destination/"reuse.json",private]
                scripts["decisions-score"] = ["study_completion271.py","audit",destination,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_completion271.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e269":
            scripts = dict(production=["study_commission269.py","report",destination],
                           decisions=["study_commission269.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           challenges=["challenge_revision.py",era])
            scripts["recovered"] = ["study_recover269.py"]
            scripts["activity"] = ["cross_activity269.py","check",destination/"activity.json"]
            if private:
                scripts["recovered-score"] = ["study_recover269.py",*exams]
                scripts["activity-score"] = ["cross_activity269.py","score",destination/"activity.json",*exams]
                scripts["decisions-score"] = ["study_commission269.py","audit",destination,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_commission269.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e267":
            scripts = dict(production=["study_remainder267.py","report",destination],
                           decisions=["study_remainder267.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           challenges=["challenge_revision.py",era])
            scripts["boundary"] = ["study_boundary267.py"]
            scripts["plain-check"] = ["study_plain267.py","check",destination/"plain.json"]
            scripts["microphones"] = ["cross_microphones267.py","check",destination/"microphones.json"]
            if private:
                scripts["plain-score"] = ["study_plain267.py","assess",destination/"plain.json",*exams]
                scripts["microphones-score"] = ["cross_microphones267.py","assess",destination/"microphones.json",*exams]
                scripts["decisions-score"] = ["study_remainder267.py","audit",destination,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_remainder267.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e265":
            scripts = dict(production=["study_observe265.py","report",destination],
                           decisions=["study_observe265.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           challenges=["challenge_revision.py",era])
            scripts["booking"] = ["study_booking265.py"]
            for k in ("boxes","scope","split"):
                cmd = "cross_"+k+"265.py"
                record = destination/(k+".json")
                scripts[k] = [cmd,"check",record]
                if private:
                    scripts[k+"-score"] = [cmd,"assess",record,*exams]
            if private:
                scripts["booking-score"] = ["study_booking265.py",*exams]
                scripts["decisions-score"] = ["study_observe265.py","audit",destination,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_observe265.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e263":
            scripts = dict(boundary=["study_boundary263.py"],
                           join=["study_join263.py"],
                           after=["cross_after263.py","check",destination/"after.json"],
                           production=["study_location263.py","report",destination],
                           decisions=["study_location263.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["boundary-score"] = ["study_boundary263.py",*exams]
                scripts["join-score"] = ["study_join263.py",*exams]
                scripts["after-score"] = ["cross_after263.py","assess",destination/"after.json",*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_location263.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e261":
            comparison = destination/"contrast.json"
            edit = destination/"edit.json"
            scripts = dict(contrast=["cross_count261.py","check",comparison],
                           edit=["cross_edit261.py","check",edit],
                           production=["study_relation261.py","report",destination],
                           decisions=["study_relation261.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["edit-score"] = ["cross_edit261.py","assess",edit,*exams]
                scripts["contrast-score"] = ["cross_count261.py","assess",comparison,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_relation261.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e259":
            comparison = destination/"contrast.json"
            scripts = dict(contrast=["cross_keep259.py","check",comparison],
                           balance=["study_balance259.py"],
                           production=["study_continuation259.py","report",destination],
                           decisions=["study_continuation259.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["contrast-score"] = ["cross_keep259.py","assess",comparison,*exams]
                scripts["balance-score"] = ["study_balance259.py",*exams]
                scripts["production-score"] = ["study_continuation259.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e257":
            comparison = destination/"contrast.json"
            scripts = dict(contrast=["cross_unit257.py","check",comparison],
                           probes=["study_unit257.py"],
                           production=["study_share257.py","report",destination],
                           decisions=["study_share257.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["contrast-score"] = ["cross_unit257.py","assess",comparison,*exams]
                scripts["probes-score"] = ["study_unit257.py",*exams]
                scripts["production-score"] = ["study_share257.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e255":
            comparison = destination/"contrast.json"
            scripts = dict(contrast=["cross_boundary255.py","check",comparison],
                           production=["study_boundary255.py","report",destination],
                           decisions=["study_boundary255.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["contrast-score"] = ["cross_boundary255.py","assess",comparison,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_boundary255.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e253":
            history = destination/"preserve.json"
            scan = destination/"scan.json"
            scripts = dict(projection=["study_projection253.py"],
                           scan=["cross_scan253.py","check",scan],
                           production=["study_regroup253.py","report",destination],
                           decisions=["study_regroup253.py","audit",destination],
                           duties=["check_duties251.py",destination],
                           preserve=["cross_preserve253.py","check",history],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_regroup253.py","report",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["preserve-score"] = ["cross_preserve253.py","assess",history,private]
                scripts["projection-score"] = ["study_projection253.py",*exams]
                scripts["scan-score"] = ["cross_scan253.py","assess",scan,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e251":
            import json
            boundary = destination/"boundary.json"
            example = destination/"diagnostics"/"q1-83.py.txt"
            if json.loads(boundary.read_bytes())["orders"]["b3"]["text"].encode()!=example.read_bytes():
                raise ValueError("changed scope diagnostic")
            scripts = dict(boundary=["study_boundary251.py"],production=["study_duties251.py",destination],
                           duties=["check_duties251.py",destination],
                           repeat=["cross_repeat251.py","check",destination/"repeat.json"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_duties251.py",destination,*exams]
                scripts["duties-score"] = ["check_duties251.py",destination,*exams]
                scripts["boundary-score"] = ["study_boundary251.py",boundary,*exams]
                scripts["repeat-score"] = ["cross_repeat251.py","assess",destination/"repeat.json",*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e249":
            scripts = dict(production=["study_assignment249.py","report",destination],
                           decisions=["study_assignment249.py","audit",destination],
                           challenges=["challenge_revision.py",era])
            import json
            retry = destination/"retry.json"
            products = {name+".py.txt":row["product"].encode()
                        for name,row in json.loads(retry.read_bytes()).items()
                        if row["public"]["verdict"]=="Pass"}
            files = destination/"diagnostics"
            if products!={f.name:f.read_bytes() for f in files.iterdir()}:
                raise ValueError("different diagnostic products")
            scripts["retry"] = ["cross_retry249.py","check",retry]
            duties = destination/"duties.json"
            scripts["duties"] = ["cross_duties249.py","check",duties]
            if private:
                scripts["retry-score"] = ["cross_retry249.py","assess",retry,private]
                scripts["duties-score"] = ["cross_duties249.py","assess",duties,private]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_assignment249.py","report",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e247":
            brief = destination/"brief.json"
            scripts = dict(production=["study_handoff247.py","report",destination],
                           decisions=["study_handoff247.py","audit",destination],
                           challenges=["challenge_revision.py",era])
            scripts["brief"] = ["cross_brief247.py","check",brief]
            if private:
                scripts["brief-score"] = ["cross_brief247.py","assess",brief,private]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_handoff247.py","report",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e245":
            import json
            follow = destination/"follow.json"
            diagnostics = destination/"diagnostics"
            products = {}
            for source in (follow,destination/"boundary.json"):
                for name,data in json.loads(source.read_bytes()).items():
                    record = data["record"]
                    if record["public"]["verdict"]=="Pass":
                        products[name+".py.txt"] = record["product"].encode()
            if products!={p.name:p.read_bytes() for p in diagnostics.iterdir()}:
                raise ValueError("changed diagnostic products")
            scripts = dict(production=["study_reference245.py","report",destination],
                           follow=["cross_input245.py","check",follow],
                           boundary=["study_boundary245.py"],
                           decisions=["study_reference245.py","audit",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_reference245.py","report",destination,*exams]
                scripts["follow-score"] = ["cross_input245.py","assess",follow,private]
                scripts["boundary-score"] = ["study_boundary245.py",private]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e243":
            import json
            supply = destination/"supply.json"
            matched = json.loads(supply.read_bytes())
            for key,seed in (("basetuneda",75),("basereclaimb",85)):
                record = matched["e243-q2-"+key]["rows"]["source"]["record"]
                path = destination/"diagnostics"/f"return-{seed}.py.txt"
                if record["seed"]!=seed or record["product"].encode()!=path.read_bytes():
                    raise ValueError("changed diagnostic product")
            scripts = dict(production=["study_production243.py",destination],
                           supply=["cross_supply243.py","check",supply],
                           recovery=["study_recovery243.py",destination],
                           decisions=["study_decisions243.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_production243.py",destination,*exams]
                scripts["supply-score"] = ["cross_supply243.py","assess",supply,private]
                scripts["recovery-score"] = ["study_recovery243.py",destination,private]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e241":
            study = destination/"observation.json"
            scripts = dict(production=["study_production241.py",destination],
                           scope=["study_scope241.py"],
                           observation=["cross_observation241.py","check",study],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_production241.py",destination,*exams]
                scripts["observation-score"] = ["cross_observation241.py","assess",study,private]
                scripts["scope-score"] = ["study_scope241.py",*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e239":
            scripts = dict(production=["study_production238.py",destination],
                           source=["study_source238.py","--e239"],increment=["study_increment239.py"],
                           method=["study_method238.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_production238.py",destination,*exams]
                scripts["source-score"] = ["study_source238.py","--e239",*exams]
                scripts["increment-score"] = ["study_increment239.py",*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e238":
            scripts = dict(production=["study_production238.py",destination],source=["study_source238.py"],
                           shared=["study_shared238.py"],offset=["study_offset238.py"],method=["study_method238.py"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_production238.py",destination,*exams]
                scripts["source-score"] = ["study_source238.py",*exams]
                scripts["later-score"] = ["study_later238.py",*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e236":
            scripts = dict(production=["study_production236.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_production236.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
                for label in ("pairs","switch"):
                    scripts[label+"-score"] = ["study_"+label+"236.py",destination/(label+".json"),private]
                scripts["followup-score"] = ["study_followup236.py",private]
            for label in ("pairs","switch","receiver","positions"):
                scripts[label] = ["study_"+label+"236.py"]
            scripts["history"] = ["cross_history236.py","check",destination/"history.json"]
            scripts["sampling"] = ["study_followup236.py"]
        if era=="e234":
            from cpe.plant import decode,version
            parts = decode((destination/"parts.json").read_bytes())
            proposal, = [s for row in parts["rows"].values() for s in row.get("steps",[]) if s["full"]]
            if version((destination/"diagnostic-only/q2.py.txt").read_text())!=proposal["product"]:
                raise ValueError("changed post-seal product")
            scripts = dict(production=["study_production234.py",destination],
                           parts=["study_parts234.py"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["production-score"] = ["study_production234.py",destination,*exams]
                scripts["parts-score"] = ["study_parts234.py",destination/"parts.json",private]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e232":
            scripts = dict(capacity=["study_components224.py",destination],
                           choices=["study_visibility232.py",destination],
                           continued=["cross_visibility232.py","check",destination/"continued.json"],
                           recovery=["study_recover232.py"],scope=["study_scope232.py"],
                           target=["cross_target232.py","check",destination/"target.json"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["choices-score"] = ["study_visibility232.py",destination,*exams]
                scripts["continued-score"] = ["cross_visibility232.py","assess",destination/"continued.json",private]
                scripts["recovery-score"] = ["study_recover232.py",destination/"recovery.json",*exams]
                scripts["scope-score"] = ["study_scope232.py",destination/"scope.json",private]
                scripts["target-score"] = ["cross_target232.py","assess",destination/"target.json",private]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e230":
            scripts = dict(capacity=["study_components224.py",destination],
                           choices=["study_accumulate230.py",destination],
                           recovery=["study_recovery230.py",destination],
                           continuation=["cross_recovery230.py","check",destination/"continuation.json"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["choices-score"] = ["study_accumulate230.py",destination,*exams]
                scripts["recovery-score"] = ["study_recovery230.py",destination,*exams]
                scripts["continuation-score"] = ["cross_recovery230.py","assess",destination/"continuation.json",*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e228":
            scripts = dict(capacity=["study_components224.py",destination],
                           choices=["study_choices228.py",destination],
                           transport=["study_transport228.py",destination],
                           splice=["study_splice228.py",destination],
                           joint=["study_splice228.py","--joint",destination],
                           transfer=["study_transfer227.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["choices-score"] = ["study_choices228.py",destination,*exams]
                scripts["splice-score"] = ["study_splice228.py",destination,*exams]
                scripts["joint-score"] = ["study_splice228.py","--joint",destination,*exams]
                scripts["transfer-score"] = ["study_transfer227.py",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e226":
            withdrawal = destination/"withdraw.json"
            contrast = destination/"comparison.json"
            scripts = dict(capacity=["study_components224.py",destination],
                           displacement=["study_displacement226.py",destination],
                           switch=["study_switch226.py",destination],
                           parts=["study_parts224.py",destination],
                           withdraw=["cross_slot225.py","check",era,withdrawal],
                           comparison=["cross_comparison226.py","check",contrast],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["switch-score"] = ["study_switch226.py",destination,*exams]
                scripts["withdraw-score"] = ["cross_slot225.py","assess",era,withdrawal,*exams]
                scripts["comparison-score"] = ["cross_comparison226.py","assess",contrast,*exams]
                scripts["parts-score"] = ["study_parts224.py",destination,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e224":
            scripts = dict(capacity=["study_components224.py",destination],
                           parts=["study_parts224.py",destination],
                           slot=["study_slot224.py"],
                           examples=["cross_examples224.py","check",destination/"examples.json"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["examples-score"] = ["cross_examples224.py","assess",destination/"examples.json",*exams]
                scripts["parts-score"] = ["study_parts224.py",destination,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e222":
            pairs = destination/"pairs.json"
            scripts = dict(capacity=["study_impact215.py",destination,"--checks"],
                           early=["cross_early222.py","check",destination,destination/"early.json"],
                           partition=["study_partition222.py"],
                           bind=["cross_bind222.py","check",destination/"bind.json"],
                           reach=["study_orphans193.py",destination],
                           pairs=["cross_withhold222.py","check",destination,pairs],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["early-score"] = ["cross_early222.py","assess",destination,destination/"early.json",*exams]
                scripts["partition-score"] = ["study_partition222.py",*exams]
                scripts["bind-score"] = ["cross_bind222.py","assess",destination/"bind.json",*exams]
                scripts["reach-score"] = ["study_orphans193.py",destination,*exams]
                scripts["pairs-score"] = ["cross_withhold222.py","assess",destination,pairs,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e220":
            scripts = dict(capacity=["study_impact215.py",destination,"--reapply"],
                           projection=["cross_project220.py","check",destination],
                           short=["cross_project220.py","check-short",destination],
                           clock=["study_clock220.py"],swap=["cross_invariance220.py","contrast"],
                           invariance=["cross_invariance220.py","check",destination],
                           slot=["cross_slot220.py","check",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["projection-score"] = ["cross_project220.py","assess",destination,private]
                scripts["short-score"] = ["cross_project220.py","assess-short",destination,private]
                scripts["clock-score"] = ["study_clock220.py",private]
                scripts["slot-score"] = ["cross_slot220.py","assess",destination,private]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e218":
            prefix = destination/"prefix.json"
            scripts = dict(capacity=["study_impact215.py",destination,"--intervention"],
                           prefix=["cross_prefix218.py","check",destination,prefix],
                           scope=["study_scope218.py"],insertion=["study_insertion218.py"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["prefix-score"] = ["cross_prefix218.py","assess",destination,prefix,*exams]
                scripts["scope-score"] = ["study_scope218.py",*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e216":
            scripts = dict(capacity=["study_impact215.py",destination,"--targeted"],
                           carry=["study_carry216.py"],
                           delayed=["study_carry216.py","--extend"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["carry-score"] = ["study_carry216.py",private]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e215":
            scripts = dict(capacity=["study_impact215.py",destination],
                           transfer=["study_transfer215.py"],
                           feed=["study_feed215.py"],
                           unresolved=["study_unresolved215.py"],
                           retract=["study_retract215.py"],
                           extend=["study_retract215.py","--extend"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["feed-score"] = ["study_feed215.py",private]
                scripts["unresolved-score"] = ["study_unresolved215.py",private]
            for test in ("direct","priority","restart"):
                cmd = "cross_"+test+"215.py"
                archive = destination/(test+".json")
                scripts[test] = [cmd,"check",archive]
                if private:
                    scripts[test+"-score"] = [cmd,"assess",archive,private]
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e213":
            scripts = dict(capacity=["study_impact212.py",destination,"--paired"],
                           follow=["cross_follow213.py","check",destination/"follow.json"],
                           witness=["cross_witness213.py","check",destination/"witness.json"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["follow-score"] = ["cross_follow213.py","assess",destination/"follow.json",private]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e212":
            scripts = dict(capacity=["study_impact212.py",destination],
                           joint=["cross_joint212.py","check",destination/"joint.json"],
                           coverage=["study_coverage212.py"],
                           limits=["study_limits212.py"],
                           prefix=["study_prefix212.py"],
                           repair=["cross_repair212.py","check",destination/"repair.json"],
                           branch=["cross_prefix212.py","check",destination/"branch.json"],
                           scope=["study_scope212.py"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["joint-score"] = ["cross_joint212.py","assess",destination/"joint.json",private]
                scripts["coverage-score"] = ["study_coverage212.py",private]
                scripts["branch-score"] = ["cross_prefix212.py","assess",destination/"branch.json",private]
                scripts["repair-score"] = ["cross_repair212.py","assess",destination/"repair.json",private]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e210":
            scripts = dict(capacity=["study_block210.py","report",destination],
                           coupled=["cross_coupled210.py","check",destination/"coupled.json"],
                           role=["cross_role210.py","check",destination/"role.json"],
                           probe=["study_block210.py","probe",destination],
                           prior=["study_block210.py","prior"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["probe-score"] = ["study_block210.py","score",destination,private]
                scripts["coupled-score"] = ["cross_coupled210.py","assess",destination/"coupled.json",private]
                scripts["role-score"] = ["cross_role210.py","assess",destination/"role.json",private]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e209":
            scripts = dict(capacity=["study_span209.py","report",destination],
                           probe=["study_span209.py","probe",destination],
                           intervals=["study_interval209.py"],
                           lifetime=["study_lifetime209.py"],
                           window=["cross_window209.py","check",destination/"window.json"],
                           blocks=["study_blocks209.py"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["interval-score"] = ["study_interval209.py",destination/"intervals.json",private]
                scripts["lifetime-score"] = ["study_lifetime209.py",destination/"lifetime.json",private]
                scripts["window-score"] = ["cross_window209.py","assess",destination/"window.json",private]
                scripts["blocks-score"] = ["study_blocks209.py",destination/"blocks.json",private]
                scripts["probe-score"] = ["study_span209.py","score",destination,*exams]
                scripts["calibration"] = ["calibrate_library.py","examples/"+era,*exams]
        if era=="e208":
            scripts = dict(capacity=["study_bridge208.py","report",destination],
                           history=["study_history208.py"],
                           probe=["study_bridge208.py","probe",destination],
                           dispute=["cross_dispute208.py","check",destination/"dispute.json"],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["probe-score"] = ["study_bridge208.py","score",destination,*exams]
                scripts["history-score"] = ["study_history208.py",destination/"history.json",private]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e206":
            scripts = dict(capacity=["study_weave206.py","report",destination],
                           boundary=["study_boundary206.py"],
                           steps=["study_steps206.py"],
                           consumer=["cross_consumer206.py","check",destination/"consumer.json"],
                           plans=["study_weave206.py","plans"],
                           ceiling=["study_ceiling205.py","e206"],
                           support=["study_weave206.py","support",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["assessment"] = ["study_weave206.py","score",destination/"plans.json",private]
                scripts["consumer-score"] = ["cross_consumer206.py","assess",destination/"consumer.json",private]
                scripts["boundary-score"] = ["study_boundary206.py",destination/"boundary.json",private]
                scripts["steps-score"] = ["study_steps206.py",destination/"steps.json",private]
                scripts["ceiling-score"] = ["study_ceiling205.py","e206",destination/"ceiling.json",private]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e205":
            scripts = dict(capacity=["study_join205.py",destination],
                           clock=["study_clock205.py"],
                           coverage=["study_ceiling205.py","known"],
                           ceiling=["study_ceiling205.py","new"],
                           previous=["study_relations205.py","known"],
                           relations=["study_relations205.py","new"],
                           pairing=["study_pairing205.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                for filename,mode in (("coverage","known"),("ceiling","new")):
                    scripts[filename+"-score"] = ["study_ceiling205.py",mode,
                                                  destination/(filename+".json"),private]
                for filename,mode in (("previous","known"),("relations","new")):
                    scripts[filename+"-score"] = ["study_relations205.py",mode,
                                                  destination/(filename+".json"),private]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e203":
            scripts = dict(repetition=["study_repetition203.py"],
                           capacity=["study_pool203.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e202":
            scripts = dict(capacity=["study_emission202.py",destination],
                           challenges=["challenge_revision.py",era])
            scripts["link"] = ["study_link202.py"]
            lines = destination/"lines.json"
            if execute("cross_lines202.py","check",lines)!=lines.read_bytes():
                raise ValueError("different transport diagnosis")
            arrays = destination/"arrays.json"
            if execute("cross_lines202.py","check-array",arrays)!=arrays.read_bytes():
                raise ValueError("different line array diagnosis")
            if private:
                scripts["linked"] = ["study_link202.py",*exams]
                scripts["array-results"] = ["cross_lines202.py","assess-array",arrays,*exams]
                scripts["line-results"] = ["cross_lines202.py","assess",lines,*exams]
                scripts["history"] = ["study_history202.py",private/"e200"/"exam"]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e200":
            scripts = dict(capacity=["study_fold200.py",destination],
                           challenges=["challenge_revision.py",era])
            scripts["length"] = ["study_length200.py"]
            omit = destination/"omitted.json"
            if execute("cross_unseen200.py","check",omit)!=omit.read_bytes():
                raise ValueError("changed edit comparison")
            if private:
                scripts["coupling"] = ["study_coupling200.py",private]
                scripts["omit-check"] = ["cross_unseen200.py","assess",omit,*exams]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e196":
            scripts = dict(capacity=["study_fit196.py",destination],
                           challenges=["challenge_revision.py",era])
            omit = destination/"omitted.json"
            if execute("cross_omit196.py","check",omit)!=omit.read_bytes():
                raise ValueError("changed measurement ablation")
            if private:
                scripts["omit-check"] = ["cross_omit196.py","assess",omit,*exams]
                scripts["terminal"] = ["study_terminal196.py",destination.parent,private]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e193":
            scripts = dict(capacity=["study_preparation193.py",destination],
                           orphans=["study_orphans193.py",destination],
                           earlier=["study_orphans193.py",destination.parent],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["orphans-check"] = ["study_orphans193.py",destination,*exams]
                scripts["earlier-check"] = ["study_orphans193.py",destination.parent,private]
                scripts["movement"] = ["study_movement153.py",*exams,era]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e190":
            scripts = dict(capacity=["study_witness190.py",destination],
                           challenges=["challenge_revision.py",era])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["transfer"] = ["study_transfer190.py",*exams]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era=="e176":
            scripts = dict(capacity=["study_capacity176.py",destination],
                           challenges=["challenge_revision.py",era],
                           contract=["study_contract176.py"],
                           execution=["study_execution176.py"],
                           rounding=["study_rounding176.py",destination/"support.json"],
                           support=["cross_capacity176.py","check",destination/"support.json"])
            if private:
                scripts["movement"] = ["study_movement153.py",*exams,era]
                scripts["support-check"] = ["cross_capacity176.py","assess",destination/"support.json",
                                            private/"e174"/"exam"]
                if execute("calibrate_library.py","examples/"+era,*exams)!=Path(tmp,"examples",era,"calibration.json").read_bytes():
                    raise ValueError("calibration drift")
        if era in ("e179","e180","e182","e183","e184","e186","e187","e189","e191"):
            if era in ("e182","e183","e184","e186","e187","e189","e191"):
                scripts = dict(capacity=["study_candidates182.py",destination],
                               challenges=["challenge_revision.py",era])
                if private:
                    scripts["selection"] = ["study_selection182.py",destination,*exams]
                if era=="e191":
                    pilot = destination/"pilot.json"
                    scripts["pilot"] = ["cross_predict191.py","check",pilot]
                    scripts["space"] = ["study_space186.py","--e191"]
                    if private:
                        scripts["space-check"] = ["study_space186.py",*exams,"--e191"]
                        scripts["pilot-check"] = ["cross_predict191.py","assess",pilot,private]
                        scripts["endpoints"] = ["study_claim191.py",private]
                if era=="e189":
                    scripts["space"] = ["study_space186.py","--e189"]
                    if private:
                        scripts["space-check"] = ["study_space186.py",*exams,"--e189"]
                if era=="e187":
                    pilot = destination/"pilot.json"
                    scripts["pilot"] = ["cross_clauses187.py","check",pilot]
                    scripts["space"] = ["study_space186.py","--e187"]
                    if private:
                        scripts["space-check"] = ["study_space186.py",*exams,"--e187"]
                        scripts["pilot-check"] = ["cross_clauses187.py","assess",pilot,private/"e186"/"exam"]
                        scripts["boundary-check"] = ["study_boundary187.py",*exams]
                if era=="e186":
                    scripts["space"] = ["study_space186.py"]
                    if private:
                        scripts["space-check"] = ["study_space186.py",*exams]
                if era=="e184":
                    scripts["reuse"] = ["study_reuse184.py"]
                    scripts["exchange"] = ["study_exchange184.py"]
                    if private:
                        scripts["reuse-check"] = ["study_reuse184.py",*exams]
                        scripts["exchange-check"] = ["study_exchange184.py",*exams]
                if era=="e183":
                    scripts["joint"] = ["study_joint183.py"]
                    scripts["sensitivity"] = ["study_sensitivity183.py"]
                    scripts["reuse"] = ["study_reuse183.py"]
                    if private:
                        scripts["reuse-check"] = ["study_reuse183.py",*exams]
                diagnostics = [("retry","cross_retry179.py",["--"+era])]
                if era=="e182":
                    diagnostics.extend([("memory","cross_memory182.py",[]),
                                        ("direct","cross_direct182.py",[])])
                for kind,script,flags in diagnostics:
                    path = destination/(kind+".json")
                    scripts[kind] = [script,"check",path,*flags]
                    if private:
                        scripts[kind+"-check"] = [script,"assess",path,*exams,*flags]
            elif era=="e180":
                scripts = dict(capacity=["study_transfer180.py",destination],
                               challenges=["challenge_revision.py",era])
            else:
                scripts = dict(capacity=["study_capacity179.py",destination],
                               challenges=["challenge_revision.py",era],
                               formula=["study_formula179.py",destination])
                for kind in ("menu","history","retry"):
                    args = ["cross_"+kind+"179.py","check",destination/(kind+".json")]
                    scripts[kind] = args
                    if private:
                        scripts[kind+"-check"] = [args[0],"assess",args[2],*exams]
            if private:
                from hashlib import sha256
                import json
                proof = json.loads(Path(tmp,"examples",era,"calibration.json").read_bytes())
                checker = private/era/"verify_design.py"
                if sha256(checker.read_bytes()).hexdigest()!=proof["sha256"]["verify_design.py"]:
                    raise ValueError("changed independent design calibration")
                execute(checker)
                if era=="e179":
                    scripts["positive"] = ["study_positive179.py",private/era]
                    scripts["contract"] = ["study_contract179.py",*exams]
                scripts["fidelity"] = ["study_fidelity.py",era,*exams]
        if era=="e177":
            scripts = dict(capacity=["study_capacity176.py",destination],
                           challenges=["challenge_revision.py",era])
            scripts["plot"] = ["cross_plot177.py","check",destination/"plot.json"]
            scripts["geometry"] = ["study_translation177.py"]
            scripts["order"] = ["study_order177.py"]
            scripts["offset"] = ["study_offset177.py"]
            scripts["rounding"] = ["study_rounding176.py","--compare",destination/"diagnosis"]
            if private:
                from hashlib import sha256
                import json
                proof = json.loads(Path(tmp,"examples",era,"calibration.json").read_bytes())
                checker = private/era/"verify_design.py"
                if sha256(checker.read_bytes()).hexdigest()!=proof["sha256"]["verify_design.py"]:
                    raise ValueError("changed independent design calibration")
                execute(checker)
                scripts["plot-check"] = ["cross_plot177.py","assess",destination/"plot.json",*exams]
                scripts["translation"] = ["study_translation177.py",destination/"plot.json",*exams]
                scripts["diagnosis-check"] = ["cross_capacity177.py","assess",destination/"diagnosis",
                                              private/"e174"/"exam"]
                scripts["fidelity"] = ["study_fidelity.py",era,*exams]
        for name, argv in scripts.items():
            if execute(*argv)!=(destination/(name+".json")).read_bytes():
                raise ValueError("changed "+name)
        for v in ("312","314"):
            if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                raise ValueError("missing regression")


if __name__=="__main__":
    check(sys.argv[1],Path(sys.argv[2]).resolve() if len(sys.argv)==3 else None)
