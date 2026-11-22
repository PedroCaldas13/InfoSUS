"""Limite de mensagens por usuário (RNF004, PT12).

Cada usuário (sessão ou conta) pode mandar até LIMITE mensagens a cada janela
de JANELA_S segundos. Quem passa do limite espera o fim da janela: o valor
devolvido é o tempo que falta, e a tela PT12 mostra a contagem regressiva.

Configuração no .env:
    INFOSUS_LIMITE_MENSAGENS  (padrão 5)
    INFOSUS_LIMITE_JANELA_S   (padrão 15)

O cache é recebido de fora (o cache do Django nas views), para o módulo ser
testado sem Django.
"""
import math
import os
import time

LIMITE_PADRAO = 5
JANELA_PADRAO_S = 15


def _ler_inteiro(nome: str, padrao: int) -> int:
    valor = os.environ.get(nome, "").strip()
    return int(valor) if valor else padrao


class LimitadorDeRequisicoes:
    def __init__(self, cache, limite: int | None = None, janela_s: int | None = None, relogio=time.time):
        self.cache = cache
        self.limite = limite if limite is not None else _ler_inteiro("INFOSUS_LIMITE_MENSAGENS", LIMITE_PADRAO)
        self.janela_s = janela_s if janela_s is not None else _ler_inteiro("INFOSUS_LIMITE_JANELA_S", JANELA_PADRAO_S)
        self.relogio = relogio

    def segundos_de_espera(self, chave: str) -> int:
        """Registra uma mensagem; devolve 0 se pode seguir ou quantos
        segundos o usuário ainda precisa esperar."""
        agora = self.relogio()
        chave_inicio, chave_contagem = f"limite:{chave}:inicio", f"limite:{chave}:n"

        # A primeira mensagem da janela marca o início; as duas chaves
        # expiram juntas no fim da janela.
        if self.cache.add(chave_inicio, agora, self.janela_s):
            self.cache.set(chave_contagem, 0, self.janela_s)
        inicio = self.cache.get(chave_inicio, agora)
        try:
            contagem = self.cache.incr(chave_contagem)
        except ValueError:  # a contagem expirou entre as duas leituras
            self.cache.set(chave_contagem, 1, self.janela_s)
            contagem = 1

        if contagem <= self.limite:
            return 0
        return max(1, math.ceil(self.janela_s - (agora - inicio)))
