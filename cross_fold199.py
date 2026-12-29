"""E199 autonomous trials on two known public requests. No support or grades here."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,save_new
from cpe.studio import folding, bindings
from cross_e108 import trial


def run(root,saved=None,adapter=folding):
    out = {}
    for era in ("e193","e196"):
        raw = read(Path("examples")/era/"q2.json")
        order = decode(raw)
        for seed in (71,83):
            key = f"{era}-{seed}"
            path = root/key
            record = saved[key]["call"] if saved is not None else decode(read(path)) if path.exists() else None
            require(type(record) is dict or (saved is None and not path.exists()),"missing receipt")
            models = []
            def assemble(reply):
                model = adapter.parse(order,reply)
                models.append(model)
                return (bindings.render(order,model,lengths=False) if adapter is bindings else folding.render(order,model)) or ""
            row = trial(raw,key,(adapter.prompt(order),seed),record,maximum=1600,
                        arm="baseunit",assemble=assemble,record_unusable=True)
            if record is None:
                save_new(path,encode(row))
                print(key,row["input"],row["output"],flush=True)
            model, = models
            out[key] = dict(call=row,model=model)
    require(len(out)==4 and (saved is None or encode(out)==encode(saved)),"changed diagnosis")
    return out


if __name__=="__main__":
    op,place = sys.argv[1:]
    root = Path(place)
    adapter = bindings if op.endswith("-bound") else folding
    op = op.removesuffix("-bound")
    if op=="run":
        root.mkdir(mode=0o700,exist_ok=True)
        save_new(root/"sessions.json",encode(run(root,adapter=adapter)))
    else:
        require(op=="check","unknown operation")
        sys.stdout.buffer.write(encode(run(root.parent,decode(read(root)),adapter)))
