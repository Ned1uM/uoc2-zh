"""Produce the offline T5 review page with T4 overlay and the separate unchanged working baseline."""
from collections import defaultdict
import json,re
from cross_inputs import D,Corpus,table,read,require,run

def build():
    c=Corpus()
    rows=table(D/"decisions.csv")
    info=defaultdict(list)
    for r in read(D/"layout/results.json")["increment"]["samples"]:
        if r["profile"]!="enhanced" or r["scale"]!=150:
            continue
        before,after=r["before"],r["after"]
        note=f'{r["control"]}　{r["basis"]}　{before["used"]} → {after["used"]}'
        if after.get("limit") is not None:
            note+=f' / {after["limit"]}'
        for n in r["n"]:
            info[n].append(note+" px")
    for r in table(D/"d1-increment.csv"):
        if r["scale"]=="150":
            info[int(r["n"])].append(f'D1　边框净距 {r["frame"]} px　蓝字间隔 {r["label_gap"]} px　模型重叠像素 {r["before_hits"]} → {r["hits"]}')
    holds={4457:"三级工程提醒仅量短名片段，未获完整名单。",
        5012:"预览收到了全名，部队白字读短名 #5011，全名显示位置仍不明。",
        5658:"计分前缀仍为 Destroy。若采纳，固定英文实验需要重测整串。",
        15983:"UI 150% 下已贴边，100% 和 200% 下分别越过 1 和 2 px。未改字体，尚未实机。",
        8672:"普通入格成本和耗尽移动力的特殊分支均已回放。UI 150% 仅余 2 px。"}
    groups=[["移动图例","8173 8288 8672 9968"],["警卫队与特遣队","5011 5012 5013 5014"],
            ["司令部称谓","4457 4665 4666 486 7655 7662"],["地名与目标","819 903 5445 5446 5946 6711"],
            ["D1 白字","11673 13287 14886 15982 15983"],["固定英文与参数","5658 9987 9988 9989 10000 10048"],
            ["保留原疑问","117 4900 7799"]]
    ids={r["n"] for r in rows}
    require(len(ids)==len(rows)==230 and all(set(group.split())<=ids for _,group in groups),"导航编号")
    for r in rows:
        n=int(r["n"])
        r.update(module=r["groups"].split()[-1],en=c.eng.get(n,"中文独有复数分支，随默认值联查"),
            focus=r["t4"],followup="",working_line=c.meta[n]["working_line"],
            hold=" ".join(filter(None,(r["note"],holds.get(n)))),layout="\n".join(dict.fromkeys(info[n])),
            prior=c.raw[n] if c.raw[n]!=r["before"] else "")
    page=(D.parent/"t1/review.template.html").read_text(encoding="utf8")
    page=page.replace("游戏机制与操作","跨模块一致性").replace("精校　·　T1","精校　·　T5")
    page=page.replace("左侧为现行工作稿，绿色为建议稿。所有建议均未合并。证据限于本地资料与离线验证。",
        "230 条交叉复核记录。左侧已叠加 T1 至 T4 的建议，绿色为 T5 修订。均未合并，也未实机。")
    page=page.replace("“沿用”指已有依据的短标签。待补证和暂缓不计通过。",
        "保留仅指此项交叉检查不作新增改动。待补证不计通过。宽度为 UI 150% 增强样式。")
    page=page.replace('当前工作稿','T5 复核前').replace('基线 · ','此前 · ').replace('P3 文句','P3 格式与文句')
    page=page.replace(',"保护样本","暂缓","保留","沿用"',',"保留"')
    page=page.replace('if(r.layout)', 'if(r.prior)det.append(block("原工作稿 · 尚未应用任何建议",r.prior));if(r.layout)')
    page=re.sub(r"const modules=.*?;",'const modules={names:"跨模块专名",actions:"机制与操作",editorial:"地名、日期与文体"};',page)
    page=page.replace('r.batch==="milestones"?"里程碑":modules[r.module]','modules[r.module]')
    page=re.sub(r"for\(const \[label,q\] of .*?\)\$\(",lambda m:"for(const [label,q] of "+json.dumps(groups,ensure_ascii=False)+")$(",page)
    page=page.replace('r.en,r.reason','r.en,r.layout,r.hold,r.prior,r.evidence,r.reason')
    payload=json.dumps(rows,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    require(json.loads(payload)==rows and page.count("__ROWS__")==1,"页面数据")
    return {"review.html":page.replace("__ROWS__",payload).encode()}

if __name__=="__main__":
    run(build)
