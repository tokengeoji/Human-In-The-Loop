"""Repeat the frozen end-year sensitivity analysis with today's comparison engine."""
from functools import partial
import json

from window_benchmark import HERE, ROOT, HASHES, assess, data, digest
from backend import rehearsal


def main():
    baseline = json.loads((HERE / 'window_results.json').read_bytes())
    version = baseline['version']
    files = {'engine': ROOT / 'backend/engine.py', 'classifier': ROOT / 'backend/classifier.py',
             'training': ROOT / 'backend/train.tsv', 'rehearsal': ROOT / 'backend/rehearsal.py',
             'benchmark': HERE / 'window_benchmark.py'}
    if version['gold'] != HASHES or any(version[k] != digest(path) for k, path in files.items()):
        raise RuntimeError('먼저 python experiments/window_benchmark.py로 현행 결과를 갱신하세요.')

    public = data()['public']
    settings = {'H': 2027, 'other': 2026}
    scenarios = [dict(c, year=settings.get(c['source'], settings['other'])) for c in public]
    output = {'version': dict(version, sensitivity=digest(HERE / 'window_current.py')),
              'years': settings,
              'changed_inputs': [c['id'] for c, p in zip(scenarios, public, strict=True)
                                 if c['year'] != p['year']]}
    for arm, active in [('ai', True), ('rules', False)]:
        results = assess(partial(rehearsal.compare, use_ai=active), {'public': scenarios})['public']
        # Keep the supplementary JSON reproducible. Timings are in window_results.json.
        results['counts'].pop('mean_ms')
        original = {r['id']: r['predicted'] for r in baseline[arm]['public']['results']}
        changes = {}
        for row in results['results']:
            row.pop('ms')
            before = original[row['id']]
            if before != row['predicted']:
                changes[row['id']] = {'before': before, 'after': row['predicted']}
        results['changed_predictions'] = changes
        output[arm] = results
        print(arm, results['counts'], changes)
    target = HERE / 'window_current.json'
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
