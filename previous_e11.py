"""Check E10 QA decisions on a new source revision, with exact historical replay in its tag."""
from cpe.plant import decode, read, require
import qa_e10


def behavior(data):
    for pair in data["runs"].values():
        for trial in pair.values():
            hashes = trial.pop("hashes")
            trial["delivery"] = hashes.pop("delivery.zip")
            trial["objects_present"] = {k: v is not None for k, v in hashes.items()}
    return data


if __name__ == "__main__":
    current = behavior(qa_e10.evaluate())
    require(current == behavior(decode(read(qa_e10.OUTPUT))), "E10 QA decisions or delivery drift")
    print("PASS 4 E10 release paths, coverage, costs in calls and tokens, delivery bytes and refusals")
