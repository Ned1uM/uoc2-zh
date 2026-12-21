"""Held-out width checks. Synthetic names are test inputs, not translations."""
import argparse
from contextlib import ExitStack
import csv
from io import StringIO
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
MODES = ('control', 'narrow', 'extra')
# Locked before looking at the first run. Same lengths, different amounts of punctuation.
NUMBERS = ('1', '8', '11', '88', '111', '888')
BODIES = ('摩托化步兵师（缺编）', '步兵师（摩托化）（缺编）',
          '“半人马”装甲师（缺编）', '“法西斯青年”装甲师',
          '“的里雅斯特”摩托化步兵师', '“半人马”摩托化步兵师（缺编）',
          '“法西斯青年”摩托化步兵师（缺编）')
SHORT_IDS = (10386, 12379, 12408, 13210)


def fixtures():
    probe = json.loads((HERE.parent/'probe-evidence.json').read_text('utf8'))
    fixed = probe['text_probe']['unit_150']['extra_samples']
    alphabet = set('0123456789'+''.join(case['text'] for case in fixed))
    snapshot = json.loads((HERE.parents[2]/'translation_status.json').read_text('utf8'))
    names = {r['n']:r['text'] for r in snapshot['entries'] if r['n'] in SHORT_IDS}
    samples = [(str(n), names[n]) for n in SHORT_IDS]
    samples.extend(('synthetic', '第'+number+body) for body in BODIES for number in NUMBERS)
    return samples,alphabet


def record(ctx, sdl, ttf, faces, samples):
    raster = ctx.renderer(sdl, ttf)
    output = StringIO()
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow(['source','text','length','px','budget','mode','control_px','narrow_px',
                     'extra_px','context_px','widest_0','widest_10'])
    for px,budget in ((22,232),(33,349)):
        with ExitStack() as pool:
            handles = {k:pool.enter_context(ctx.font_handle(sdl,ttf,faces[k],px))
                       for k in (*MODES,'contextual')}
            for origin,text in samples:
                imgs = {k:raster(handle,text) for k,handle in handles.items()}
                matches = [k for k in MODES if imgs[k]==imgs['contextual']]
                if len(matches)!=1:
                    raise ValueError(f'Cannot classify {text} at {px}: {matches}')
                widths = {k:len(img[0]) for k,img in imgs.items()}
                best = [next((k for k in MODES if widths[k] <= limit),'none')
                        for limit in (budget,budget-10)]
                writer.writerow([origin,text,len(text),px,budget,matches[0],
                                 *(widths[k] for k in (*MODES,'contextual')),*best])
    return output.getvalue().encode('utf8')


def compare_thresholds(ctx, sdl, ttf, faces, alternative, samples):
    """Only the trigger for the third tier changes. Both variants are actually rendered."""
    draw = ctx.renderer(sdl, ttf)
    output = StringIO()
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow(['source','text','px','threshold16_px','threshold17_px'])
    for px in (22,33):
        with ExitStack() as pool:
            refs = {k:pool.enter_context(ctx.font_handle(sdl,ttf,faces[k],px))
                    for k in ('narrow','contextual')}
            trial = pool.enter_context(ctx.font_handle(sdl,ttf,alternative,px))
            for origin,text in samples:
                original = ctx.measured(ttf,draw,refs['contextual'],text)
                candidate = ctx.measured(ttf,draw,trial,text)
                expected = ctx.measured(ttf,draw,refs['narrow'],text) if len(text)==16 else original
                if candidate!=expected:
                    raise ValueError(f'Threshold substitution differs for {text}')
                writer.writerow([origin,text,px,len(original[0]),len(candidate[0])])
    return output.getvalue().encode('utf8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--fetch', action='store_true')
    source.add_argument('--archive', type=Path)
    parser.add_argument('--wheel', type=Path)
    parser.add_argument('--record', action='store_true')
    args=parser.parse_args()
    if args.wheel:
        sys.path.insert(0,str(args.wheel.resolve()))
    import d1_context as ctx
    import d1_isolation as iso
    if not __debug__:
        raise RuntimeError('Disable Python optimization')
    baseline,_=iso.check_baseline()
    samples,chars=fixtures()
    from unittest.mock import patch
    source_bytes=ctx.load_source(args.archive)
    faces=ctx.build_faces(source_bytes,chars)
    iso.require(ctx.TIERS=={'narrow':(14,0.85),'extra':(16,0.72)},'Unexpected starting tiers')
    with patch.dict(ctx.TIERS, extra=(17,0.72)):
        alternative=ctx.build_faces(source_bytes,chars)['contextual']
    original=list(ctx.experiment_samples()[0].items())
    with os.add_dll_directory(str(iso.probe.BIN)):
        sdl,ttf=ctx.bind_game(iso.probe.GAME)
        iso.require(ttf.TTF_Init()==0,'SDL_ttf init')
        try:
            result=record(ctx,sdl,ttf,faces,samples)
            paired=compare_thresholds(ctx,sdl,ttf,faces,alternative,samples+original)
        finally:
            ttf.TTF_Quit()
    iso.require(baseline==iso.check_baseline()[0],'Baseline changed')
    for name,data in [('d1-holdout.csv',result),('d1-threshold.csv',paired)]:
        dest=HERE/name
        if args.record:
            iso.require(not dest.is_symlink(),'Unexpected symlink')
            dest.write_bytes(data)
        else:
            iso.require(dest.read_bytes()==data,'Archive differs: '+name)
    print(len(samples),'held-out inputs at 22 and 33 px')


if __name__=='__main__':
    main()
