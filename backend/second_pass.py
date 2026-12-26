"""Optional Qwen3 second opinion for ordering (not certifying) evidence."""
from functools import lru_cache
import numpy as np
from .setup_q3 import ROOT,FILES,verified

@lru_cache(maxsize=1)
def model():
    if not all(verified(ROOT/path.split('/')[-1],v) for path,v in FILES.items()):
        return None
    from tokenizers import Tokenizer
    import onnxruntime as ort
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=3
    opts.inter_op_num_threads=1
    opts.add_session_config_entry('session.intra_op.allow_spinning','0')
    tok=Tokenizer.from_file(str(ROOT/'tokenizer.json'))
    tok.model._resize_cache(0)
    net=ort.InferenceSession(str(ROOT/'model_quantized.onnx'),opts,providers=['CPUExecutionProvider'])
    return net,tok

def relevance(question,paragraph):
    net,tok=model()
    clean=lambda s:s.replace('<|','＜|').replace('|>','|＞')
    # Prompt format as specified by the model card. No commands, tool use or decoding.
    head=('<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the Instruct provided. '
          'Note that the answer can only be "yes" or "no".<|im_end|>\n<|im_start|>user\n'
          '<Instruct>: Given a participant question, retrieve a passage from their proposal that directly answers it.\n'
          '<Query>: '+clean(question)+'\n<Document>: ')
    tail='<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
    ids=np.array([tok.encode(head+clean(paragraph)+tail,add_special_tokens=False).ids],dtype=np.int64)
    args=dict(input_ids=ids,position_ids=np.arange(ids.shape[1],dtype=np.int64)[None,:],
              attention_mask=np.ones_like(ids))
    inputs={}
    for info in net.get_inputs():
        if info.name.startswith('past_key_values'):
            inputs[info.name]=np.empty((1,8,0,128),dtype=np.float32)
        else:
            inputs[info.name]=args[info.name]
    logits=net.run(['logits'],inputs)[0][0,-1]
    return float(logits[tok.token_to_id('yes')]-logits[tok.token_to_id('no')])

def rerank(question,rows):
    return sorted(rows,key=lambda r:-relevance(question,r['quote']))
