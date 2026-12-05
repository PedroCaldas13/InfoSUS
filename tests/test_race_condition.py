from concurrent.futures import ThreadPoolExecutor, wait
from threading import Event
from uuid import uuid4

from django.core.cache.backends.locmem import LocMemCache

from chat.services.limitador import LimitadorDeRequisicoes


def criar_limitador():
    cache = LocMemCache(str(uuid4()), {})

    limitador = LimitadorDeRequisicoes(
        cache,
        limite=10,
        janela_s=60,
        bloqueio_s=15,
    )

    return cache, limitador


def executar_intercalacao(
    pausada,
    liberar,
    operacao_a,
    operacao_b,
):
    with ThreadPoolExecutor(max_workers=2) as executor:
        thread_a = executor.submit(operacao_a)

        try:
            assert pausada.wait(timeout=10), (
                "A thread A não atingiu o ponto de pausa"
            )

            thread_b = executor.submit(operacao_b)

            wait([thread_b], timeout=2)

        finally:
            liberar.set()

        return (
            thread_a.result(timeout=10),
            thread_b.result(timeout=10),
        )


# TC06.1 - Corrida na inicializacao do contador
def test_corrida_na_inicializacao_do_contador(monkeypatch):
    cache, limitador = criar_limitador()

    pausada = Event()
    liberar = Event()

    add_original = cache.add

    def add_controlado(chave, *args, **kwargs):
        resultado = add_original(
            chave, *args, **kwargs
        )

        if chave == "limite:sessao-1:inicio" and resultado:
            pausada.set()

            assert liberar.wait(timeout=10)

        return resultado

    monkeypatch.setattr(cache, "add", add_controlado)

    resultado_a, resultados_b = executar_intercalacao(
        pausada,
        liberar,
        lambda: limitador.segundos_de_espera(
            "sessao-1"
        ),
        lambda: [
            limitador.segundos_de_espera("sessao-1")
            for _ in range(10)
        ],
    )

    resultados = [resultado_a] + resultados_b

    permitidas = resultados.count(0)
    bloqueadas = len(resultados) - permitidas

    print(f"\nPermitidas: {permitidas}")
    print(f"Bloqueadas: {bloqueadas}")

    assert permitidas == 10, (
        f"Condição de corrida: {permitidas} "
        "chamadas foram permitidas"
    )

    assert bloqueadas == 1


# TC06.2 - Corrida na verificacao do bloqueio
def test_corrida_na_verificacao_do_bloqueio(monkeypatch):
    cache, limitador = criar_limitador()

    for _ in range(10):
        assert limitador.segundos_de_espera(
            "sessao-1"
        ) == 0

    pausada = Event()
    liberar = Event()

    get_original = cache.get

    def get_controlado(chave, *args, **kwargs):
        resultado = get_original(
            chave, *args, **kwargs
        )

        if (
            chave == "limite:sessao-1:bloqueio"
            and not pausada.is_set()
        ):
            pausada.set()

            assert liberar.wait(timeout=10)

        return resultado

    monkeypatch.setattr(cache, "get", get_controlado)

    resultados = executar_intercalacao(
        pausada,
        liberar,
        lambda: limitador.segundos_de_espera(
            "sessao-1"
        ),
        lambda: limitador.segundos_de_espera(
            "sessao-1"
        ),
    )

    permitidas = resultados.count(0)
    bloqueadas = len(resultados) - permitidas

    print(f"\nPermitidas após atingir o limite: {permitidas}")
    print(f"Bloqueadas: {bloqueadas}")

    assert permitidas == 0, (
        "Uma chamada foi permitida indevidamente "
        "após atingir o limite"
    )

    assert bloqueadas == 2