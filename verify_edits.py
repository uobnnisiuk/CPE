"""Compare the two real revisions of the known E53 development example, post-grading."""
import json
from pathlib import Path

from check_handoff import job
from cpe.plant import require
from study_freedom import summarize
from verify_directory_product import cases, measure


def study():
    families, tests = zip(*cases())
    versions = {}
    for era, mode in (("e54x", "prospective"), ("e55x", "rebuild")):
        summarize(Path("records", era))
        _, _, data = job(era, mode, "patch")
        work = data["workspace"]
        require(data["challenge"]["decision"]["action"] == "PATCH", "no exposure")
        versions[mode] = [measure(work["shelf"][v["name"]], families, tests)
                          for v in work["versions"]]
    require(versions["prospective"][0] == versions["rebuild"][0], "parents differ")
    return dict(planned_per_version=len(tests), versions=versions)


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
