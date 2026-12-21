"""Offline fixed-size calt experiment using the game-shipped Windows SDL_ttf."""
import argparse
from contextlib import contextmanager, ExitStack
import ctypes as ct
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from urllib.request import urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from d1_candidates import ARCHIVES, MEMBERS, png, renderer, require, sha, p

FAMILY = 'D1 Context Trial'
TIERS = {'narrow': (14, 0.85), 'extra': (16, 0.72)}
DLL_HASHES = {
    'SDL2.dll': 'b37740a72a7a9706216df9f0134894bb7a850b356fd149398c67d874cbcfacb4',
    'SDL2_ttf.dll': '86febaf2ca137e417808a646b5920cdd10d7093b30a2071abde40b012c923c3d',
}
ARCHIVE_SHA = '299c0be6c960ae37361762eca76f7d0cd516615435bb96c0d4b98a1e70178a07'
SOURCE_SHA = 'b447d7e781f08bc95c4c9f23ba71ed2b8ebb639aa7184485c71c4ca5afcd25c4'


def load_source(archive=None):
    if archive is None:
        repo, version, name = ARCHIVES['smiley']
        with urlopen(f'https://github.com/{repo}/releases/download/{version}/{name}', timeout=60) as response:
            data = response.read(30_000_000)
    else:
        data = Path(archive).read_bytes()
    require(sha(data) == ARCHIVE_SHA, 'Unexpected upstream archive')
    with ZipFile(BytesIO(data)) as archive_file:
        source = archive_file.read(MEMBERS['smiley_ttf'])
    require(sha(source) == SOURCE_SHA, 'Unexpected upstream TrueType font')
    return source


def experiment_samples():
    text_probe = json.loads((HERE.parent / 'probe-evidence.json').read_text('utf8'))['text_probe']
    samples = {item['n']: item['text'] for item in text_probe['unit_150']['extra_samples']}
    chars = set('0123456789' + ''.join(samples.values()))
    require(len(samples) == 7 and len(chars) == 39, 'Unexpected sample inventory')
    return samples, chars, text_probe


def build_faces(source, chars):
    """Build four in-memory faces from the same outline and metric data."""
    from fontTools import subset
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    from fontTools.misc.roundTools import otRound
    from fontTools.misc.transform import Transform
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont

    font = TTFont(BytesIO(source), recalcTimestamp=False)
    options = subset.Options()
    options.name_IDs = ['*']
    options.name_legacy = True
    options.name_languages = ['*']
    options.glyph_names = True
    sub = subset.Subsetter(options=options)
    sub.populate(unicodes=sorted(map(ord, chars)))
    sub.subset(font)
    cmap = font.getBestCmap()
    require(set(cmap) == set(map(ord, chars)), 'Subset coverage mismatch')

    names = {
        1: FAMILY, 3: 'D1ContextTrial-Oblique-1', 4: FAMILY + ' Oblique',
        6: 'D1ContextTrial-Oblique', 16: FAMILY,
    }
    for name in font['name'].names:
        if name.nameID in names:
            name.string = names[name.nameID]

    # Isolate the experiment from upstream GSUB, including its own calt.
    # Leave base-glyph outlines, metrics, and GPOS intact.
    if 'GSUB' in font:
        del font['GSUB']
    original_order = font.getGlyphOrder()
    base = sorted(set(cmap.values()))
    glyph_set = font.getGlyphSet()
    glyf = font['glyf']
    hmtx = font['hmtx'].metrics
    vmtx = font['vmtx'].metrics
    glyph_order = original_order.copy()
    for tier, (_, ratio) in TIERS.items():
        for name in base:
            alias = f'{name}.{tier}'
            pen = TTGlyphPen(glyph_set)
            glyph_set[name].draw(TransformPen(pen, Transform(xx=ratio)))
            glyph = pen.glyph()
            glyf[alias] = glyph
            glyph.recalcBounds(glyf)
            hmtx[alias] = (otRound(hmtx[name][0] * ratio), getattr(glyph, 'xMin', 0))
            vmtx[alias] = vmtx[name]
            glyph_order.append(alias)
    font.setGlyphOrder(glyph_order)

    def serialize(face):
        out = BytesIO()
        face.save(out)
        return out.getvalue()

    faces = {'control': serialize(font)}
    declarations = [
        'languagesystem DFLT dflt;',
        'languagesystem hani dflt;',
        'languagesystem latn dflt;',
        f"@Base = [{' '.join(base)}];",
    ]
    for tier in TIERS:
        declarations.append(f"@{tier} = [{' '.join(f'{name}.{tier}' for name in base)}];")
    for tier in TIERS:
        # The reference only replaces glyphs in GSUB. Keep cmap and glyph
        # inventory identical so the raster uses the same glyph metadata.
        ref = TTFont(BytesIO(faces['control']), recalcTimestamp=False)
        feature = f'feature calt {{ sub @Base by @{tier}; }} calt;'
        addOpenTypeFeaturesFromString(ref, '\n'.join([*declarations, feature]), tables=['GSUB'])
        faces[tier] = serialize(ref)

    features = [*declarations, 'feature calt {']
    # Apply the narrower tier first. Its substitutions remove the glyphs
    # from @Base, so the second tier only acts on runs left untouched.
    for tier, (minimum, _) in reversed(TIERS.items()):
        features += [
            f'  lookup {tier}Run {{',
            f"    sub @Base' {' '.join(['@Base'] * (minimum - 1))} by @{tier};",
            f"    sub @{tier} @Base' by @{tier};",
            f'  }} {tier}Run;',
        ]
    features.append('} calt;')
    addOpenTypeFeaturesFromString(font, '\n'.join(features), tables=['GSUB'])
    faces['contextual'] = serialize(font)
    return faces


