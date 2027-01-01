"""Screen all leaves and reconcile numeric changes. No YAML, shard or candidate output."""
from datetime import date
from collections import Counter,defaultdict
from decimal import Decimal
import re
from cross_inputs import (D,WORK,BUILD,STATUS,Corpus,read,table,sheet,js,run,scan,parse,controls,parts,
    require,check_stock_keys,check_dictionary_keys,reviewed_supplements,valid)

PAIRS="() （） [] 【】 “” ‘’ 《》 「」 『』".split()
MONTHS="January February March April May June July August September October November December".split()
MARKS=re.compile(r"[\u200B-\u200F\u00A0\uFEFF\u202F\r\t]|([，。、；：！？])\1|[，。！？；：、（“‘《【] +[\u4e00-\u9fff]|[\u4e00-\u9fff] +[。！？：；、，）”’》】]|[\u4e00-\u9fff][,;!?:][\u4e00-\u9fff]")
SEPARATE=re.compile(r"[）”’》】\u4e00-\u9fff] +[\u4e00-\u9fff]")
UNITS={
    "MPs?":"移动力","CPs?":"指挥点","APs?":"行动点","KMs?|kilomet(?:er|re)s?":"公里|千米",
    "mi|miles?":"英里","mm|millimet(?:er|re)s?":"毫米","cm":"厘米|毫米","inch(?:es)?":"英寸",
    "turns?":"回合","hours?|hrs?":"小时|时|点","tons?":"吨","days?":"日|天","steps?|SPs?":"兵力点",
    "PPs?|prestige":"威望|筹码|声望","hex(?:es)?":"格","trucks?":"卡车","met(?:er|re)s?":"米",
    "weeks?":"周|星期","months?":"月"}
PERCENT={8277:"据 T1 供给判定删绝对 100%",8655:"泥泞受阻概率增 6 个百分点",
         8664:"积雪受阻概率增 4 个百分点",9338:"提高 10 个百分点，上限 100%",
         9671:"提高 10 个百分点恢复到 100%",9685:"提高 10 个百分点恢复到 100%"}
EXTRA={
  585:"1943年2月至3月",593:"1943年3月至4月",615:"1941年春末，",646:"1942年冬末，",
  649:"1942年4月，",653:"1942年5月，",656:"1942年秋末",677:"1941年新年，",685:"1941年2月初，",
  690:"1941年2月中旬，",694:"1943年夏，",715:"1943至1944年之交的冬天，",
  728:"1944年秋季，",736:"1944年8月至9月，",749:"1944年12月",756:"1945年元旦"}

def numbers(s):
    return re.findall(r"\d+",s)

def iso(en,zh):
    words=re.findall(r"[A-Za-z]{3,}",en)
    d,y=numbers(en)
    m=MONTHS.index(words[0].replace("Novemeber","November"))+1
    expected=date(int(y),m,int(d))
    require(re.fullmatch(r"\d{4}年\d+月\d+日",zh) and date(*map(int,numbers(zh)))==expected,("日期",en,zh))
    return expected.isoformat()

def dates(c,after):
    context=defaultdict(list)
    for r in table(D.parent/"t3/scenario_data/contexts.csv"):
        context[int(r["date_n"])].append(r)
    out=[]
    bad=[]
    for n,en in c.eng.items():
        k=c.rows[n]["k"]
        s=after[n]
        reason=""
        if k.startswith("id_date_s_"):
            section="关卡"
            label=iso(en,s)
            require(context[n] and all(r["label"]==label for r in context[n]),("关卡标签",n))
            if "Novemeber" in en:
                require(n==7092,"不明月份")
                reason="英文月份拼写误，按十一月。"
            for r in context[n]:
                if r["mismatch"]=="1":
                    bad.append(r)
                    reason="文字与开局有异，沿用 T3 的逐关判断。"
        elif k.startswith("id_date_c_"):
            section="战役"
            require(re.fullmatch(r"19\d\d(?:-\d\d)?",en) and s==en+("年" if "-"in en else ""),"战役日期")
            label=en
            require(all(r["label"]==label for r in context[n]),"战役标签")
        elif c.rows[n]["module"]=="cinematic" and re.search("19[34][0-9]",en):
            section="过场"
            if n in EXTRA:
                require(s==EXTRA[n],("季节或月份",n))
                label="区间或节令"
            elif n==607:
                require((en,s)==("August 25th, 1939","1939年8月23日"),"签约日期联动")
                label="1939-08-23"
                reason="与 #608 联查，沿用 T4 的签约日纠正。"
            elif n==613:
                require(en.startswith("05:00, ") and s.endswith("凌晨5点"),"过场时刻")
                label=iso(en.removeprefix("05:00, "),s.removesuffix("凌晨5点"))+" 05:00"
            else:
                label=iso(en,s)
        else:
            continue
        out.append(dict(n=n,scope=section,english=en,draft=s,normalized=label,
             contexts=len(context[n]),mismatches=sum(x["mismatch"]=="1" for x in context[n]),note=reason))
    prior=table(D.parent/"t3/scenario_data/date-differences.csv")
    require(len(bad)==14 and sorted(bad,key=str)==sorted(prior,key=str),"开局差异与 T3 不同")
    return out,dict(entries=Counter(r["scope"] for r in out),scenarios=sum(r["contexts"] for r in out
        if r["scope"]=="关卡"),date_differences=len(bad),different_keys=len({x["date_n"] for x in bad}))

