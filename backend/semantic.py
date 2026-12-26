"""Local second-look search. Only model assets persist across requests."""
from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from experiments.rejected.models import FILES, ROOT, verified
from .rubric import compact, grounded, passages

CAP = 60
E5 = 'multilingual-e5-small'
FALLBACK = '문자 TF-IDF'
_model_lock = Lock()


@lru_cache(maxsize=1)
def local_model():
    """Use only the installer's pinned, verified local assets. Never call install()."""
    if not all(verified(ROOT / Path(name).name, digest) for name, digest in FILES.items()):
        return None
    import onnxruntime as ort
    from tokenizers import Tokenizer

    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.add_session_config_entry('session.intra_op.allow_spinning', '0')
    session = ort.InferenceSession(str(ROOT / 'model_quantized.onnx'), options,
                                   providers=['CPUExecutionProvider'])
    tokenizer = Tokenizer.from_file(str(ROOT / 'tokenizer.json'))
    # Disable the Unigram subword cache so it cannot retain fragments of drafts.
    tokenizer.model._resize_cache(0)
    tokenizer.enable_truncation(max_length=192)
    tokenizer.enable_padding(pad_id=1, pad_token='<pad>')
    return session, tokenizer


def vectors_for(texts):
    """Mean-pool unpadded E5 token vectors, normalize, then rank by cosine."""
    with _model_lock:
        model = local_model()
        if model is None:
            return None
        session, tokenizer = model
        batches = []
        # Similar lengths within each batch reduce padding. Restore document order.
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        for pos in range(0, len(order), 10):
            batch = tokenizer.encode_batch([texts[i] for i in order[pos:pos + 10]])
            ids = np.array([t.ids for t in batch], dtype=np.int64)
            mask = np.array([t.attention_mask for t in batch], dtype=np.int64)
            hidden = session.run(None, dict(input_ids=ids, attention_mask=mask,
                                             token_type_ids=np.zeros_like(ids)))[0]
            weights = mask.astype(np.float32)
            pooled = (hidden * weights[:, :, None]).sum(axis=1) / weights.sum(axis=1, keepdims=True)
            batches.append(pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-10))
        vectors = np.concatenate(batches)[np.argsort(order)]
        return vectors if np.isfinite(vectors).all() else None


def _neural(question, candidates):
    vectors = vectors_for(['query: ' + question] + ['passage: ' + s['quote'] for s in candidates])
    return None if vectors is None else vectors[1:] @ vectors[0]


def _shortlist(scores):
    if len(scores) <= CAP:
        return np.arange(len(scores))
    # Keep room for paraphrases even when they share no n-grams with the query.
    direct = np.argsort(-scores, kind='stable')[:45]
    direct = direct[scores[direct] > 0]
    rest = np.delete(np.arange(len(scores)), direct)
    sampled = rest[np.linspace(0, len(rest) - 1, CAP - len(direct), dtype=int)]
    return np.sort(np.concatenate([direct, sampled]))


def _overlap(a, b):
    if a['page'] != b['page'] or max(a['start'], b['start']) > min(a['end'], b['end']):
        return False
    # Long lines can contain several non-overlapping chunks.
    if a['start'] == a['end'] == b['start'] == b['end']:
        return max(a['offset'], b['offset']) < min(a['offset'] + len(a['quote']),
                                                   b['offset'] + len(b['quote']))
    return True


def search(pages: list[str], question: str) -> dict:
    """Return up to five exact citations. Relevance is a suggestion for human review."""
    question = question.strip()
    if not question:
        raise ValueError('검색할 질문을 입력하세요.')
    unique = {}
    for span in passages(pages):
        key = compact(span['quote'])
        if key:
            unique.setdefault(key, span)
    if not unique:
        return dict(model=FALLBACK, limited=False, rows=[])

    query = compact(question)
    tfidf = TfidfVectorizer(analyzer='char', ngram_range=(min(2, len(query)), 4),
                            sublinear_tf=True, dtype=np.float32)
    x = tfidf.fit_transform([query, *unique])
    lexical = (x[1:] @ x[0].T).toarray().ravel()
    indices = _shortlist(lexical)
    spans = list(unique.values())
    candidates = [spans[i] for i in indices]
    try:
        scores = _neural(question, candidates)
    except Exception:
        # Optional runtime, tokenizer and ONNX failures must not expose a private
        # query in an error or be advertised as a successful neural search.
        scores = None
    model = E5 if scores is not None else FALLBACK
    if scores is None:
        scores = lexical[indices]

    rows = []
    for i in np.argsort(-scores, kind='stable'):
        if scores[i] <= 0:
            break
        item = candidates[i]
        if any(_overlap(item, previous) for previous in rows) or not grounded(pages, item):
            continue
        rows.append({k: item[k] for k in ('page', 'start', 'end', 'offset', 'quote')})
        if len(rows) == 5:
            break
    return dict(model=model, limited=len(spans) > CAP, rows=rows)
