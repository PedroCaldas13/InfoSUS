"""Mede o tempo de resposta com várias perguntas ao mesmo tempo (F9, RNF001: p90 <= 15 s).

Diferente de medir_tempo.py, que pergunta uma de cada vez direto no orquestrador, este script
fala com o site rodando (runserver), como várias pessoas no navegador: passa pela view, pela
fila do LLM e pelo limitador. Cada pergunta usa uma sessão própria.

Uso (com o runserver e o Ollama de pé):
    python scripts/medir_concorrencia.py                 # 4 simultâneas, 2 rodadas
    python scripts/medir_concorrencia.py --simultaneas 4 --rodadas 2 --url http://localhost:8000

O limitador aceita 10 perguntas por minuto por IP: simultâneas × rodadas + 1 (aquecimento) ≤ 10.
"""
import argparse
import json
import math
import threading
from datetime import datetime
from http.cookiejar import CookieJar
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener

RAIZ = Path(__file__).resolve().parents[1]
RNF001_PERCENTIL, RNF001_LIMITE_S = 0.90, 15
LIMITE_POR_MINUTO = 10

PERGUNTAS = [
    "Quem coordena a regulação no SUS?",
    "O que é o Tratamento Fora de Domicílio?",
    "Quais são os direitos da pessoa usuária do SUS?",
    "O que a Atenção Primária oferece?",
    "Para que serve o Cartão Nacional de Saúde?",
    "O que é a Rede Cegonha?",
    "Como funciona a regulação de urgência e emergência?",
    "Quais serviços a UBS oferece?",
    "O que é o SAMU?",
    "O que diz a Lei 8.080 sobre o SUS?",
]


def percentil(valores: list[float], fracao: float) -> float:
    """Percentil pelo método do posto mais próximo (o mesmo de medir_tempo.py)."""
    ordenados = sorted(valores)
    return ordenados[math.ceil(fracao * len(ordenados)) - 1]


def perguntar(url_base: str, pergunta: str) -> dict:
    """Faz uma pergunta numa sessão nova e devolve status, tipo da resposta e segundos.

    Como no navegador: abre a página do chat (que entrega o cookie CSRF) e manda o token
    no cabeçalho. Só o POST da pergunta entra no tempo medido.
    """
    biscoitos = CookieJar()
    navegador = build_opener(HTTPCookieProcessor(biscoitos))
    try:
        navegador.open(f"{url_base}/chat.html", timeout=30).read()
    except URLError as erro:
        raise SystemExit(f"Não consegui falar com {url_base}: o runserver está de pé? ({erro.reason})")
    token = next((c.value for c in biscoitos if c.name == "csrftoken"), "")
    corpo = json.dumps({"pergunta": pergunta, "conversa_id": None}).encode("utf-8")
    pedido = Request(f"{url_base}/api/chat/perguntar", data=corpo, method="POST",
                     headers={"Content-Type": "application/json", "X-CSRFToken": token})
    inicio = perf_counter()
    try:
        with navegador.open(pedido, timeout=120) as resposta:
            status, dados = resposta.status, json.load(resposta)
    except HTTPError as erro:
        status = erro.code
        try:
            dados = json.load(erro)
        except ValueError:
            dados = {}
    except URLError as erro:
        raise SystemExit(f"Não consegui falar com {url_base}: o runserver está de pé? ({erro.reason})")
    segundos = perf_counter() - inicio
    tipo = "ocupado" if dados.get("ocupado") else dados.get("tipo") or dados.get("erro") or str(status)
    return {"pergunta": pergunta, "status": status, "tipo": tipo, "total_s": segundos}


def rodada(url_base: str, perguntas: list[str]) -> list[dict]:
    """Dispara as perguntas ao mesmo tempo e espera todas terminarem."""
    saidas: list[dict] = [{}] * len(perguntas)

    def uma(i: int):
        """Uma pessoa perguntando (roda na sua própria thread)."""
        saidas[i] = perguntar(url_base, perguntas[i])

    linhas = [threading.Thread(target=uma, args=(i,)) for i in range(len(perguntas))]
    for linha in linhas:
        linha.start()
    for linha in linhas:
        linha.join()
    return saidas


def main():
    """Roda as rodadas, imprime cada tempo e o resumo, e salva a evidência em medicoes/."""
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--url", default="http://localhost:8000")
    args.add_argument("--simultaneas", type=int, default=4)
    args.add_argument("--rodadas", type=int, default=2)
    opcoes = args.parse_args()
    total = opcoes.simultaneas * opcoes.rodadas + 1  # + a pergunta de aquecimento
    if total > LIMITE_POR_MINUTO:
        raise SystemExit(f"{total} perguntas passam do limitador ({LIMITE_POR_MINUTO} por minuto por IP).")

    url_base = opcoes.url.rstrip("/")
    print(f"Aquecimento (descartado): {perguntar(url_base, 'O que é o SUS?')['total_s']:.2f} s")
    medicoes = []
    for numero in range(opcoes.rodadas):
        inicio = numero * opcoes.simultaneas
        lote = [PERGUNTAS[(inicio + i) % len(PERGUNTAS)] for i in range(opcoes.simultaneas)]
        print(f"\n== Rodada {numero + 1}: {opcoes.simultaneas} perguntas ao mesmo tempo")
        for m in sorted(rodada(url_base, lote), key=lambda m: m["total_s"]):
            medicoes.append(m)
            print(f"{m['total_s']:6.2f} s | {m['status']} {m['tipo']:<12} | {m['pergunta']}")

    tempos = [m["total_s"] for m in medicoes]
    resumo = {
        "data": datetime.now().isoformat(timespec="seconds"),
        "simultaneas": opcoes.simultaneas,
        "perguntas": len(medicoes),
        "respondidas": sum(m["status"] == 200 for m in medicoes),
        "ocupado": sum(m["tipo"] == "ocupado" for m in medicoes),
        "p90_s": percentil(tempos, RNF001_PERCENTIL),
        "maximo_s": max(tempos),
        # cumpre só se todas foram respondidas ou avisadas a tempo; qualquer outro erro reprova
        "cumpre_rnf001": percentil(tempos, RNF001_PERCENTIL) <= RNF001_LIMITE_S
        and all(m["status"] == 200 or m["tipo"] == "ocupado" for m in medicoes),
    }
    print("\n== Resumo")
    for chave, valor in resumo.items():
        print(f"{chave}: {valor:.2f}" if isinstance(valor, float) else f"{chave}: {valor}")

    pasta = RAIZ / "medicoes"
    pasta.mkdir(exist_ok=True)
    arquivo = pasta / f"concorrencia_{datetime.now():%Y%m%d_%H%M%S}.json"
    arquivo.write_text(json.dumps({"resumo": resumo, "medicoes": medicoes}, ensure_ascii=False, indent=2),
                       encoding="utf-8")
    print(f"\nSalvo em {arquivo.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
