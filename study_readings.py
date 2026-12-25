"""Offline E82 comparison. Also run the evidence verifier at each producing tag."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, require, version
from cpe.studio.instruments import compact
from study_discovery import inspect
from study_freedom import summarize


def capture(era, mode):
    root = Path("records",era)
    key = "argument"
    receipt = decode((root/"results.json").read_bytes())
    status = summarize(root)["orders"][key][mode]
    grades = receipt["arms"][mode][key]["grades"]
    with ZipFile(root/(mode+".zip")) as z:
        result = inspect(z,key,status,grades,{},hide_values=mode=="occlude")
        order = version(decode(z.read(key+"/input.json")))
        rows = list(map(decode,z.read(key+"/runs/job/events.jsonl").splitlines()))
        g3 = decode(z.read(key+"/runs/job/g3.json"))["material"]
    inputs, tools, writing = [], [], None
    for event in rows:
        d = event["details"]
        if event["event"]=="Inference":
            if d["node"]=="compose_answer":
                writing = d
                break
            inputs.append(version({k:d.get(k) for k in ("node","seed","message","maximum","response")}))
        elif event["event"]=="Tool":
            tools.append(version({k:d[k] for k in ("device","inputs","result")}))
    require(writing and len(inputs)==7 and len(tools)==4, "not the intended handoff")
    trial = g3["attempts"][2]
    origin = trial["development"]["origin"]
    report = g3["trial_graph"]["nodes"][origin]["value"]
    values = report["payload"]
    shown = {"@"+k:v if mode=="discover" else "?" for k,v in values.items()}
    message = writing["message"]
    field = "\nMeasured fields: "+compact(shown)+"\n"
    require(message["text"].count(field)==1, "unexpected field display")
    normalized = dict(message,text=message["text"].replace(field,"\nMeasured fields: <display>\n"))
    match = dict(order=order,exam=receipt["criteria"]["argument.exam.md"],calls=inputs,tools=tools,seed=writing["seed"],
                 maximum=writing["maximum"],message=version(normalized),values=values)
    result.update(raw=writing["response"]["text"],candidate=trial["text"],
                  prompt_tokens=writing["response"]["input"],completion_tokens=writing["response"]["output"],
                  display=shown,grade=grades["trial3"])
    return match,result


def comparison():
    a,shown = capture("e81","discover")
    b,masked = capture("e82","occlude")
    return dict(paired=a==b and shown["display"]!=masked["display"],
                differing_fields=[k for k in a if a[k]!=b[k]],first=a,second=b,
                same_raw=shown["raw"]==masked["raw"],same_candidate=shown["candidate"]==masked["candidate"],
                discover=shown,occlude=masked)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(comparison()))
