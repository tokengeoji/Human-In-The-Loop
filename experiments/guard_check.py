"""Regression only. Replay the deployed review path on the original 12 documents."""
from hashlib import sha256
from inspect import getsource
import json
from time import perf_counter

from backend import loop, rubric
from experiments.measure_loop import HERE, digest, metrics


def run():
    gold = HERE / "rubric_gold.json"
    baseline = HERE / "loop_results.json"
    ref = json.loads(baseline.read_bytes())
    assert digest(gold) == ref["inputs"][gold.name]
    assert digest(HERE.parent / "backend/rubric.py") == ref["inputs"]["rubric.py"]
    assert digest(HERE / "measure_loop.py") == ref["inputs"]["measure_loop.py"]
    docs = json.loads(gold.read_bytes())
    details, changes = [], []
    for doc, before in zip(docs, ref["arms"]["hybrid"]["details"], strict=True):
        assert doc["id"] == before["id"]
        start = perf_counter()
        rows = loop.review({"pages": doc["pages"]})["rows"]
        seconds = round(perf_counter() - start, 5)
        predictions = {}
        for row in rows:
            key, e = row["key"], row["evidence"]
            assert not e or rubric.grounded(doc["pages"], e)
            pred = dict(status=row["status"], page=e["page"] if e else 0,
                        span=[e["start"], e["end"], e["offset"], len(e["quote"])] if e else None)
            predictions[key] = pred
            if pred != before["predictions"][key]:
                changes.append(dict(id=doc["id"], key=key, before=before["predictions"][key],
                                    after=pred, caution=row.get("caution")))
        details.append(dict(id=doc["id"], predictions=predictions, seconds=seconds))
    sources = {f.__name__: sha256(getsource(f).encode()).hexdigest() for f in (loop.guard, loop.review)}
    return dict(regression=True, inputs=ref["inputs"], function_sha256=sources,
                metrics=metrics(details, docs), changes=changes, details=details)


if __name__ == "__main__":
    result = run()
    print(result["metrics"])
    path = HERE / "guard_results.json"
    if path.exists():
        saved = json.loads(path.read_bytes())
        for record in (saved, result):
            del record["metrics"]["seconds"]
            for doc in record["details"]:
                del doc["seconds"]
        if saved != result:
            raise ValueError("Regression changed, preserved original results")
    else:
        with path.open("x", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write("\n")
