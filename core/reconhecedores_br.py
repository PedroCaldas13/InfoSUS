"""Reconhecedores brasileiros compartilhados entre chat e ingestão (RF009, RNF007)."""
import re

from presidio_analyzer import Pattern, PatternRecognizer

_SO_DIGITOS = re.compile(r"\D")


def cpf_valido(texto: str) -> bool:
    """Valida os dois dígitos verificadores do CPF (módulo 11)."""
    digitos = _SO_DIGITOS.sub("", texto)
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False

    for posicao in (9, 10):
        soma = sum(int(digitos[i]) * (posicao + 1 - i) for i in range(posicao))
        resto = (soma * 10) % 11
        esperado = 0 if resto == 10 else resto
        if int(digitos[posicao]) != esperado:
            return False
    return True


def cns_valido(texto: str) -> bool:
    """Valida o Cartão Nacional de Saúde (15 dígitos, definitivo ou provisório)."""
    digitos = _SO_DIGITOS.sub("", texto)
    if len(digitos) != 15 or digitos[0] not in ("1", "2", "7", "8", "9"):
        return False

    soma = sum(int(digitos[i]) * (15 - i) for i in range(15))
    if digitos[0] in ("1", "2"):
        return soma % 11 == 0 and digitos[11:14] in ("000", "001")
    return soma % 11 == 0


class _ReconhecedorValidado(PatternRecognizer):
    """PatternRecognizer que opcionalmente valida o resultado por função verificadora."""

    def __init__(self, *, validador=None, **kwargs):
        """validador: função que confere o texto achado (por exemplo, o dígito verificador). Sem
        ela, vale só o formato.
        """
        super().__init__(**kwargs)
        self._validador = validador

    def validate_result(self, pattern_text: str) -> bool | None:
        """Aplica o validador ao texto achado: True confirma, False descarta e None (sem validador)
        mantém o resultado do padrão.
        """
        if self._validador is None:
            return None
        return self._validador(pattern_text)


def reconhecedores_cpf_cns(validar: bool = False) -> list[PatternRecognizer]:
    """Cria os reconhecedores de BR_CPF e BR_CNS para o Presidio.

    - validar=False (chat): mascara mesmo números com dígito digitado errado.
    - validar=True (ingestão): exige dígito verificador para não mascarar
      números de processo ou protocolo em documentos oficiais.
    """
    return [
        _ReconhecedorValidado(
            supported_entity="BR_CPF",
            supported_language="pt",
            name="CpfRecognizer",
            patterns=[Pattern("cpf", r"(?<!\d)\d{3}[.\s]?\d{3}[.\s]?\d{3}[-.\s]?\d{2}(?!\d)", 0.85)],
            validador=cpf_valido if validar else None,
        ),
        _ReconhecedorValidado(
            supported_entity="BR_CNS",
            supported_language="pt",
            name="CnsRecognizer",
            patterns=[
                Pattern("cns_definitivo", r"(?<!\d)[12]\d{2}\s?\d{4}\s?\d{4}\s?00[01]\d(?!\d)", 0.9),
                Pattern("cns_provisorio", r"(?<!\d)[789]\d{2}\s?\d{4}\s?\d{4}\s?\d{4}(?!\d)", 0.9),
            ],
            validador=cns_valido if validar else None,
        ),
    ]
