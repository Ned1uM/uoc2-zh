"""D1: isolated filename lookup, SDL_ttf raster and fixed-size title comparison.
Run against the verified Windows build only. No game process or installation.
"""
import argparse
import ctypes as ct
from dataclasses import asdict
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path
import shutil
import struct
import sys
from urllib.request import urlopen
import uuid
from zipfile import ZipFile
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_isolation as iso
from d1_isolation import probe as p, require

ARCHIVES = {
    'glow': ('welai/glow-sans', 'v0.93', 'GlowSansSC-Condensed-v0.93.zip'),
    'smiley': ('atelier-anchor/smiley-sans', 'v2.0.1', 'smiley-sans-v2.0.1.zip'),
}
MEMBERS = {'glow': 'GlowSansSC-Condensed-Bold.otf',
           'smiley_otf': 'SmileySans-Oblique.otf', 'smiley_ttf': 'SmileySans-Oblique.ttf'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def candidates(folder):
    pins = {line[66:]: line[:64] for line in (HERE/'G5-review.md').read_text('utf8').splitlines()
            if line[64:66] == '  ' and line.endswith(('.zip', '.otf', '.ttf'))}
    result = {}
    for tag, (repo, version, name) in ARCHIVES.items():
        if folder:
            data = (folder/name).read_bytes()
        else:
            url = f'https://github.com/{repo}/releases/download/{version}/{name}'
            with urlopen(url, timeout=60) as resp:
                data = resp.read(72000000)
        require(sha(data) == pins[name], f'Unexpected archive: {name}')
        with ZipFile(BytesIO(data)) as z:
            for key, member in MEMBERS.items():
                if key.startswith(tag):
                    raw = z.read(member)
                    require(sha(raw) == pins[member], f'Unexpected font: {member}')
                    result[key] = raw
    return result


class Surface(ct.Structure):
    _fields_ = [('flags',ct.c_uint32), ('format',ct.c_void_p), ('w',ct.c_int),
                ('h',ct.c_int), ('pitch',ct.c_int), ('pixels',ct.c_void_p)]


def renderer(sdl, ttf):
    draw = ttf.TTF_RenderUTF8_Shaded
    draw.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_uint32, ct.c_uint32]
    draw.restype = ct.POINTER(Surface)
    sdl.SDL_FreeSurface.argtypes = [ct.POINTER(Surface)]
    sdl.SDL_FreeSurface.restype = None

    def raster(handle, text):
        img = draw(handle, text.encode(), 0xffffffff, 0xff000000)
        require(img, 'No SDL surface')
        try:
            s = img.contents
            require(s.pitch >= s.w > 0 and s.h > 0, 'Invalid indexed surface')
            return [ct.string_at(s.pixels+y*s.pitch, s.w) for y in range(s.h)]
        finally:
            sdl.SDL_FreeSurface(img)
    return raster


