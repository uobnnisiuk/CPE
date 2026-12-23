"""E6 and E7 recorded inferences through the E8 controller. Retain historical source pins."""
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_e8 import compare_trace, files, generated, runtime, usage
from compare_e7 import CONFIG
from cpe.plant import Plant, decode, read
from recheck_e7 import unpack
import grade_e7
import recheck_e6
import release_e7


def main():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        store = Plant(root/"replay")
        for suite in ("comparison", "release"):
            folder = root/suite
            unpack(Path("records/e7")/(suite+".zip"), folder)
            count = 0
            for path in sorted(folder.glob("**/runs/*")):
                name = path.name
                arm = name.split("-")[1] if suite == "release" else path.parent.parent.name
                route, choice = CONFIG[arm]
                if suite == "release":
                    route, source = "partition", release_e7.SOURCE
                else:
                    grade = decode(read(path.parent.parent/"grade.json"))
                    source = grade_e7.PUBLIC/(grade[name]["task"]+".json")
                _, calls, _ = usage(path, 100*10**9)
                fresh = generated(runtime, store, name, source, calls, route, selection=choice)
                compare_trace(files(path), fresh)
                count += 1
            assert count == (len(CONFIG)*4 if suite == "comparison" else len(release_e7.MODES))
            print("PASS E7", suite, count)
        store = Plant(root/"prior")
        for suite, arms in recheck_e6.ARMS.items():
            recheck_e6.materialize(root, suite)
            for arm in arms:
                recheck_e6.recheck_release(store, suite, arm, root/suite/arm)


if __name__ == "__main__":
    main()
