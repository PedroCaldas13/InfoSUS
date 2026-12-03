"""Os módulos de accounts podem ser usados sem passar pelas views."""
import pytest
from django.core.exceptions import ValidationError

from accounts import validadores


def test_validadores_funcionam_sem_drf():
    assert validadores.validar_nome_pessoa("  Ana   Maria ") == "Ana Maria"
    assert validadores.contem_emoji_ou_controle("oi😀") and not validadores.contem_emoji_ou_controle("oi")
    for ruim in ("A", "Ana 😀", "J0ão", "--"):
        with pytest.raises(ValidationError):
            validadores.validar_nome_pessoa(ruim)
    with pytest.raises(ValidationError):
        validadores.validar_senha_sem_emoji("senha😀123")

