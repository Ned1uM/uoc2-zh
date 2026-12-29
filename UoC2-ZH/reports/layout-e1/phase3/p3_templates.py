"""用原版构造逻辑复查普通窗口的单行框。自适应框、输入框与复合控件只保留测量线索。"""
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
import e1_css
from p2_window_native import Runtime, Unmeasurable, at_own_box, pad, _font
from p3_multi_native import English,resolve_english
from p3_shared import SCALES


class Cached:
    """Reuse parsed rule streams. Every call still creates and lays out a fresh widget tree."""
    @lru_cache(maxsize=96)
    def styles(self,css,scale):
        return super().styles(css,scale)


class Original(Cached,English):
    pass


class Chinese(Cached,Runtime):
    pass


def route(c):
    return next((Path(p).stem for p in c.get("css_files",[]) if not p.endswith("/shared.css")),None)


def frame(env,rt,stem,css,scale,record,ids,suffix):
    trial=rt.replay(stem,css,scale,record)
    root=at_own_box(trial.window)
    slots={}
    for full in ids:
        cid=full.removesuffix(suffix) if suffix else full
        label=trial.objects.get(cid)
        text=trial.objects.get(cid+"/text")
        if not label or not text:
            continue
        x,y,w,h=at_own_box(label)
        ux,uy,uw,uh=at_own_box(text)
        left,_,right,_=pad(text.css_node)
        pl,_,pr,_=pad(label.css_node)
        # Restrict to the visible portion of the parent label. Natural widths alone are not limits.
        begin,end=max(0,pl,-x),min(w-pr,root[2]-x)
        for token in ("img","shortcut","checkbox_img","radio_img"):
            other=trial.objects.get(cid+"/"+token)
            if other:
                a,_,b,_=at_own_box(other)
                if b>0:
                    if a<ux:
                        begin=max(begin,a+b)
                    else:
                        end=min(end,a)
        file,px=resolve_english(text.css_node) if isinstance(rt,English) else _font(text.css_node)
        if file not in env.raster.files or not px:
            continue
        slots[full]=dict(room=end-begin-left-right,parent=[x,w],child=[ux,uw],padding=left+right,
                         px=px,file=file,root=root[2],neighbors=[begin,end])
    return slots


def collect(env,ids):
    # Each member of a group is varied alone, never force an entire window to contain wide test strings.
    by_window=defaultdict(set)
    skip=Counter()
    for cid in ids:
        cfg=env.controls[cid]
        if cfg.get("type") not in {"label","button","menu_button","tool_button","checkbox","radio"}:
            continue
        stem,name=cid.split("#",1)
        css=route(cfg)
        if not css or not cfg.get("css_route_source") or cfg["wrap"]!="single_line":
            continue
        suffix=next((s for s in ("@observer","@campaign") if name.endswith(s)),"")
        by_window[stem,css,suffix].add(cid)
    frames={}
    missing=defaultdict(set)
    runtimes={"en":Original(env),"chi":Chinese(env)}
    def miss(why,keys):
        missing[why].update(keys)
    for (stem,css,suffix),group in sorted(by_window.items()):
        for lang,rt in runtimes.items():
            model=rt.template(stem)
            e1_css._synthetic(model,stem,env.controls[min(group)]["css_route_source"])
            names=e1_css._control_keys(model,stem,suffix.lstrip("@"))
            nodes={names[o.address]:o for o in e1_css._walk(model) if names[o.address] in group}
            for scale in SCALES:
                try:
                    natural=frame(env,rt,stem,css,scale,model,group,suffix)
                except (Unmeasurable,ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
                    miss("原版模板需额外图像、动态内容或特定构造 · "+type(exc).__name__,group)
                    continue
                for cid in sorted(group):
                    node=nodes.get(cid)
                    if not node:
                        miss("模板没有对应节点",[cid])
                        continue
                    raw=node.raw
                    was=raw.get("text")
                    had="text" in raw
                    try:
                        # A very short and an intentionally wide value must yield the same independent clip.
                        tests=[]
                        for string in ("i","W"*54):
                            raw["text"]=string
                            tests.append(frame(env,rt,stem,css,scale,model,[cid],suffix).get(cid))
                    except (Unmeasurable,ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
                        miss("替换回放未闭合 · "+type(exc).__name__,[cid])
                        continue
                    finally:
                        if had:
                            raw["text"]=was
                        else:
                            raw.pop("text",None)
                    if None in tests:
                        miss("无独立文字节点",[cid])
                        continue
                    small,big=tests
                    n=natural.get(cid)
                    if not (small["room"]==big["room"] and small["room"]>0 and small["parent"]==big["parent"]
                            and small["root"]==big["root"] and small["file"]==big["file"] and small["px"]==big["px"]
                            and (not n or n["room"]==small["room"])):
                        miss("随内容伸缩或不可见",[cid])
                        continue
                    if (env.face(cid,scale,"en" if lang=="en" else "base")!=(small["file"],small["px"])):
                        miss("字族或字号与第一阶段不符",[cid])
                        continue
                    frames[cid,scale,lang]=small
    stats=dict(windows=len(by_window),eligible=sum(map(len,by_window.values())),
               stable_frames=len(frames),controls=len({k[0] for k in frames}),
               missing={reason:sorted(controls) for reason,controls in missing.items()},
               image_headers={k:v for rt in runtimes.values() for k,v in rt.source_hashes.items()})
    Cached.styles.cache_clear()
    return frames,stats