def unit_checks(c,after):
    out=[]
    for pattern,zh in UNITS.items():
        expr=re.compile(r"(\d+(?:[.,]\d+)?|\})[ \-]?("+pattern+r")\b",re.I)
        for n,en in c.eng.items():
            s=after[n]
            for m in expr.finditer(en):
                value=m[1].replace(",",".")
                note="同条单位与数值命中，语义沿用前期证据"
                if n in (8608,8644) and m[2]=="MPs":
                    require("5 格" in s and value=="5","枢纽距离")
                    note="按 T1 生成逻辑为 5 格，不能反推移动成本"
                elif n in (3510,3532) or n==9341 and m[2]=="MP":
                    require(m[0].replace(" ","") in s.replace(" ",""),"设备或保留单位")
                    note="保留 MP 或短型号内的拉丁字母单位"
                elif pattern=="cm":
                    require(value+"厘米" in s or str(int(Decimal(value)*10))+"毫米" in s,"厘米换算")
                    note="厘米原值或换算为毫米"
                elif (n,m[0]) in {(362,"6 weeks"),(9119,"3 weeks"),(8014,"2 Turns"),(8015,"3 Turns"),(9862,"0 CP")}:
                    require({362:"六周",9119:"三周",8014:"两回合",8015:"三回合",9862:"不消耗指挥点"}[n]in s,"中文数字")
                    note="用中文数词或明确表示免费"
                else:
                    require(re.search(zh,s) and (value=="}" and parts(s) or value in numbers(s) or
                        value in re.findall(r"\d+\.\d+",s.replace(",","."))),("单位或数值",n,m[0]))
                out.append(dict(n=n,term=m[0],offset=m.start(),check=note))
    diff=set()
    for n,en in c.eng.items():
        s=after[n]
        if "%" in en+s or "个百分点"in s:
            if en.count("%")!=s.count("%"):
                diff.add(n)
            out.append(dict(n=n,term="百分号或百分点",offset="",check=PERCENT.get(n,"百分号数量保持")))
    require(diff==PERCENT.keys()-{9338} and all("个百分点"in after[n] for n in PERCENT if n!=8277),"百分比")
    return sorted(out,key=lambda r:r["n"])

def digit_audit(c,after,dates):
    prior={int(r["n"]):r for r in table(D.parent/"t4/numbers.csv")}
    changes={n for n in after if numbers(after[n])!=numbers(c.raw[n])}
    require(changes==prior.keys()|{2771,7241,8277,8345,8379,8554,8563,8611,8615,8630,9192,9338,
            9453,9545,15805,443,8672},"中文数字增减范围")
    extra={443:"跨年副题终年省写",8672:"同一 3 点耗费不重复，保留另一个触发人数 3"}
    require({n for n in after if numbers(c.draft[n])!=numbers(after[n])}==extra.keys(),"T5 数字改动")
    out=[]
    for n,en in c.eng.items():
        a,b,d,e=[" ".join(numbers(s)) for s in (en,c.raw[n],c.draft[n],after[n])]
        if a==b==d==e:
            continue
        if n in prior:
            require((a,b,e)==tuple(prior[n][k] for k in ("source_numbers","working_numbers","draft_numbers")),("T4 数字",n))
        path=extra.get(n,"")
        if n in prior:
            path="T4 numbers.csv"
        elif not path and n in changes:
            path=c.initial[n]["source"]
        elif not path:
            path="dates.csv" if n in dates else "原有差异，继承原审次"
        if n in (117,7799):
            path+="，战史数量仍待核"
        out.append(dict(n=n,module=c.rows[n]["module"],source=a,working=b,t4=d,t5=e,
             changed=int(b!=e),different=int(a!=e),check=path))
    return out

