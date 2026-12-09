"""Build a tiny whitespace tokenizer for offline pipeline tests (no Hugging Face download)."""

import sys
from pathlib import Path

from tokenizers import Tokenizer, models, pre_tokenizers
from transformers import PreTrainedTokenizerFast

words = [f"w{i}" for i in range(5000)]
vocab = {"[UNK]": 0, **{w: i + 1 for i, w in enumerate(words)}}
tok = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]"))
tok.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
fast = PreTrainedTokenizerFast(tokenizer_object=tok, unk_token="[UNK]")
out = Path(sys.argv[1] if len(sys.argv) > 1 else "tests/fixtures/tiny-tokenizer")
fast.save_pretrained(out)
print(out)
