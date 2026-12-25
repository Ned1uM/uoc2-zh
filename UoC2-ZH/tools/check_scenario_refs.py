"""Read-only regression of scenario objective references and linked localization."""
import argparse
import json
from collections import defaultdict

from prepare import P, W, read, sha
from delta import parse, scan, yaml
from build_candidate import archive_yaml, digest
from project_status import require
from supplements import (SUPPLEMENT_SHA256, check_dictionary_keys, check_stock_keys,
                         reviewed_supplements as load_supplements, supplement_fingerprint)


TITLE_VARIANTS = {
    'Krivoy Rog': {'克里沃罗格', '克里沃罗格之战'},
    'Kasserine Pass': {'卡塞林隘口', '卡塞林隘口战役'},
    'Monte Cassino': {'卡西诺山', '卡西诺山战役'},
}


def run(version):
    folder = W / 'release' / version
    manifest = read(folder / 'manifest.json')
    archive = folder / manifest['archive']
    require(manifest['version'] == version and sha(archive) == manifest['zip_sha256'], '版本或 ZIP 指纹不符')
    data = archive_yaml(archive)
    require(digest(data) == manifest['yaml_sha256'], '目标引用检查的 YAML 指纹不符')
    fingerprint = supplement_fingerprint(version, manifest.get('supplements_sha256'), None)
    additions = load_supplements(manifest['build'], fingerprint)
    return check_data(data, version, additions=additions)


def reviewed_supplements():
    """Only the separately reviewed, build-specific rows may extend a preview."""
    return load_supplements(read(W.parent / 'PROJECT_STATUS.json')['build'], SUPPLEMENT_SHA256)


def check_keys(candidate, source, *, reviewed=False, additions=None):
    extra = reviewed_supplements() if reviewed else additions or {}
    check_stock_keys(source, extra)
    check_dictionary_keys(candidate, source['chi'], extra)
    require(all(candidate[key][2] == item[-1] for key, item in source['chi'].items()), '候选键型变化')


def check_data(data, version, *, reviewed=False, additions=None):
    """Count upstream gaps even when the review supplies the missing value."""
    candidate = parse(data, version)
    source = scan()
    check_keys(candidate, source, reviewed=reviewed, additions=additions)
    english = source['eng']
    counts = defaultdict(lambda: dict(files=0, objectives=0, references=0, source_missing=0))
    source_missing = []
    pairs = set()
    for path in sorted(P.glob('*/data/**/objectives.yml')):
        relative = path.relative_to(P)
        count = counts[relative.parts[0]]
        records = yaml.safe_load(path.read_text('utf8'))
        require(isinstance(records, list), f'目标表类型异常 {relative}')
        count['files'] += 1
        for item in records:
            count['objectives'] += 1
            for field in ('name_brief', 'name_full', 'description'):
                value = item.get(field)
                if not isinstance(value, str) or not value.startswith('id_'):
                    continue
                count['references'] += 1
                key = (value,)
                if key in source['chi']:
                    continue
                require(key not in english and key not in source['chi'], f'候选缺少原版键 {value}')
                fallback = item.get('name_brief')
                count['source_missing'] += 1
                source_missing.append(dict(file=relative.as_posix(), objective=item.get('id'),
                                           field=field, key=value, brief=fallback,
                                           brief_present=(fallback,) in candidate))
            brief = (item.get('name_brief'),)
            full = (item.get('name_full'),)
            if brief in candidate and full in candidate:
                pairs.add((brief, full))

    same_english = [(a, b) for a, b in pairs if a in english and b in english and english[a][0] == english[b][0]]
    for a, b in same_english:
        require(candidate[a][0] == candidate[b][0], f'同英文目标长短名不一致 {a}/{b}')

    grouped = defaultdict(list)
    for row in read(W / 'translation_status.json')['entries']:
        if row['module'] in {'cities', 'objectives', 'scenario_data'} and row['en']:
            grouped[row['en']].append(row)
    cross_groups = [group for group in grouped.values() if len({r['module'] for r in group}) > 1]
    variants = []
    for group in cross_groups:
        translations = {candidate[tuple(r['k'].split('/'))][0] for r in group}
        if len(translations) > 1:
            en = group[0]['en']
            require(TITLE_VARIANTS.get(en) == translations, f'跨模块同名不一致 {en}: {translations}')
            variants.append(dict(english=en, translations=sorted(translations), ids=[r['n'] for r in group]))
    return dict(version=version, packages=dict(counts), source_missing=source_missing,
                actual_brief_full_pairs=len(pairs), actual_same_english_pairs=len(same_english),
                cross_module_groups=len(cross_groups), allowed_title_variants=variants,
                candidate_missing=0, game_tested=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version')
    parser.add_argument('--report', action='store_true', help='写入本版本的静态检查报告')
    args = parser.parse_args()
    result = run(args.version)
    if args.report:
        path = W / 'reports' / f'{args.version.rsplit("-rc.", 1)[0]}-scenario-refs.json'
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('目标引用检查', sum(v['files'] for v in result['packages'].values()), '文件',
          sum(v['references'] for v in result['packages'].values()), '引用，原版缺键',
          len(result['source_missing']), '候选新增缺键', result['candidate_missing'],
          '跨模块同名组', result['cross_module_groups'])
