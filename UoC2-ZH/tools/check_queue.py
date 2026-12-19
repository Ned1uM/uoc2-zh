"""Validate completed review tasks without editing the input, decisions or status."""
from prepare import *
from merge import controls, parts
import sys

q = W / 'review_queue'

def by_id(path):
    rows = lines(path)
    result = {r['n']: r for r in rows}
    if len(rows) != len(result):
        raise ValueError(('duplicate', path))
    return result

def check(complete=False, quiet=False):
    if not __debug__:
        raise ValueError("校验禁止使用 -O")
    active = {}
    for path in (W / 'reviews').glob('*.jsonl'):
        for n in by_id(path):
            if n in active:
                raise ValueError(('overlap', n, path, active[n]))
            active[n] = path.stem
    status = {r['n']: r for r in read(W / 'translation_status.json')['entries']}
    assigned = set()
    batches = accepted_total = pending_total = remaining_total = 0
    summary = quiet or '--summary' in sys.argv
    for path in sorted(q.glob('*.input.jsonl')):
        task = path.name.removesuffix('.input.jsonl')
        inputs = by_id(path)
        if assigned.intersection(inputs):
            raise ValueError(('reassigned', task, assigned.intersection(inputs)))
        assigned.update(inputs)
        target = q / (task + '.jsonl')
        raw = by_id(target) if target.exists() else {}
        pending = q / (task + '.pending.jsonl')
        held = by_id(pending) if pending.exists() else {}
        assert set(held) <= set(raw) <= set(inputs)
        for n, source in inputs.items():
            s = status[n]
            assert s['batch'] != 'A00' and all(s[k] == source[k] for k in ('en','zh','k')), n
            if n not in raw:
                continue
            decision = raw[n]
            assert decision['note'].strip() and decision.get('state') in (None,'存疑'), n
            t = decision.get('text', source['text'])
            e = source['en']
            assert t.strip() and parts(t) == parts(e) and controls(t) == controls(e), n
            assert (t.count('\n'),t.endswith('\n')) == (e.count('\n'),e.endswith('\n')), n
        accepted = {n for n in inputs if active.get(n) == 'R_' + task}
        assert accepted <= set(raw) and not accepted.intersection(held), task
        assert not (set(inputs) - accepted).intersection(active), task
        remaining = set(inputs) - accepted - set(held)
        batches += 1
        accepted_total += len(accepted)
        pending_total += len(held)
        remaining_total += len(remaining)
        if not summary or held or remaining:
            print(task, '清单', len(inputs), '交回', len(raw), '已收录', len(accepted),
                  '转交', sorted(held), '未完成', len(remaining))
        if (complete or '--complete' in sys.argv) and remaining:
            raise ValueError((task,sorted(remaining)))
    if summary:
        print('派工清单', batches, '批', len(assigned), '条，已收录', accepted_total,
              '转交', pending_total, '未完成', remaining_total)

if __name__ == '__main__':
    check()