def png(rows):
    def chunk(kind, b):
        return struct.pack('>I', len(b))+kind+b+struct.pack('>I', zlib.crc32(kind+b))
    head = struct.pack('>IIBBBBB', len(rows[0])//3, len(rows), 8, 2, 0, 0, 0)
    pixels = b''.join(b'\0'+r for r in rows)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',head)+chunk(b'IDAT',zlib.compress(pixels,9))+chunk(b'IEND',b'')


def compare_sheet(rasters, budget, label, scale):
    """Right-aligned raw indexed SDL rasters at 1:1. No text resampling."""
    left, anchor, width = 168, 728, 842
    line = 40 if scale == 100 else 55
    height = 64+len(rasters)*(line*3+12)
    bg, alternate = (20,29,38), (26,38,49)
    white, amber, teal = (244,242,232), (255,177,103), (102,218,194)
    canvas = [bytearray(bg*width) for _ in range(height)]

    def paint(image, x, y, color=white):
        require(0 <= x <= width-len(image[0]) and 0 <= y <= height-len(image), 'Sheet overflow')
        for j, row in enumerate(image):
            for i, alpha in enumerate(row):
                if alpha:
                    k = (x+i)*3
                    for channel, value in enumerate(color):
                        linebuf = canvas[y+j]
                        linebuf[k+channel] = (linebuf[k+channel]*(255-alpha)+value*alpha)//255

    paint(label(f'UoC2   /   {scale}%   /   {22*scale//100} px'), 16, 15)
    paint(label(f'{budget} px   simulated'), anchor-budget+8, 15, teal)
    paint(label('Width'), anchor+32, 15)
    y = 52
    for idx, (n, items) in enumerate(rasters.items()):
        if idx % 2:
            for row in canvas[y-4:y+3*line+4]:
                row[:] = bytearray(alternate*width)
        for key, caption in [('base','Base'),('glow','Glow'),('smiley_ttf','Smiley')]:
            image = items[key]
            w = len(image[0])
            for j in range(y, y+line):
                if j%5 < 3:
                    x = (anchor-budget)*3
                    canvas[j][x:x+3] = bytes((52,113,108))
            paint(label(str(n)), 16, y+line//2-10, teal)
            paint(label(caption), 87, y+line//2-10)
            require(anchor-w >= left, 'Check width')
            paint(image, anchor-w, y+(line-len(image))//2)
            paint(label(str(w)), anchor+32, y+line//2-10, teal if w<=budget else amber)
            y += line
        y += 12
    return png(canvas)


def setup_scratch(paths, tracker):
    app, Scratch, env = iso.native_scratch(paths, tracker)
    for name in ('_extents','text_extents_no_css','font_properties_no_css'):
        setattr(Scratch, name, p.native('engine/gl/scratch.pyc', 'Scratch.'+name, env,
                                        (0,) if name == '_extents' else None))
    app.scratch = scratch = Scratch()
    scratch._fonts = {}
    ctx = {'app':app, 'ceil':math.ceil, 'R':p.Rect}
    for name in ('scale_int','adjust_font','align_with_font','painted_text_rect'):
        ctx[name] = p.native('tools/draw.pyc', name, ctx)
    return scratch, ctx


def open_font(ttf, path, size):
    h = ttf.TTF_OpenFont(str(path).encode('utf8'), size)
    require(h, 'Direct SDL open failed')
    ttf.TTF_SetFontHinting(h, ttf.TTF_HINTING_LIGHT)
    return h

def experiment(work, blobs, sdl, ttf):
    from fontTools.ttLib import TTFont
    archive = json.loads((HERE.parent/'probe-evidence.json').read_text('utf8'))['text_probe']
    common = archive['unit_150']['extra_samples']
    chars = set('0123456789'+''.join(x['text'] for x in common))
    require(len(chars)==39, 'Unexpected sample set')
    report = dict(build=25892462, language='chi', live=False, fonts={}, samples={}, sheets={})
    raster = renderer(sdl, ttf)
    mods, user = work/'mods', work/'user'
    mods.mkdir()
    user.mkdir()
    language = user/'UoC2_ZH_Proofread'/iso.LANGUAGE_FILE
    language.parent.mkdir(parents=True)
    shutil.copyfile(p.INSTALLED/iso.LANGUAGE_FILE, language)
    paths = iso.isolated_paths(mods,user)
    paths._build_package_list(False)
    _, baseline = iso.load_style(paths, 'unit.yml')
    label_font = open_font(ttf, p.FONT_DIR/'LiberationSans-Bold.ttf', 16)
    tracker = iso.TrackingTTF(ttf)
    images = {}
    try:
        for key in ('base', *MEMBERS):
            original = p.FONT_DIR/'NotoSerifCJKsc-Bold.otf'
            if key != 'base':
                family = 'D1'+key.replace('_','')
                pkg = mods/family
                patch = pkg/iso.PATCH
                patch.parent.mkdir(parents=True)
                patch.write_text(f'unit_font:\n  font_family: {family}\n',encoding='utf8')
                original = pkg/'assets/fonts'/MEMBERS[key]
                original.parent.mkdir(parents=True)
                original.write_bytes(blobs[key])
                paths._disabled_packages = {str(x) for x in mods.iterdir() if x != pkg}
                paths._build_package_list(False)
                require([x for x in paths._packages if Path(x).parent==mods] == [str(pkg)], 'Multiple candidate packages')
            files, unit = iso.load_style(paths, 'unit.yml')
            title = unit['unit_font']
            if key!='base':
                require(files[-1]==patch and unit=={**baseline,'unit_font':{**baseline['unit_font'],'font_family':family}},
                        'Unexpected title patch')
            scratch, ctx = setup_scratch(paths, tracker)
            requested = scratch._ttf_font_filename(scratch._fake_css_node(**title),None)
            packet = dict(family=title['font_family'], requested=requested, source=original.name,
                          source_sha256=p.sha(original), signature=original.read_bytes()[:4].hex())
            with TTFont(original,lazy=True) as face:
                cmap = face.getBestCmap()
                packet['coverage'] = sum(bool(cmap.get(ord(ch))) for ch in chars)
                require(packet['coverage']==39,'Missing sample character')
            if key != 'base':
                require(requested == family+'-Bold.ttf','Unexpected filename')
                alias = original.with_name(requested)
                if original.suffix=='.otf':
                    otf = alias.with_suffix('.otf')
                    original.rename(otf)
                    original = otf
                    require(paths.font_dir_abs(otf.name) and paths.font_dir_abs(requested) is None,
                            'OTF-only negative control failed')
                    packet['otf_only_miss'] = True
                shutil.copyfile(original,alias)
                expected = alias
            else:
                expected = original
            require(Path(paths.font_dir_abs(requested))==expected,'Wrong package selected')
            for scale in (100,150):
                old = archive[f'unit_{scale}']
                right, budget = old['optimistic_anchor_px'], old['synthetic_safe_width']
                low, high = old['synthetic_vertical_bounds']
                factor = scale/100
                scaled,_ = ctx['adjust_font'](title, factor, None)
                handle = scratch._ttf_font(scratch._fake_css_node(**scaled), None)
                path,size = tracker.opens[handle]
                require(size==int(22*factor) and path==expected,'Unexpected open')
                packet['opened_sha256'] = p.sha(path)
                require(packet['opened_sha256']==packet['source_sha256'],'Content changed')
                direct = open_font(ttf, original, size)
                try:
                    for case in old['extra_samples']:
                        n,text = str(case['n']),case['text']
                        rect = asdict(ctx['painted_text_rect'](None, title, text,
                            (right,ctx['scale_int'](unit['unit_h'],factor)),factor,None,'midright'))
                        if key=='base':
                            require(rect==case['attempts'][0]['rect'],'Baseline mismatch')
                        img = raster(handle,text)
                        require(img==raster(direct,text),'Direct and selected font rasters differ')
                        w,h = len(img[0]),len(img)
                        require((w,h)==(rect['w'],rect['h']), 'Renderer and rect differ')
                        bearing = ct.c_int()
                        require(ttf.TTF_GlyphMetrics(handle,ord(text[0]),ct.byref(bearing),
                                                     None,None,None,None)==0,'Leading glyph missing')
                        require(bearing.value>=0,'Scratch would adjust negative left bearing')
                        ink_rows = [rect['y']+j for j,line in enumerate(img) if any(line)]
                        pixels = b''.join(img)
                        metrics = dict(rect=rect, surface=[w,h], ink_pixels=len(pixels)-pixels.count(0),
                                       ink_y=[min(ink_rows),max(ink_rows)+1],first_bearing=bearing.value,
                                       pixels_sha256=sha(pixels),margin=budget-w,
                                       fits=w<=budget and low<=rect['y'] and rect['y']+h<=high)
                        report['samples'].setdefault(str(scale),{}).setdefault(n,{})[key]=metrics
                        images.setdefault(scale,{}).setdefault(n,{})[key]=img
                finally:
                    ttf.TTF_CloseFont(direct)
            if key!='base':
                packet['direct_and_alias_equal'] = True
            report['fonts'][key] = packet
        paths._disabled_packages={str(x) for x in mods.iterdir()}
        paths._build_package_list(False)
        require(iso.load_style(paths,'unit.yml')[1]==baseline,'Restore failed')
        require(p.sha(language)==p.sha(p.INSTALLED/iso.LANGUAGE_FILE),'Language changed')
        sheets = {}
        for scale, samples in images.items():
            budget=archive[f'unit_{scale}']['synthetic_safe_width']
            sheets[scale]=compare_sheet(samples,budget,lambda text:raster(label_font,text),scale)
            report['sheets'][str(scale)]=sha(sheets[scale])
        return report,sheets
    finally:
        for h in tracker.opens:
            ttf.TTF_CloseFont(h)
        ttf.TTF_CloseFont(label_font)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    source=cli.add_mutually_exclusive_group(required=True)
    source.add_argument('--archives', type=Path, help='Directory of verified upstream ZIPs')
    source.add_argument('--fetch', action='store_true',help='Read pinned public release ZIPs into memory')
    cli.add_argument('--wheel',type=Path,help='Trusted local FontTools 4.69.1 wheel')
    cli.add_argument('--record',action='store_true',help='Write three research artifacts instead of verifying')
    args=cli.parse_args()
    require(__debug__, 'Optimized Python not supported')
    if args.wheel:
        sys.path.insert(0,str(args.wheel.resolve()))
    before,_=iso.check_baseline()
    scope=json.loads((HERE/'d1-isolation-result.json').read_text('utf8'))
    for rel, fingerprint in scope['extra_hashes'].items():
        require(p.sha(p.GAME/rel)==fingerprint,'Additional module mismatch')
    blobs=candidates(args.archives)
    work=HERE/('d1-fonts-'+uuid.uuid4().hex)
    work.mkdir()
    try:
        with os.add_dll_directory(str(p.BIN)):
            sdl,ttf=p.bind_ttf()
            require(ttf.TTF_Init()==0,'SDL_ttf unavailable')
            try:
                report,sheets=experiment(work,blobs,sdl,ttf)
            finally:
                ttf.TTF_Quit()
    finally:
        require(work.resolve().parent==HERE and not work.is_symlink(),'Bad cleanup root')
        shutil.rmtree(work)
    require(iso.check_baseline()[0]==before,'Baseline changed')
    outputs={'d1-candidates.json':(json.dumps(report,indent=2)+'\n').encode(),
             **{f'd1-candidates-{scale}.png':data for scale,data in sheets.items()}}
    for name,data in outputs.items():
        dest=HERE/name
        require(dest.resolve().parent==HERE and not dest.is_symlink(),'Bad output path')
        if args.record:
            dest.write_bytes(data)
        else:
            require(dest.read_bytes()==data,f'Artifact mismatch: {name}')
        print(name,sha(data))


if __name__=='__main__':
    main()
