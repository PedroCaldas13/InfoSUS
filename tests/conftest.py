"""Configuração comum dos testes (pytest)."""
import re
import sys
from pathlib import Path

import pytest

# Os módulos usam imports simples (from chunking import ...): coloca a pasta
# ingestion no sys.path, como acontece ao rodar os scripts diretamente.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class TokenizerFalso:
    """Imita a interface do tokenizer do Hugging Face sem baixar modelo:
    cada palavra ou sinal de pontuação vira um token."""

    def __call__(self, texto, add_special_tokens=False, truncation=False,
                 return_offsets_mapping=False, verbose=False):
        partes = list(re.finditer(r"\w+|[^\w\s]", texto))
        resultado = {"input_ids": list(range(len(partes)))}
        if return_offsets_mapping:
            resultado["offset_mapping"] = [(p.start(), p.end()) for p in partes]
        return resultado


@pytest.fixture
def tokenizer():
    return TokenizerFalso()
