"""Regras de validação de texto das contas, sem depender de DRF nem de views."""
import unicodedata

from django.core.exceptions import ValidationError

_CARACTERES_DE_NOME = {" ", "-", "'", "’", "."}
_MSG_NOME = "Informe um nome válido (apenas letras, sem emojis ou símbolos especiais)."


def contem_emoji_ou_controle(texto: str) -> bool:
    """True se houver caracteres de controle/nulos, seletores de variação ou emojis."""
    for ch in texto:
        cat = unicodedata.category(ch)
        if ord(ch) < 32 or cat.startswith("C") or cat == "So":
            return True
    return False


def validar_nome_pessoa(valor: str) -> str:
    """Normaliza espaços e aceita só letras e os separadores comuns de nomes."""
    limpo = " ".join(valor.split())
    if len(limpo) < 2 or contem_emoji_ou_controle(limpo):
        raise ValidationError(_MSG_NOME)
    letras = 0
    for ch in limpo:
        if unicodedata.category(ch).startswith("L"):
            letras += 1
        elif ch not in _CARACTERES_DE_NOME:
            raise ValidationError(_MSG_NOME)
    if letras < 2:
        raise ValidationError("Informe um nome válido (pelo menos 2 letras).")
    return limpo


def validar_senha_sem_emoji(valor: str) -> str:
    """Devolve a senha se não tiver emoji nem caractere de controle; senão levanta ValidationError."""
    if contem_emoji_ou_controle(valor):
        raise ValidationError("A senha não pode conter emojis ou caracteres inválidos.")
    return valor