def bind(lib, name, result, *args):
    function = getattr(lib, name)
    function.restype = result
    function.argtypes = args
    return function


def bind_game(game):
    dll_dir = Path(game).resolve() / 'bin/win64'
    for name, expected in DLL_HASHES.items():
        require(sha((dll_dir / name).read_bytes()) == expected, f'Wrong SDL build: {name}')
    with os.add_dll_directory(str(dll_dir)):
        sdl = ct.CDLL(str(dll_dir / 'SDL2.dll'))
        ttf = ct.CDLL(str(dll_dir / 'SDL2_ttf.dll'))
    pointer, integer = ct.c_void_p, ct.c_int
    bind(sdl, 'SDL_RWFromConstMem', pointer, pointer, integer)
    bind(sdl, 'SDL_RWclose', integer, pointer)
    bind(ttf, 'TTF_OpenFontRW', pointer, pointer, integer, integer)
    bind(ttf, 'TTF_CloseFont', None, pointer)
    bind(ttf, 'TTF_Init', integer)
    bind(ttf, 'TTF_Quit', None)
    bind(ttf, 'TTF_SizeUTF8', integer, pointer, ct.c_char_p, ct.POINTER(integer), ct.POINTER(integer))
    bind(ttf, 'TTF_SetFontHinting', None, pointer, integer)
    bind(ttf, 'TTF_GetHarfBuzzVersion', None, *([ct.POINTER(integer)] * 3))
    return sdl, ttf


@contextmanager
def font_handle(sdl, ttf, blob, px):
    buffer = ct.create_string_buffer(blob, len(blob))
    rw = sdl.SDL_RWFromConstMem(buffer, len(buffer))
    require(rw, 'SDL_RWFromConstMem failed')
    handle = ttf.TTF_OpenFontRW(rw, 0, px)
    try:
        require(handle, 'SDL_ttf could not open in-memory font')
        ttf.TTF_SetFontHinting(handle, 1)
        yield handle
    finally:
        if handle:
            ttf.TTF_CloseFont(handle)
        sdl.SDL_RWclose(rw)


