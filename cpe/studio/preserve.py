"""Sample differences against the supplied module, never assume it is an oracle."""
from . import instruments as io, links


def probes(order):
    samples = [e["args"][0] for e in order["examples"]]
    domain = {type(x) for seq in samples for x in seq}
    if domain=={str}:
        return [["A","a"],[" A","A "],["","a"," "],["B","A","B"],["a b","a  b"],
                ["A","","b","A"],["0","10","1"],["a-b","a_b"],[".A.","a."]]
    if domain=={int}:
        return [[0,1],[-1,0],[1,-1],[0,-2,1],[1,1,2],[2,1,2,1],
                [-2,-1],[1,2,3,4],[2,0,0,-2],[0,1,1,0]]
    return []


def witnesses(result):
    if result["status"]!="disagreement":
        return []
    rows = []
    for item in result["comparisons"]:
        if item["equal"] is not False:
            continue
        row = dict(input=item["input"],installed=item["alternative"],candidate=item["original"])
        if len(io.compact(rows+[row]))<=1250:
            rows.append(row)
    return rows


def review(brief, body, examples, infer):
    """Ask which difference lies outside the intended change. No QA privileges."""
    if not examples:
        return None
    ids = {f"p{i}":v for i,v in enumerate(examples,1)}
    prompt = (brief+"\nCandidate under review:\n"+body+
              "\nObserved behaviors, installed = original module with known defect:\n"+io.compact(ids)+
              "\nSome changes are required! Which difference, if any, is a REGRESSION? "
              "First discard out-of-contract inputs and intended changes. Find a witness where "
              "the old behavior must remain unchanged, based on an explicit requirement. "
              "Compare the exact operations that cause the divergence. Give the witness ID or none. "
              "If a regression, explain it and propose a minimal correction that also retains the new behavior. "
              "No code block. Be brief.")
    if len(prompt)>8200 or "<|" in prompt or "\x00" in prompt:
        return None
    props = dict(witness=dict(type="string",enum=["none",*ids]), reason=dict(type="string"),
                 correction=dict(type="string"))
    msg = dict(format="json",text=prompt,schema=links.format_object(props))
    row = links.read_reply(infer("check-preservation","L3",msg,340),props)
    if not row or not all(type(s) is str and len(s)<=1200 and "<|" not in s and "\x00" not in s
                          for s in row.values()) or not row["reason"].strip():
        return None
    key = row["witness"]
    if key=="none":
        return dict(action="keep",unit="1",reason=row["reason"],revision="")
    if key not in ids or not row["correction"].strip():
        return None
    return dict(action="revise",unit="1",reason=row["reason"],revision=row["correction"],
                difference=ids[key])
