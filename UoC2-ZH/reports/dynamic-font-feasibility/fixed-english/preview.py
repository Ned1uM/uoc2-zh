"""Native 1:1 SDL_ttf ink comparison on a neutral background, without game screenshots."""
import argparse
import csv
from pathlib import Path
import struct
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import open_env, fit, Pixels, face_name, SCORE, BONUS, VALUE
from fixed_inputs import HERE, FOCUS, require, resources, build, write_or_verify

WHITE, MUTED, GOLD, MINT = (239,243,238), (171,190,201), (243,194,111), (116,226,194)
BG, RULE, PANEL, BAR = (16,28,39), (50,68,78), (24,42,55), (36,55,65)
BOLD = "assets/fonts/NotoSansCJKsc-Bold.otf"
REGULAR = "assets/fonts/NotoSansCJKsc-Regular.otf"


def chunk(kind, data):
    return struct.pack(">I",len(data)) + kind + data + struct.pack(">I",zlib.crc32(kind+data))


class Sheet:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.data = [bytearray(BG*w) for _ in range(h)]

    def rect(self, x, y, w, h, color):
        for j in range(y,y+h):
            self.data[j][3*x:3*(x+w)] = bytes(color*w)

    def paint(self, mask, x, y, color, right=False):
        w = len(mask[0])
        left = x-w if right else x
        ink = [i for i,row in enumerate(mask) if any(row)]
        top = y-(ink[0]+ink[-1]+1)//2
        require(left>=0 and left+w<=self.w and top>=0 and top+len(mask)<=self.h, "preview crop")
        for j,row in enumerate(mask):
            dest = self.data[top+j]
            for i,opacity in enumerate(row):
                if opacity:
                    for c,v in enumerate(color):
                        pos = 3*(left+i)+c
                        dest[pos] = (dest[pos]*(255-opacity) + v*opacity + 127)//255

    def png(self):
        header = struct.pack(">IIBBBBB",self.w,self.h,8,2,0,0,0)
        raw = b"".join(b"\x00"+row for row in self.data)
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",header) + chunk(b"IDAT",zlib.compress(raw,9)) + chunk(b"IEND",b"")


def preview():
    with (HERE/"changed_rows.csv").open(encoding="utf-8-sig",newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["scale"]=="150"]
    examples = [
        ("科尔马包围圈", FOCUS[0], "Score", False),
        ("战斧行动", FOCUS[1], "Score", False),
        ("葡萄牙", "Keep 拯救意大利！ Alive", "Score", False),
        ("塔林-采西斯战役", FOCUS[2], "Score", False),
        ("塔林-采西斯战役", FOCUS[2], "Score", True),
        ("库尔兰包围圈", FOCUS[3], "Score", False),
        ("库尔兰包围圈", FOCUS[3], "Bonus", False)]
    sheet = Sheet(836, 146+len(examples)*92+63)
    trial = build(resources())
    with open_env() as env:
        fit(env,trial)
        px = Pixels(env)
        def label(text,x,y,size,color=WHITE,font=BOLD,right=False):
            sheet.paint(px.run(font,size,text),x,y,color,right)
        label("计分与额外目标",30,39,27)
        label("UI 150%    /    1 : 1    /    离线文字层对照",806,40,16,MUTED,REGULAR,True)
        sheet.rect(30,76,776,1,RULE)
        for x, name, color in [(30,"增强 v1.1.0",GOLD), (430,"固定英文原型",MINT)]:
            sheet.rect(x,99,4,20,color)
            label(name,x+16,109,19,color)
        vf, vs = env.face(VALUE,150,"enhanced")
        for i,(scene,source,role,done) in enumerate(examples):
            row, = [r for r in rows if r["source"]==source and r["face"]==role and
                    r["strike"]==str(done) and (not done or r["value"]=="20/20")]
            y = 151+i*92
            control = "额外目标" if role=="Bonus" else "计分"
            state = "已完成" if done else "未完成"
            label(f"{i+1:02d}    {scene}    /    {control} · {state}",30,y,15,MUTED)
            label(f"余量   {row['old_gap']}  →  {row['gap']} px",806,y,15,MUTED,REGULAR,True)
            size = env.face(SCORE if role=="Score" else BONUS,150,"enhanced")[1]
            for x,mode in [(30,"stable"), (430,"trial")]:
                sheet.rect(x,y+19,376,49,PANEL)
                left = x+13
                rail = int(row["rail"])
                require(rail+int(row["limit"])+int(row["value_px"])==349 and not row["side"],"slot")
                if rail:
                    sheet.rect(left,y+31,rail-11,25,BAR)
                ink = px.run(face_name(role,mode),size,source,done)
                require(len(ink[0])==int(row[mode]),"different advance")
                sheet.paint(ink,left+rail,y+44,WHITE)
                if row["value"]:
                    mask = px.run(vf,vs,row["value"])
                    require(len(mask[0])==int(row["value_px"]),"different value")
                    sheet.paint(mask,left+349,y+44,MINT if done else WHITE,True)
        sheet.rect(30,sheet.h-58,776,1,RULE)
        label("原尺寸字形与横向占位。灰块标记图标栏，纵向居中展示。完成态为条件回放，非实机截图。",
              30,sheet.h-29,14,MUTED,REGULAR)
    return sheet.png()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    write_or_verify({"comparison.png": preview()}, parser.parse_args().record)
