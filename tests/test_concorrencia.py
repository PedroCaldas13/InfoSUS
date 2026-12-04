from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace
from uuid import uuid4
import time

from django.core.cache.backends.locmem import LocMemCache

from chat.services.limitador import (
    LimitadorDeRequisicoes,
    chaves_cliente,
)


def criar_limitador():
    cache = LocMemCache(str(uuid4()), {})

    return LimitadorDeRequisicoes(
        cache,
        limite=10,
        janela_s=60,
        bloqueio_s=15,
    )


def executar_concorrente(total, operacao):
    barreira = Barrier(total)

    def requisicao(i):
        barreira.wait(timeout=15)
        return operacao(i)

    with ThreadPoolExecutor(max_workers=total) as executor:
        return list(executor.map(requisicao, range(total)))


def verificar_resultados(resultados, permitidas_esperadas):
    permitidas = resultados.count(0)
    bloqueadas = len(resultados) - permitidas

    print(f"\nPermitidas: {permitidas}")
    print(f"Bloqueadas: {bloqueadas}")

    assert permitidas == permitidas_esperadas
    assert all(0 <= espera <= 15 for espera in resultados)


def requisicao_simulada(sessao, ip):
    return SimpleNamespace(
        user=SimpleNamespace(is_authenticated=False),
        session=SimpleNamespace(session_key=sessao),
        META={"REMOTE_ADDR": ip},
    )


# TC01 - 20 chamadas concorrentes
def test_limite_de_requisicoes_concorrentes():
    limitador = criar_limitador()

    resultados = executar_concorrente(
        20,
        lambda _: limitador.segundos_de_espera("sessao-1"),
    )

    verificar_resultados(resultados, 10)


# TC02 - 100 chamadas concorrentes
def test_estresse_com_100_threads():
    limitador = criar_limitador()

    resultados = executar_concorrente(
        100,
        lambda _: limitador.segundos_de_espera("sessao-1"),
    )

    verificar_resultados(resultados, 10)


# TC03 - Sessoes diferentes no mesmo IP
def test_sessoes_concorrentes_no_mesmo_ip():
    limitador = criar_limitador()

    def operacao(i):
        request = requisicao_simulada(
            f"sessao-{i}",
            "203.0.113.10",
        )

        return limitador.verificar_chaves(
            chaves_cliente(request, "chat")
        )

    resultados = executar_concorrente(20, operacao)

    verificar_resultados(resultados, 10)


# TC04 - Sessoes e IPs diferentes
def test_sessoes_concorrentes_em_ips_diferentes():
    limitador = criar_limitador()

    def operacao(i):
        request = requisicao_simulada(
            f"sessao-{i}",
            f"203.0.113.{i + 1}",
        )

        return limitador.verificar_chaves(
            chaves_cliente(request, "chat")
        )

    resultados = executar_concorrente(20, operacao)

    verificar_resultados(resultados, 20)


# TC05 - Recuperacao depois do bloqueio
def test_recuperacao_apos_bloqueio_concorrente():
    limitador = criar_limitador()

    primeira_rajada = executar_concorrente(
        20,
        lambda _: limitador.segundos_de_espera("sessao-1"),
    )

    verificar_resultados(primeira_rajada, 10)

    assert limitador.segundos_de_espera("sessao-1") > 0

    time.sleep(15.2)

    segunda_rajada = executar_concorrente(
        20,
        lambda _: limitador.segundos_de_espera("sessao-1"),
    )

    verificar_resultados(segunda_rajada, 10)