"""Ajuda a escolher INFOSUS_DISTANCIA_MAXIMA a partir do gabarito.

Para cada pergunta do gabarito, mede a distância (cosseno) do trecho mais
próximo. Perguntas DENTRO do escopo deveriam ter distância baixa e perguntas
FORA, alta. O script mostra os dois grupos e, para cada limiar candidato,
quantas perguntas fora do escopo seriam barradas antes do LLM e quantas do
escopo seriam barradas por engano.

Com o limiar definido, o recuperador descarta trechos mais distantes que ele;
se nenhum sobrar, o orquestrador recusa sem chamar o LLM (RF004, RN01).

Uso: python scripts/calibrar_limiar.py [--gabarito avaliacao/gabarito.json]
"""
if __package__ in (None, ""):  # executado como arquivo (python scripts/calibrar_limiar.py)
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]


def distancias(recuperador, perguntas: list[dict]) -> list[tuple[float, dict]]:
    """Distância do trecho mais próximo de cada pergunta (infinito se nada voltou), em ordem crescente."""
    resultado = []
    for pergunta in perguntas:
        linhas = recuperador.buscar(pergunta["pergunta"])
        resultado.append((linhas[0][3] if linhas else float("inf"), pergunta))
    return sorted(resultado, key=lambda par: par[0])


def tabela_de_limiares(dentro: list[float], fora: list[float]) -> list[tuple[float, int, int]]:
    """(limiar, fora barradas, dentro barradas) para limiares entre os grupos."""
    candidatos = sorted({round(d, 3) for d in dentro + fora})
    return [(lim, sum(d > lim for d in fora), sum(d > lim for d in dentro)) for lim in candidatos]


def main():
    """Lê o gabarito, calcula as distâncias das perguntas dentro e fora do escopo e imprime a tabela
    de limiares.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gabarito", default=str(RAIZ / "avaliacao" / "gabarito.json"))
    args = parser.parse_args()

    # Imports pesados só aqui: os testes importam tabela_de_limiares sem
    # precisar de sentence-transformers nem do banco (o CI não os instala).
    from chat.services.recuperador import Recuperador, conectar
    from knowledge.services.embeddings import GeradorDeEmbeddings

    load_dotenv()
    perguntas = json.loads(Path(args.gabarito).read_text(encoding="utf-8"))["perguntas"]
    gerador = GeradorDeEmbeddings()

    with conectar() as conexao:
        # Só a busca vetorial: o limiar compara a distância do embedding.
        recuperador = Recuperador(gerador, conexao, k=1, distancia_maxima=None, hibrida=False)
        dentro = distancias(recuperador, [p for p in perguntas if not p["fora_do_escopo"]])
        fora = distancias(recuperador, [p for p in perguntas if p["fora_do_escopo"]])

    for grupo, valores in (("DENTRO do escopo", dentro), ("FORA do escopo", fora)):
        print(f"\n== {grupo} ({len(valores)} perguntas)")
        for distancia, pergunta in valores:
            print(f"{distancia:.4f}  {pergunta['id']}  {pergunta['pergunta'][:70]}")

    d = [v for v, _ in dentro]
    f = [v for v, _ in fora]
    print(f"\nDentro: mín {min(d):.4f}  máx {max(d):.4f}   Fora: mín {min(f):.4f}  máx {max(f):.4f}")
    print("\nlimiar | fora barradas | dentro barradas por engano")
    for limiar, fora_barradas, dentro_barradas in tabela_de_limiares(d, f):
        if limiar >= min(f) - 0.03:
            print(f"{limiar:.3f}  | {fora_barradas}/{len(f)}           | {dentro_barradas}/{len(d)}")


if __name__ == "__main__":
    main()
