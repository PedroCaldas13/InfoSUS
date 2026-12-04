from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.core.cache.backends.locmem import LocMemCache
from chat.services.limitador import LimitadorDeRequisicoes


def test_limite_de_requisicoes_concorrentes():
    total = 20

    cache = LocMemCache("teste-concorrencia", {})
    cache.clear()

    limitador = LimitadorDeRequisicoes(
        cache,
        limite=10,
        janela_s=60,
        bloqueio_s=15
    )

    barreira = Barrier(total)

    def requisicao():
        barreira.wait(timeout=10)
        return limitador.segundos_de_espera(
            "sessao-teste"
        )

    with ThreadPoolExecutor(max_workers=total) as executor:
        resultados = list(
            executor.map(
                lambda _: requisicao(),
                range(total)
            )
        )

    permitidas = resultados.count(0)
    bloqueadas = total - permitidas

    print(f"Permitidas: {permitidas}")
    print(f"Bloqueadas: {bloqueadas}")

    assert permitidas == 10
    assert bloqueadas == 10