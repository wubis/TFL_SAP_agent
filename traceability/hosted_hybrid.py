"""Quantized BGE for the live function. Only fixed model files are downloaded. Inputs stay in-process."""
import hashlib
import time
import urllib.request
from functools import lru_cache

from traceability.hybrid_budget import RERANKER as MODEL
from traceability.hybrid_experiment import ExperimentalIndex, promote, ranking_request

REVISION = "4d6cd88e18e51a5e020c2c305726d76ada9c03cf"
BASE = f"https://huggingface.co/Xenova/bge-base-en-v1.5/resolve/{REVISION}/"
FILES = {
    "tokenizer.json": (711396, "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"),
    "onnx/model_quantized.onnx": (110083337, "c9729cc84cbd0e9fecc759505d2be65916c9fe05222d7ea26c65fcb3382af38d"),
}


def download(name):
    size, digest = FILES[name]
    with urllib.request.urlopen(BASE + name, timeout=15) as response:
        data = response.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("BGE model checksum mismatch")
    return data


@lru_cache(maxsize=1)
def encoder():
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_str(download("tokenizer.json").decode())
    tokenizer.enable_truncation(max_length=512)
    tokenizer.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(download("onnx/model_quantized.onnx"), options, providers=["CPUExecutionProvider"])

    def embed(texts, check):
        vectors = []
        for start in range(0, len(texts), 8):
            check()
            batch = tokenizer.encode_batch(texts[start:start + 8])
            inputs = {key: np.asarray([getattr(item, attr) for item in batch], dtype=np.int64)
                      for key, attr in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                        ("token_type_ids", "type_ids"))}
            vectors.extend(session.run(["last_hidden_state"], inputs)[0][:, 0].tolist())
        return vectors

    return embed


def candidates(index, component, client, count, check, on_event):
    """One request only. Never cache an uploaded SAP, component, or a request's callbacks."""
    began = time.monotonic()
    if on_event:
        on_event({"type": "hybrid", "seconds": 0, "encoder": "BGE-base INT8", "reranker": MODEL})

    def available():
        check()
        if client.left() < 5:
            raise TimeoutError("Too little time for another embedding batch")

    available()
    encode = encoder()
    search = ExperimentalIndex(index.bm25.passages, lambda texts: encode(texts, available))
    pool = search.search(component, 50)
    if len(pool) > 1:
        available()
        response = client.beta.messages.create(**ranking_request(component, pool, MODEL))
        count(response.usage.model_dump(), response.model)
        pool = promote(pool, response.model_dump())
    return pool[:8], time.monotonic() - began, len(pool)
