import os
from pathlib import Path

from huggingface_hub import snapshot_download


DEFAULT = Path.home() / "seekdb-labs" / "models" / "bge-small-zh-v1.5"
FILES = (
    "1_Pooling/config.json", "config.json", "config_sentence_transformers.json",
    "model.safetensors", "modules.json", "sentence_bert_config.json",
    "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "vocab.txt",
)


if __name__ == "__main__":
    model_dir = Path(os.environ.get("LIBRARY_MODEL_DIR", str(DEFAULT))).expanduser()
    if not all((model_dir / file).is_file() and (model_dir / file).stat().st_size for file in FILES):
        snapshot_download(
            "BAAI/bge-small-zh-v1.5",
            revision="7999e1d3359715c523056ef9478215996d62a620",
            local_dir=model_dir,
            allow_patterns=FILES,
            token=False,
            max_workers=3,
        )
    print(f"BGE 模型目录：{model_dir}")
