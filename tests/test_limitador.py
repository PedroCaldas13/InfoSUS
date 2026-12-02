"""Testes unitários de LimitadorDeRequisicoes com cache e relógio simulados (RNF004, CQ-05)."""
from chat.services.limitador import LimitadorDeRequisicoes


class RelogioFalso:
    def __init__(self, instante: float = 1_000.0):
        self.agora = instante

    def __call__(self) -> float:
        return self.agora

    def avancar(self, segundos: float) -> None:
        self.agora += segundos


class CacheFalso:
    """Imita o contrato mínimo do cache do Django (get, set, add, incr, delete) com expiração."""

    def __init__(self, relogio: RelogioFalso):
        self.relogio = relogio
        self.dados: dict[str, tuple[object, float]] = {}

    def _vivo(self, chave: str) -> bool:
        if chave not in self.dados:
            return False
        _, expira_em = self.dados[chave]
        if self.relogio() >= expira_em:
            del self.dados[chave]
            return False
        return True

    def get(self, chave: str):
        return self.dados[chave][0] if self._vivo(chave) else None

    def set(self, chave: str, valor, timeout: int) -> None:
        self.dados[chave] = (valor, self.relogio() + timeout)

    def add(self, chave: str, valor, timeout: int) -> bool:
        if self._vivo(chave):
            return False
        self.set(chave, valor, timeout)
        return True

    def incr(self, chave: str) -> int:
        if not self._vivo(chave):
            raise ValueError("Chave inexistente ou expirada.")
        valor, expira_em = self.dados[chave]
        novo = int(valor) + 1
        self.dados[chave] = (novo, expira_em)
        return novo

    def delete(self, chave: str) -> None:
        self.dados.pop(chave, None)


def test_dez_mensagens_passam_e_decima_primeira_bloqueia_com_contagem_regressiva():
    relogio = RelogioFalso()
    limitador = LimitadorDeRequisicoes(CacheFalso(relogio), limite=10, janela_s=60, bloqueio_s=15, relogio=relogio)

    for _ in range(10):
        assert limitador.segundos_de_espera("sessao-1") == 0

    assert limitador.segundos_de_espera("sessao-1") == 15
    relogio.avancar(5.2)
    assert limitador.segundos_de_espera("sessao-1") == 10
    relogio.avancar(9.5)
    assert limitador.segundos_de_espera("sessao-1") == 1


def test_apos_bloqueio_contagem_recomeca_do_zero():
    relogio = RelogioFalso()
    limitador = LimitadorDeRequisicoes(CacheFalso(relogio), limite=10, janela_s=60, bloqueio_s=15, relogio=relogio)

    for _ in range(11):
        limitador.segundos_de_espera("sessao-1")

    relogio.avancar(15.0)
    for _ in range(10):
        assert limitador.segundos_de_espera("sessao-1") == 0
    assert limitador.segundos_de_espera("sessao-1") == 15


def test_mensagens_espalhadas_alem_da_janela_nao_bloqueiam():
    relogio = RelogioFalso()
    limitador = LimitadorDeRequisicoes(CacheFalso(relogio), limite=10, janela_s=60, bloqueio_s=15, relogio=relogio)

    for _ in range(10):
        assert limitador.segundos_de_espera("sessao-1") == 0
        relogio.avancar(5.0)

    relogio.avancar(11.0)  # total de 61 s desde o início da primeira janela
    for _ in range(10):
        assert limitador.segundos_de_espera("sessao-1") == 0


def test_limites_sao_separados_por_chave():
    relogio = RelogioFalso()
    limitador = LimitadorDeRequisicoes(CacheFalso(relogio), limite=2, janela_s=60, bloqueio_s=15, relogio=relogio)

    assert limitador.segundos_de_espera("usuario-a") == 0
    assert limitador.segundos_de_espera("usuario-a") == 0
    assert limitador.segundos_de_espera("usuario-a") == 15
    assert limitador.segundos_de_espera("usuario-b") == 0


def test_le_padroes_e_variaveis_do_ambiente(monkeypatch):
    relogio = RelogioFalso()
    monkeypatch.delenv("INFOSUS_LIMITE_MENSAGENS", raising=False)
    monkeypatch.delenv("INFOSUS_LIMITE_JANELA_S", raising=False)
    monkeypatch.delenv("INFOSUS_LIMITE_BLOQUEIO_S", raising=False)

    padrao = LimitadorDeRequisicoes(CacheFalso(relogio), relogio=relogio)
    assert (padrao.limite, padrao.janela_s, padrao.bloqueio_s) == (10, 60, 15)

    monkeypatch.setenv("INFOSUS_LIMITE_MENSAGENS", "4")
    monkeypatch.setenv("INFOSUS_LIMITE_JANELA_S", "30")
    monkeypatch.setenv("INFOSUS_LIMITE_BLOQUEIO_S", "20")
    customizado = LimitadorDeRequisicoes(CacheFalso(relogio), relogio=relogio)
    assert (customizado.limite, customizado.janela_s, customizado.bloqueio_s) == (4, 30, 20)


def test_recupera_quando_chave_de_contagem_expira_entre_leituras():
    relogio = RelogioFalso()
    cache = CacheFalso(relogio)
    cache.set("limite:sessao-x:inicio", relogio(), 60)  # inicio vivo, mas sem chave :n

    limitador = LimitadorDeRequisicoes(cache, limite=2, janela_s=60, bloqueio_s=15, relogio=relogio)
    assert limitador.segundos_de_espera("sessao-x") == 0
    assert limitador.segundos_de_espera("sessao-x") == 0
    assert limitador.segundos_de_espera("sessao-x") == 15
