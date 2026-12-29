"""同一正式字库分别开两套独立句柄。比较原生单行像素并记录 D3 旁路。"""
import ctypes as ct
from hashlib import sha256
import json

from p3_shared import SCALES, STUDY, require
from p3_panels import BONUS


class Surface(ct.Structure):
    _fields_ = [("flags", ct.c_uint32), ("format", ct.c_void_p), ("w", ct.c_int),
                ("h", ct.c_int), ("pitch", ct.c_int), ("pixels", ct.c_void_p)]


class Pixels:
    def __init__(self, raster):
        self.ttf = raster.ttf
        self.draw = self.ttf.TTF_RenderUTF8_Shaded
        self.draw.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_uint32, ct.c_uint32]
        self.draw.restype = ct.POINTER(Surface)
        self.free = raster.sdl.SDL_FreeSurface
        self.free.argtypes = [ct.POINTER(Surface)]
        self.free.restype = None

    def left(self, handle, text):
        left = ct.c_int()
        status = self.ttf.TTF_GlyphMetrics(handle, ord(text[0]), ct.byref(left), None, None, None, None)
        require(status == 0, "无法读取首字边距 " + text)
        return left.value

    def mask(self, handle, text):
        require(all(self.ttf.TTF_GlyphIsProvided32(handle, ord(c)) for c in text), "缺字 " + text)
        image = self.draw(handle, text.encode(), 0xffffffff, 0xff000000)
        require(image, "无法绘制 " + text)
        try:
            r = image.contents
            require(r.pitch >= r.w > 0 and r.h > 0, "字面范围异常")
            data = b"".join(ct.string_at(r.pixels + y*r.pitch, r.w) for y in range(r.h))
            return r.w, r.h, data
        finally:
            self.free(image)


def details(image):
    w, h, data = image
    ys = [y for y in range(h) if any(data[y*w:(y+1)*w])]
    require(ys, "目标名无墨迹")
    return dict(width=w, height=h, ink_y=[ys[0], ys[-1]+1], sha256=sha256(data).hexdigest())


def compare_bonus(env, old, new):
    """D3 回放保存了正式 v1.1.0 的 D2 旧语料顺序摘要。先验旧值，另测新值。"""
    old_name, = old - new
    new_name, = new - old
    require((old_name, new_name) == ("克勒曼楚", "克列缅丘格"), "需重审额外目标变更集合")
    history = json.loads((STUDY / "d3/a3/render.json").read_bytes())["raster"]["bonus"]["replay"]
    raster, out = env.raster, {}
    pixels = Pixels(raster)
    file = env.face(BONUS, 150, "enhanced")[0]
    require(file == "assets/fonts/UoC2D2Bonus4-Bold.ttf", "正式增强粗体路径变化")
    twin = "working/" + file
    require(twin not in raster.files, "重复注册字库")
    raster.files[twin] = raster.files[file]
    for scale in SCALES:
        family, px = env.face(BONUS, scale, "enhanced")
        require(family == file and px == scale*14//100, "额外目标字号变化")
        previous, current = sha256(), sha256()
        changed, padded = [], []
        states = identical = 0
        for strike in (False, True):
            fonts = [raster.handle(f, px, strike) for f in (file, twin)]
            require(fonts[0] != fonts[1], "应独立载入两份字库")
            current_hashes = {}
            for src in sorted(old):
                dst = new_name if src == old_name else src
                left = [pixels.left(h, t) for h, t in zip(fonts, (src, dst), strict=True)]
                require(left[0] == left[1], "首字左边距变化 " + src)
                states += 1
                prefixes = ("", " ") if left[0] < 0 else ("",)
                if len(prefixes) > 1:
                    padded.append(dst)
                current_hashes[dst] = []
                for prefix in prefixes:
                    a, b = [pixels.mask(h, prefix+t) for h, t in zip(fonts, (src, dst), strict=True)]
                    previous.update(sha256(a[2]).digest())
                    current_hashes[dst].append(sha256(b[2]).digest())
                    if src == dst:
                        require(a == b, f"{scale}% 非改名目标字模漂移 {src}")
                        identical += 1
                    else:
                        require(a != b and a[1] == b[1] and not prefix, "改名目标字模或补空格路径异常")
                        for text, mask in ((src, a), (dst, b)):
                            require(mask[:2] == env.extents(file, px, text, strike), "字面与进宽不符")
                        changed.append(dict(strike=strike, old=details(a), new=details(b)))
            require(current_hashes.keys() == new, "新名称映射不完整")
            for name in sorted(new):
                for code in current_hashes[name]:
                    current.update(code)
        ref = history[str(px)]
        require(previous.hexdigest() == ref["ordered_mask_sha256"] and states == ref["name_states"]
                and len(padded) == ref["extra_padded"] == 16, "D2 历史回放不一致")
        require(len(changed) == 2 and changed[0]["new"]["sha256"] != changed[1]["new"]["sha256"],
                "划线未生效")
        out[scale] = dict(px=px, name_states=states, identical_name_states=identical-len(padded),
                          padded_names=sorted(set(padded)), identical_extra_padded=len(padded),
                          changed=changed, old_ordered_sha256=previous.hexdigest(),
                          new_ordered_sha256=current.hexdigest())
    return out


def sudan(env, working, brief):
    """按短名入口区分原始片段、可重建的完整升级标题和地图截取。无控件净宽时只报告进位。"""
    key = "id_hq_name_brief_Sudan_"
    require(len(brief) == 4 and all(r["key"] == key and r["on_map"] and r["persistent"]
                                   and r["selector"] == "SDF" and r["title"] == "苏丹防卫军"
                                   for r in brief), "苏丹部署或独立名称入口有变")
    controls = {}
    for r in env.bindings:
        if r["key"] != key or r["confidence"] != "确认":
            continue
        cid = r["control"]
        def display(obj):
            title = obj.tr(key, "enhanced")
            if cid == "game_hq_upgrade#title":
                return obj.tr("id_hq_upgrade_title", "enhanced", title)
            if cid == "map:hq#name":
                return title[:15]
            return title
        old, new = display(env), display(working)
        widths = {}
        for scale in SCALES:
            font, px = env.face(cid, scale, "enhanced")
            require((font, px) == env.face(cid, scale, "base"), "独立入口受增强替换 " + cid)
            px = px or env.controls[cid]["size"]
            a, b = (env.measure(font, px, text) for text in (old, new))
            require(a >= b, "去掉尾空格反而增加进位 " + cid)
            widths[scale] = dict(px=px, before=a, after=b)
        controls[cid] = dict(before=old, after=new, advance=widths, source=r["source"],
                             condition=r["condition"], fragment=cid=="reminder#item_notification",
                             design_size_only=cid=="map:hq#name")
    require(len(controls) == 6, "苏丹独立入口有变")
    return controls
