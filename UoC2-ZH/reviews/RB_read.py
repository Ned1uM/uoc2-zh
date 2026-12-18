import json
from pathlib import Path
src={r['n']:r for p in Path('UoC2-ZH/source').glob('*.jsonl') for r in (json.loads(l) for l in p.read_text(encoding='utf8').splitlines())}
for f in ['E01','E02','E03','E04','E05','E10']:
 rows=[json.loads(l) for l in Path('UoC2-ZH/batches',f+'.jsonl').read_text(encoding='utf8').splitlines()];print('\n###',f,len(rows))
 for r in rows: print(r['n'],repr(src[r['n']]['en']),'|',repr(r['text']))