def measured(ttf, draw, handle, text):
    w, h = ct.c_int(), ct.c_int()
    status = ttf.TTF_SizeUTF8(handle, text.encode('utf8'), ct.byref(w), ct.byref(h))
    require(status == 0, f'TTF_SizeUTF8 failed: {text}')
    rows = draw(handle, text)
    require((w.value, h.value) == (len(rows[0]), len(rows)), f'SDL measure/raster mismatch: {text}')
    return rows


def metrics(rows):
    pixels = b''.join(rows)
    width = len(rows[0])
    ink = [i for i, value in enumerate(pixels) if value]
    require(ink, 'Empty glyph raster')
    x = [i % width for i in ink]
    return {
        'width': width,
        'height': len(rows),
        'ink_bounds': [min(x), ink[0] // width, max(x) + 1, ink[-1] // width + 1],
        'pixels_sha256': sha(pixels),
    }


def expected_tier(text):
    for tier, (minimum, _) in reversed(TIERS.items()):
        if len(text) >= minimum:
            return tier
    return 'control'


def measure_samples(sdl, ttf, faces, samples, px, budget):
    draw = renderer(sdl, ttf)
    with ExitStack() as stack:
        handles = {key: stack.enter_context(font_handle(sdl, ttf, blob, px))
                   for key, blob in faces.items()}

        def draw_face(face, text):
            return measured(ttf, draw, handles[face], text)

        def compare(text):
            original, control, contextual = (
                draw_face(face, text) for face in ('upstream', 'control', 'contextual')
            )
            require((len(original[0]), len(original)) == (len(control[0]), len(control)),
                    f'No-rule subset changed upstream raster dimensions: {text}')
            tier = expected_tier(text)
            require(contextual == draw_face(tier, text), f'Unexpected calt tier {tier}: {text}')
            require(len(contextual) == len(control), f'Surface height changed: {text}')
            if tier != 'control':
                require(len(contextual[0]) < len(control[0]), f'No width reduction: {text}')
            detail = dict(text=text, codepoints=len(text), expected_tier=tier,
                          calt_matches_reference_pixels=True,
                          no_rule_matches_upstream_pixels=original == control,
                          upstream=metrics(original))
            for key, rows in [('rule_off', control), ('calt_on', contextual)]:
                detail[key] = m = metrics(rows)
                m['simulated_margin'] = budget - m['width']
            return detail, (control, contextual)

        short = samples[14796]
        sequence = [(n, draw_face('contextual', samples[n])) for n in [14796, 10379, 14796]]
        require(sequence[0][1] == sequence[-1][1] == draw_face('control', short),
                'Short name changed after rendering a long name on the same handle')

        details, images = {}, {}
        for n, sample in samples.items():
            details[str(n)], images[str(n)] = compare(sample)

        long = samples[10379]
        halves = [long[:len(long) // 2], long[len(long) // 2:]]
        split_images, split_details = [], []
        for segment in halves:
            detail, (base, contextual) = compare(segment)
            require(base == contextual, 'A segment unexpectedly triggered calt')
            split_images.append(contextual)
            split_details.append(detail)
        # Display separate surfaces adjacent to each other without resampling.
        joined = [a + b for a, b in zip(*split_images, strict=True)]
        images['10379 split'] = (joined, joined)
        boundaries = [compare(long[:length])[0] for length in (13, 14, 15, 16)]
        return {
            'simulated_width': budget,
            'samples': details,
            'length_boundaries': boundaries,
            'split': dict(n=10379, segments=split_details, sum_raster_width=len(joined[0])),
            'same_handle_sequence': [
                dict(n=n, **metrics(rows)) for n, rows in sequence
            ],
        }, images


def comparison_sheet(images, px, budget, label):
    first_x, panel_width = 142, 472
    second_x = first_x + panel_width
    width = second_x + panel_width
    row_height = 49 if px == 33 else 38
    top = 72
    height = top + row_height * len(images) + 8
    off_white, mint, orange = (240, 241, 232), (153, 232, 204), (255, 169, 116)
    page = [bytearray(bytes((23, 32, 43)) * width) for _ in range(height)]

    def paint(rows, x, y, ink=off_white):
        require(x >= 0 and x + len(rows[0]) <= width and y + len(rows) <= height, 'Sheet overflow')
        for j, row in enumerate(rows):
            target = page[y + j]
            for i, alpha in enumerate(row):
                if alpha:
                    k = (x + i) * 3
                    for channel, fill in enumerate(ink):
                        target[k + channel] = (target[k + channel] * (255 - alpha) + fill * alpha) // 255

    paint(label(f'UoC2   /   {px} px   /   simulated width {budget} px'), 16, 12, mint)
    paint(label('Unit'), 16, 45)
    paint(label('calt absent'), first_x + 12, 45)
    paint(label('calt on'), second_x + 12, 45)

    for index, (name, pair) in enumerate(images.items()):
        y = top + index * row_height
        if index % 2 == 0:
            for row in page[y:y + row_height]:
                row[:] = bytes((32, 44, 57)) * width
        paint(label(name), 16, y + (row_height - 18) // 2)
        for start, image in zip((first_x, second_x), pair, strict=True):
            x = start + 12
            actual = len(image[0])
            for j in range(y + 4, y + row_height - 4, 4):
                mark = (x + budget) * 3
                page[j][mark:mark + 3] = bytes((83, 126, 121))
            paint(image, x, y + (row_height - len(image)) // 2)
            paint(label(str(actual)), start + panel_width - 39,
                  y + (row_height - 18) // 2, mint if actual <= budget else orange)
    return png(page)


def run_experiment(game, source):
    import fontTools

    samples, chars, base = experiment_samples()
    faces = {'upstream': source, **build_faces(source, chars)}
    labels = (Path(game) / '_packages/base/assets/fonts/LiberationSans-Bold.ttf').read_bytes()
    sdl, ttf = bind_game(game)
    hb = [ct.c_int() for _ in range(3)]
    ttf.TTF_GetHarfBuzzVersion(*(ct.byref(part) for part in hb))
    report = dict(
        build=25892462, live=False, source_sha256=sha(source), label_sha256=sha(labels),
        fonttools=fontTools.__version__, harfbuzz=[part.value for part in hb],
        dll_sha256=DLL_HASHES, characters=''.join(sorted(chars)),
        derivative_family=FAMILY, thresholds=TIERS, hinting='light', sizes={},
    )
    outputs = {}
    require(ttf.TTF_Init() == 0, 'SDL_ttf init failed')
    try:
        with font_handle(sdl, ttf, labels, 15) as label_handle:
            draw = renderer(sdl, ttf)
            for px, scale in ((22, 100), (33, 150)):
                budget = base[f'unit_{scale}']['synthetic_safe_width']
                detail, images = measure_samples(sdl, ttf, faces, samples, px, budget)
                sheet = comparison_sheet(images, px, budget, lambda line: draw(label_handle, line))
                detail['sheet_sha256'] = sha(sheet)
                report['sizes'][str(px)] = detail
                outputs[f'd1-context-{px}.png'] = sheet
    finally:
        ttf.TTF_Quit()
    outputs['d1-context.json'] = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode()
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, default=p.GAME, help='Local game root (Build 25892462)')
    parser.add_argument('--wheel', type=Path, help='Trusted local FontTools 4.69.1 wheel')
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument('--archive', type=Path, help='Local pinned upstream ZIP')
    sources.add_argument('--fetch', action='store_true', help='Read pinned upstream ZIP into memory')
    parser.add_argument('--record', action='store_true', help='Record artifacts instead of verifying')
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))

    for name, data in run_experiment(args.game, load_source(args.archive)).items():
        dest = HERE / name
        require(dest.resolve() == dest and not dest.is_symlink(), f'Unsafe output path: {name}')
        if args.record:
            dest.write_bytes(data)
        else:
            require(dest.read_bytes() == data, f'Artifact mismatch: {name}')
        print(name, sha(data))


if __name__ == '__main__':
    main()
