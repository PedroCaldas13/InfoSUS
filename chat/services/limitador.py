"""Limite de mensagens por usuário e endereço IP (RNF004, CQ-05, PT12).

Cada cliente (sessão/conta e endereço IP) pode mandar até LIMITE mensagens numa
janela de JANELA_S segundos. Quem passa do limite fica bloqueado por BLOQUEIO_S
segundos: o valor devolvido é o tempo que falta, e a tela PT12 mostra a contagem
regressiva. Depois do bloqueio a contagem recomeça do zero.

Configuração no .env:
    INFOSUS_LIMITE_MENSAGENS   (padrão 10)
    INFOSUS_LIMITE_JANELA_S    (padrão 60)
    INFOSUS_LIMITE_BLOQUEIO_S  (padrão 15)

O cache é recebido de fora (o cache do Django nas views), para o módulo ser
testado sem Django.
"""
import math
import os
import time

LIMITE_PADRAO = 10
JANELA_PADRAO_S = 60
BLOQUEIO_PADRAO_S = 15


def _ler_inteiro(nome: str, padrao: int) -> int:
    """Lê um inteiro da variável de ambiente; usa o padrão se ela estiver vazia."""
    valor = os.environ.get(nome, "").strip()
    return int(valor) if valor else padrao


def endereco_ip(request) -> str:
    """Extrai o IP de conexão direta (REMOTE_ADDR), sem confiar em cabeçalhos forjáveis."""
    meta = getattr(request, "META", None) or {}
    return str(meta.get("REMOTE_ADDR") or "").strip()


def chaves_cliente(request, prefixo: str) -> list[str]:
    """Chaves de limitação do cliente: conta/sessão e endereço IP (fallback contra descarte de cookie)."""
    chaves: list[str] = []
    usuario = getattr(request, "user", None)
    sessao = getattr(getattr(request, "session", None), "session_key", None)
    if getattr(usuario, "is_authenticated", False):
        chaves.append(f"{prefixo}:usr:{usuario.pk}")
    elif sessao:
        chaves.append(f"{prefixo}:ses:{sessao}")
    ip = endereco_ip(request)
    if ip:
        chaves.append(f"{prefixo}:ip:{ip}")
    return chaves


class LimitadorDeRequisicoes:
    """Limita as mensagens por chave (conta, sessão ou IP): passado o limite na janela, bloqueia por
    alguns segundos (RNF004).
    """
    def __init__(self, cache, limite: int | None = None, janela_s: int | None = None,
                 bloqueio_s: int | None = None, relogio=time.time):
        """Sem argumentos, lê os limites das variáveis INFOSUS_LIMITE_*. O cache e o relógio podem
        ser trocados nos testes.
        """
        self.cache = cache
        self.limite = limite if limite is not None else _ler_inteiro("INFOSUS_LIMITE_MENSAGENS", LIMITE_PADRAO)
        self.janela_s = janela_s if janela_s is not None else _ler_inteiro("INFOSUS_LIMITE_JANELA_S", JANELA_PADRAO_S)
        self.bloqueio_s = (bloqueio_s if bloqueio_s is not None
                           else _ler_inteiro("INFOSUS_LIMITE_BLOQUEIO_S", BLOQUEIO_PADRAO_S))
        self.relogio = relogio

    def segundos_de_espera(self, chave: str) -> int:
        """Registra uma mensagem; devolve 0 se pode seguir ou quantos
        segundos o usuário ainda precisa esperar."""
        agora = self.relogio()
        chave_bloqueio = f"limite:{chave}:bloqueio"
        chave_inicio, chave_contagem = f"limite:{chave}:inicio", f"limite:{chave}:n"

        bloqueado_desde = self.cache.get(chave_bloqueio)
        if bloqueado_desde is not None:
            return max(1, math.ceil(self.bloqueio_s - (agora - bloqueado_desde)))

        # A primeira mensagem da janela marca o início; as duas chaves
        # expiram juntas no fim da janela.
        if self.cache.add(chave_inicio, agora, self.janela_s):
            self.cache.set(chave_contagem, 0, self.janela_s)
        try:
            contagem = self.cache.incr(chave_contagem)
        except ValueError:  # a contagem expirou entre as duas leituras
            self.cache.set(chave_contagem, 1, self.janela_s)
            contagem = 1

        if contagem <= self.limite:
            return 0
        # Passou do limite: bloqueia e zera a janela, para recomeçar depois.
        self.cache.set(chave_bloqueio, agora, self.bloqueio_s)
        self.cache.delete(chave_inicio)
        self.cache.delete(chave_contagem)
        return self.bloqueio_s

    def verificar_chaves(self, chaves: list[str]) -> int:
        """Aplica o limite a cada chave (ex.: sessão e IP) e devolve a maior espera ativa."""
        esperas = [self.segundos_de_espera(c) for c in dict.fromkeys(chaves) if c]
        return max(esperas, default=0)
