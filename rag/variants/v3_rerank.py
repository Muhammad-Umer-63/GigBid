"""V3: a jointly encoded query/passage score from MiniLM using ONNX Runtime."""

from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from agent.settings import load_config
from mcp_servers.local_support import DATA_ROOT
from rag.index.vector import Hit
from rag.variants.v2_hybrid import retrieve as hybrid_retrieve


def prepare_model() -> Path:
    settings = load_config()["rag"]["reranker"]
    directory = DATA_ROOT / "processed" / "reranker" / settings["revision"]
    directory.mkdir(parents=True, exist_ok=True)
    base = f"https://huggingface.co/{settings['model']}/resolve/{settings['revision']}"
    for remote in ("tokenizer.json", settings["onnx"]):
        path = directory / Path(remote).name
        if path.is_file():
            continue
        with NamedTemporaryFile(dir=directory, suffix=".download", delete=False) as output:
            temporary = Path(output.name)
            try:
                with httpx.stream("GET", f"{base}/{remote}", follow_redirects=True, timeout=60) as response:
                    response.raise_for_status()
                    for data in response.iter_bytes():
                        output.write(data)
                output.close()
                temporary.replace(path)
            finally:
                output.close()
                temporary.unlink(missing_ok=True)
    return directory


class MiniLMCrossEncoder:
    def __init__(self):
        settings = load_config()["rag"]["reranker"]
        directory = DATA_ROOT / "processed" / "reranker" / settings["revision"]
        if not all((directory / name).is_file() for name in ("tokenizer.json", Path(settings["onnx"]).name)):
            raise RuntimeError("Prepare the reranker with python -m rag.variants.v3_rerank")
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(directory / Path(settings["onnx"]).name), options, providers=["CPUExecutionProvider"],
        )
        self.input_names = {value.name for value in self.session.get_inputs()}

    def score(self, pairs: list[tuple[str, str]]) -> list[float]:
        if not pairs:
            return []
        tokens = self.tokenizer.encode_batch(pairs)
        arrays = {
            "input_ids": np.asarray([value.ids for value in tokens], dtype=np.int64),
            "attention_mask": np.asarray([value.attention_mask for value in tokens], dtype=np.int64),
            "token_type_ids": np.asarray([value.type_ids for value in tokens], dtype=np.int64),
        }
        logits = self.session.run(None, {name: arrays[name] for name in self.input_names})[0]
        return logits.reshape(-1).tolist()


def retrieve(query, index, k=5):
    candidates = hybrid_retrieve(query, index, max(k, index.rerank_pool))
    pairs = [(query, index.chunks[hit.row].text) for hit in candidates]
    hits = [Hit(hit.row, score) for hit, score in zip(candidates, index.reranker.score(pairs), strict=True)]
    hits.sort(key=lambda hit: (-hit.score, index.chunks[hit.row].chunk_id))
    return hits[:k]


if __name__ == "__main__":
    print(prepare_model())
