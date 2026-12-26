"""Retrospective only. Replay old questions with the current ranking pipeline.

The two old sets lack rubric categories. Their questions were read before
replay to confirm the five-topic cycle; this simulates a participant's choice.
Neither set is a fresh evaluation of the current method.
"""
import json
from hashlib import sha256
from pathlib import Path

from backend import intent, rubric

HERE = Path(__file__).resolve().parent
TOPICS = ('problem', 'ai', 'ux', 'build', 'impact')
SETS = (
    ('recovery_gold.json', 'recovery_results.json', 'T', 20),
    ('search_holdout.json', 'second_results.json', 'H', 16),
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def replay(cases, method):
    details = []
    for i, case in enumerate(cases):
        pages = case['pages']
        topic = TOPICS[i % len(TOPICS)]
        result = intent.recover(pages, case['question'], topic, method=method)
        assert result['model'] == intent.LABELS[method] and not result['limited']
        assert all(rubric.grounded(pages, span) for span in result['rows'])
        order = [span['page'] for span in result['rows']]
        assert sorted(order) == [1, 2, 3, 4]
        rank = order.index(case['answer']) + 1
        details.append(dict(id=case['id'], category=topic, order=order, rank=rank))
    metrics = dict(top1=sum(row['rank'] == 1 for row in details),
                   top2=sum(row['rank'] <= 2 for row in details))
    return dict(metrics=metrics, details=details)


def main():
    paths = [Path(__file__), intent.EXAMPLES, Path(intent.__file__),
             Path(intent.semantic.__file__), Path(rubric.__file__)]
    report = {
        'evaluation': 'retrospective_post_hoc_diagnostic',
        'category_source': 'question order checked manually after original studies; simulated selection',
        'category_cycle': TOPICS,
        'hashes': {path.name: digest(path) for path in paths},
        'sets': {},
    }
    for name, baseline, prefix, count in SETS:
        gold = HERE / name
        original = json.loads((HERE / baseline).read_text(encoding='utf-8'))
        assert digest(gold) == original['data']
        cases = json.loads(gold.read_text(encoding='utf-8'))
        assert len(cases) == count
        assert all(case['id'] == f'{prefix}{n:02d}' and len(case['pages']) == 4
                   and case['answer'] in range(1, 5) for n, case in enumerate(cases, 1))
        methods = {method: replay(cases, method) for method in intent.LABELS}
        report['sets'][name] = dict(data=digest(gold), original_results=baseline,
                                    count=count, methods=methods)
        print(name, {key: value['metrics'] for key, value in methods.items()})
    (HERE / 'replay_results.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