def balanced(s):
    return not MARKS.search(s) and all(s.count(a)==s.count(b) for a,b in PAIRS)

def build():
    c=Corpus()
    after,edits=c.stage5()
    src=scan()
    ext=reviewed_supplements(BUILD,read(STATUS)["supplements_sha256"])
    check_stock_keys(src,ext)
    work=parse(WORK.read_bytes(),"工作词典")
    check_dictionary_keys(work,src["chi"],ext)
    paths={n:tuple(r["k"].split("/")) for n,r in c.rows.items()}
    require({paths[n] for n in c.eng}==src["eng"].keys() and set(paths.values())==src["chi"].keys(),"叶键")
    require(len(work)==16852 and len({k[0] for k in work})==16797 and len(ext)==11,"词典分支总数")
    trial=work.copy()
    counts=Counter()
    exceptions=[]
    for n,s in after.items():
        path=paths[n]
        require(work[path][0]==c.raw[n] and s,"底稿或空白")
        trial[path]=(s,*work[path][1:])
        if n in c.eng:
            en=src["eng"][path][0]
            require(en==c.eng[n],"英文原始输入")
            require((n==9240 and en==s==" ") or valid(en,s),("参数与换行",n))
        else:
            en=c.eng[c.ids[path[0]+"/default"]]
            require(s==after[c.ids[path[0]+"/default"]] and valid(en,s),("中文附加分支",n))
        require(balanced(s),("成对标点、空格或控制码",n))
        counts.update(dict(format_leaves=bool(parts(s)),lines="\n" in s,controls=bool(controls(s)),
                           digit_leaves=bool(numbers(s) or numbers(en))))
        notes=[]
        if re.search(r"(?:^|\n)[、，。？！；：”）]",s):
            require(n in (8851,8852,16830,16831,16832) and s.startswith("，"),"句首标点")
            notes.append("接续上段的使用次数")
        if SEPARATE.search(s):
            require(n in (2771,2772,3800),"新增分词")
            notes.append("保留配属名分词点")
        if re.search(r"^ | $| \n|\n ",s):
            require(s==c.draft[n],"新增边缘空格")
            if s.rstrip("\n").endswith(" "):
                require(re.search(r" +\n?$",en)[0]==re.search(r" +\n?$",s)[0],"尾空格")
                notes.append("空提示" if n==9240 else "末尾空格与原文一致")
            else:
                require("•" in s or n in (9874,9925,10231),"首空格")
                notes.append("项目符号缩进" if "•" in s else "紧接前段或对齐")
        for note in notes:
            exceptions.append(dict(n=n,k=c.rows[n]["k"],note=note))
    for k,s in ext.items():
        require(not parts(s) and not controls(s) and balanced(s) and s.strip() and "\n"not in s,"补缺格式")
    check_dictionary_keys(trial,src["chi"],ext)
    require(len({paths[n][0] for n,s in after.items() if parts(s)})==185,"参数键数")
    dat,ds=dates(c,after)
    unit=unit_checks(c,after)
    digits=digit_audit(c,after,{r["n"] for r in dat})
    stats=dict(leaves=len(work),keys=len({k[0] for k in work}),english=len(c.eng),additional=len(after)-len(c.eng),
           supplements=len(ext),structure=counts,exceptions=Counter(r["note"] for r in exceptions),dates=ds,
           unit_counts=Counter("percentage" if not str(r["offset"]) else "unit" for r in unit),
           digit_rows=len(digits),different=sum(x["different"] for x in digits),changed=sum(x["changed"] for x in digits),
           changed_here=[x["n"] for x in digits if x["t4"]!=x["t5"]])
    return {"format.json":js(stats),"dates.csv":sheet(dat),"units.csv":sheet(unit),
            "numbers.csv":sheet(digits),"exceptions.csv":sheet(exceptions)}

if __name__=="__main__":
    run(build)
