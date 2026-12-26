"""Post-hoc input ablations on the archived E5 ranking task, local CPU only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from experiments.rejected.models import FILES, REPO
from experiments.rejected.retrieval import DATE, key, local_model, rank

GOLD = "de4a2bd7c7ad9a15cd8809a10f3b03366c99483a459dd6d8dcca53e92f599860"
RESULTS = "bf71933f7876418eca5b4868fd4f1c5f60e13b48231bb82cc440c698726adbd0"


def frozen(name, expected):
    data = (HERE / name).read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected input digest for {name}")
    return json.loads(data)


def score(model, texts, prefix):
    # Match rejected/retrieval.py::vectorize's one batch per question.
    # The archived implementation hardcodes 'query: ' for every sentence.
    session, tokenizer = model
    batch = tokenizer.encode_batch(["query: " + texts[0], *[prefix + t for t in texts[1:]]])
    ids = np.array([t.ids for t in batch], dtype=np.int64)
    mask = np.array([t.attention_mask for t in batch], dtype=np.int64)
    if any(t.overflowing for t in batch):
        raise ValueError("Unexpected truncation")
    hidden = session.run(None, dict(input_ids=ids, attention_mask=mask,
                                    token_type_ids=np.zeros_like(ids)))[0]
    pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
    vectors = pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-10)
    return vectors[1:] @ vectors[0], int(mask.sum(axis=1).max())


def measure(rows, model, preprocess, prefix):
    details = []
    max_tokens = 0
    for row in rows:
        texts = [preprocess(s) for s in [row["anchor"], *row["candidates"]]]
        scores, length = score(model, texts, prefix)
        max_tokens = max(max_tokens, length)
        order = np.argsort(-scores, kind="stable").tolist()
        answer = row["answer"]
        details.append(dict(
            id=row["id"], order=order,
            position=order.index(answer) + 1 if answer is not None else None,
            cosine_by_index=scores.round(6).tolist(),
        ))
    positions = [d["position"] for d in details if d["position"] is not None]
    negatives = [d for d in details if d["position"] is None]
    metrics = dict(
        positives=len(positions), top1=positions.count(1),
        top3=sum(p <= 3 for p in positions),
        mrr=round(sum(1 / p for p in positions) / len(positions), 4),
        counts_by_rank=[positions.count(p) for p in range(1, 6)],
        no_match=len(negatives),
        no_match_full_lists=sum(len(d["order"]) == 5 for d in negatives),
        max_tokens=max_tokens,
    )
    return dict(metrics=metrics, details=details)


def verify_reference(rows, reference, replay):
    """Check all 24 complete permutations, including questions without an answer."""
    for row, e5, tfidf, actual in zip(
        rows, reference["e5"]["details"], reference["tfidf"]["details"], replay, strict=True
    ):
        lexical = rank(row["anchor"], row["candidates"], mode="tfidf")
        if not (row["id"] == e5["id"] == tfidf["id"] == actual["id"]
                and lexical["order"] == tfidf["order"] and e5["order"] == actual["order"]
                and e5["position"] == actual["position"]):
            raise ValueError(f"Archived ranking mismatch for {row['id']}")


def lexical_comparison(rows, reference):
    # Within each question, compare two candidates under the same frozen TF-IDF.
    ahead, same_top = [], []
    for row, e5, tfidf in zip(rows, reference["e5"]["details"],
                              reference["tfidf"]["details"], strict=True):
        if row["answer"] is None:
            continue
        first = e5["order"][0]
        if tfidf["order"].index(first) < tfidf["order"].index(row["answer"]):
            ahead.append(row["id"])
        if tfidf["order"][0] == first:
            same_top.append(row["id"])
    return dict(e5_first_ahead_of_gold_in_tfidf=ahead, same_first=same_top)


def run():
    rows = frozen("retrieval_gold.json", GOLD)
    reference = frozen("retrieval_results.json", RESULTS)
    model = local_model()
    if model is None:
        raise RuntimeError("Verified .models files are required for offline replay")
    conditions = {}
    for name, preprocess in (
        ("key", key),
        ("date_removed", lambda text: DATE.sub(" ", text).strip()),
        ("raw", lambda text: text),
    ):
        for role in ("query", "passage"):
            conditions[f"{name}_{role}"] = measure(rows, model, preprocess, role + ": ")
    verify_reference(rows, reference, conditions["key_query"]["details"])
    return dict(
        post_hoc=True, gold_sha256=GOLD, reference_sha256=RESULTS,
        model=REPO, model_sha256=FILES, anchor_prefix="query: ",
        no_match_ids=[r["id"] for r in rows if r["answer"] is None],
        reference_lexical_comparison=lexical_comparison(rows, reference),
        conditions=conditions,
    )


if __name__ == "__main__":
    result = run()
    for name, condition in result["conditions"].items():
        print(name, condition["metrics"])
    path = HERE / "prefix_audit.json"
    if path.exists():
        if json.loads(path.read_bytes()) != result:
            raise ValueError("Diagnostic differs from prefix_audit.json, kept both frozen inputs and saved audit")
        print("Reproduced prefix_audit.json")
    else:
        with path.open("x", encoding="utf-8") as output:
            json.dump(result, output, ensure_ascii=False, indent=2)
            output.write("\n")
