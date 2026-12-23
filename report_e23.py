"""Regenerate the cross-study product register after audit_e20/audit_e22/audit_e23."""
import argparse
from pathlib import Path

from cpe.plant import digest, decode, read, require, save_new

ROOT = Path(__file__).resolve().parent/"records"


def decisions(studies):
    a, b = (studies[20]["groups"][k]["total"] for k in ("clean", "synthesis"))
    shared = any(r["accepted"] and r["revisions"][-1]["depth"] > 1 and
                 r["revisions"][-1]["shared"] > 0 for r in studies[20]["groups"]["synthesis"]["runs"].values())
    accepted20 = (not b["escapes"] and not b["inconclusive"] and shared and
                  b["accepted"] >= max(2, a["accepted"]) and b["good_per_hour"] >= 1.05*a["good_per_hour"])
    arms = studies[21]["groups"]
    direct, base, trial = (arms[k]["total"] for k in ("clean", "synthesis", "replan"))
    for name, row in arms["replan"]["runs"].items():
        other = arms["synthesis"]["runs"][name]
        require(all(row[k] == other[k] for k in ("first_inference", "first_sha256")), "first call")
    eligible = (not trial["escapes"] and not trial["inconclusive"] and trial["rescued"] > 0 and
                trial["accepted"] >= max(2, base["accepted"]+1) and
                trial["good_per_hour"] > base["good_per_hour"])
    adopted = (eligible and trial["accepted"] >= direct["accepted"] and
               trial["good_per_hour"] >= direct["good_per_hour"])
    return {20: "選択肢" if accepted20 else "不採用",
            21: "選択肢" if adopted else "限定" if eligible else "不採用",
            **{era: "条件付き" if studies[era]["decision"]["conditional"] else "不採用"
               for era in (22, 23)}}


def register():
    studies = {i: decode(read(ROOT/f"e{i}/results.json")) for i in range(20, 24)}
    adoption = decisions(studies)
    lines = ["# E20〜E23 生産台帳索引", "",
             "実験ごとに異なる注文を使用。良品は出荷と独立受入の両方が成立した製品。"
             "秒数は失敗分も含み、モデル起動・外部採点を除く。E22以降は確認処理を含む。"
             "「流出」は隔離研究内の独立受入不合格品で、使用禁止。"
             "質問番号は0始まり。版数は記録された演算グラフの数。", ""]
    for era, study in studies.items():
        lines += [f"## [E{era}](../e{era}/README.md) の試験方式　{adoption[era]}", ""]
        groups = list(study["groups"].items())
        if "exploration" in study:
            groups.append(("exploration/diverse", study["exploration"]))
        for mode, g in groups:
            prefix, _, name = mode.rpartition("/")
            dest = f"../e{era}/" + (prefix+"/" if prefix else "")
            t = g["total"]
            label = "旧E22課題での探索のみ " if prefix else ""
            lines += [f"### {label}[{name}]({dest}{name}/traces.zip)　"
                      f"{t['accepted']}/{t['n']}件・{t['elapsed_s']:.3f}秒・{t['good_per_hour']:.2f}件/時", "",
                      "| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |",
                      "|---|---|---|---:|---:|---:|---:|---:|"]
            for task, r in g["runs"].items():
                verdict = r["status"]
                if r["delivered"]:
                    product = f"{dest}products/{name}-{task}.zip"
                    require(digest(read(ROOT/"e23"/product)) == r["delivery"], "product mismatch")
                    verdict = f"[合格]({product})" if r["accepted"] else "**流出**"
                initial = "○" if r["first"] else "×" if r["first_sha256"] else "未成立"
                query = r.get("query", {}).get("index", "—")
                order = f"../../examples/e{22 if prefix else era}/{task}.json"
                lines.append(f"| [{task}]({order}) | {initial} | {verdict} | {query} | "
                             f"{len(r['revisions']) or '—'} | {r['calls']} | "
                             f"{r['input_tokens']+r['output_tokens']} | {r['elapsed_ns']/1e9:.3f} |")
            lines.append("")
    return "\n".join(lines).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    output = ROOT/"e23/orders.md"
    data = register()
    if parser.parse_args().write:
        save_new(output, data)
    require(read(output) == data, "register drift")
    print("PASS E20–23 orders, decision summary and paired initial calls")
