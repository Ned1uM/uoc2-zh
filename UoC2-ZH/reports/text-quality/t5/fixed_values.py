"""Separate generated English, passed-in identifiers and literal dictionary entries."""
import dis,marshal,types
from collections import Counter
from cross_inputs import D,ZH,Corpus,table,read,sheet,js,run,require,sha
from prepare import P
FIX=ZH.parent.parent/"uoc2-zh-dynamic-font-feasibility/UoC2-ZH/reports/dynamic-font-feasibility/fixed-english"

def build():
    c=Corpus()
    after,_=c.stage5()
    match=table(FIX/"targets.csv")
    routes=table(FIX/"routes.csv")
    current=[]
    same=[]
    for t in match:
        sample=t["source"]
        if t["id"]:
            n=int(t["id"])
            require(sample.count(c.raw[n])==1,("固定英文原型",n))
            sample=sample.replace(c.raw[n],after[n])
        else:
            require(sample=="Rout Army Group North","固定字面")
        links=[r for r in routes if r["source"]==t["source"]]
        require(links,"无使用条件")
        current.append(dict(n=t["id"],expected=t["source"],prototype=t["display"],draft=sample,
            changed=int(sample!=t["source"]),routes=len(links),contexts=" | ".join(x["scene"]+" "+x["face"] for x in links)))
    require(len(match)==25 and len(routes)==sum(r["routes"] for r in current)==28 and
        [r["n"]for r in current if r["changed"]]==["5658"],"原型的完整匹配范围")
    for n,en in c.eng.items():
        if after[n]==en:
            group=("格式" if n==9711 else "空提示" if n==9240 else "内部候选" if n in {16741,16750}
                else "极简码" if c.rows[n]["k"].startswith("id_hq_name_super_brief") else
                "年份" if c.rows[n]["k"].startswith("id_date_c_") else "按原词条核对")
            same.append(dict(n=n,k=c.rows[n]["k"],text=en.replace(" ","␠"),module=c.rows[n]["module"],
                  kind=group,decision=c.latest[n]))
    require(len(same)==336,"同文数")
    passed=[]
    for r in table(D/"expanded.csv"):
        k=int(r["n"])
        if k in {9984,10000,9711,10289,10300}:
            note={9984:"UI-04 战斗参数，保留原延期安排",10000:"后卫状态实参",
                  9711:"日期区域探针，未推定游戏语言环境",10289:"未选战役单位的空值",10300:"未指定皮肤的空值"}[k]
            passed.append(dict(n=k,case=r["case"],kind=r["evidence"],inputs=r["inputs"],result=r["reviewed"],note=note))
    require([r["result"]for r in passed if r["n"]!=9711]==["防御方装甲加成：20%（entr）","防御方装甲加成：50%（fort）",
         "防御方撤退：100%（rearguard）","单位类型：None","皮肤：None"],"原始实参")
    code=marshal.loads((P.parent/"lib/uoc2/common/sheets/unit_sheet.pyc").read_bytes()[16:])
    renderer,=[x for x in code.co_consts if isinstance(x,types.CodeType) and x.co_name=="_render_unit_sheet"]
    seq=[i.argval for i in dis.get_instructions(renderer) if i.positions.lineno==101]
    require(any(seq[j:j+2]==["unit","name_brief"] for j in range(len(seq))) and
        "name_full" not in renderer.co_names and after[5011]==c.raw[5011],"部队面板标题读取")
    old,new=read(D/"actions/scope-evidence.json")["security"]
    for record,draft in [(old,c.draft),(new,after)]:
        require(record["unit_sheet_args"]==[2,"german",2,draft[5011].format(1,"德国"),draft[5012].format(1,"德国")],
                "全名与短名")
    issues=[dict(n=626,kind="未走词键",detail="过场将英文字面整句送给查词函数。T4 的实配回放仍是英文。",source="t4/decisions.csv"),
            dict(n=10216,kind="备用标签",detail="有选择国籍词条，仍缺实际绑定，不能据此认定固定英文。",source="t1/decisions.csv"),
            dict(n=5012,kind="全名与短名",detail="临时单位接收两个名字。D1 标题读 #5011。全名最终可见位置未证。",
                 source="actions/scope-evidence.json + common/sheets/unit_sheet.pyc:101")]
    stats=dict(targets=len(match),routes=len(routes),faces=Counter(x["face"]for x in routes),
          source_files={k:sha(FIX/k)for k in ("targets.csv","routes.csv")},requires_recheck=[5658],
          same_english=Counter(r["decision"]for r in same),cases=len(passed),live_game=False,prototype_loaded=False)
    return {"fixed.csv":sheet(current),"verbatim.csv":sheet(same),"arguments.csv":sheet(passed),
            "other-paths.csv":sheet(issues),"fixed.json":js(stats)}

if __name__=="__main__":
    run(build)
