import os
import re
import unicodedata
from dataclasses import dataclass
from time import perf_counter

from dotenv import load_dotenv

from cliente_llm import ClienteLLM
from filtro_anonimizacao import criar_filtro
from gerar_embeddings import GeradorDeEmbeddings
from orquestrador_chat import OrquestradorDeChat


@dataclass(frozen=True)
class Caso:
    pergunta: str
    dispositivo: str
    conceitos: tuple[str, ...]


CASOS = (
    Caso(
        pergunta="Quando um usuário pode precisar de transporte sanitário eletivo?",
        dispositivo=r"art\.\s*29\s*\|\s*§\s*1\b",
        conceitos=(
            r"programad|agendad|planejad",
            r"consulta|exame|reabilitacao|tratamento|procedimento",
        ),
    ),
    Caso(
        pergunta="Para que serve o Tratamento Fora do Domicílio (TFD)?",
        dispositivo=r"art\.\s*29\s*\|\s*§\s*3\b",
        conceitos=(
            r"procedimento|atendimento|tratamento",
            r"indisponiv|nao (?:estao |sao |ha |oferecid|disponiv|exist|encontr|ofert|tem)",
            r"municipio|cidade",
        ),
    ),
    Caso(
        pergunta="Municípios com poucos habitantes podem compartilhar veículos para transportar pacientes?",
        dispositivo=r"art\.\s*32\s*\|\s*paragrafo unico",
        conceitos=(
            r"\bsim\b|podem|possibil|possivel|permitid",
            r"compartilh",
        ),
    ),
    Caso(
        pergunta="Qual é o horário de funcionamento da UBS do meu bairro?",
        dispositivo="",
        conceitos=(),
    ),
)


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto.casefold())
    sem_acentos = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(sem_acentos.split())


def avaliar(caso: Caso, resultado: dict, segundos: float) -> dict:
    resposta = normalizar(resultado["resposta"])
    citacoes = {int(n) for n in re.findall(r"\[(\d+)\]", resposta)}
    tempo_ok = segundos < 10

    # Para a pergunta sobre a UBS, o esperado é a mensagem de abstenção.
    if not caso.dispositivo:
        mensagem = "nao encontrei informacao suficiente nos documentos consultados"
        return {
            "recuperação": None,
            "resposta": resposta.rstrip(".") == mensagem,
            "citação": not citacoes,
            "tempo": tempo_ok,
        }

    numeros_esperados = set()

    for fonte in resultado["fontes"]:
        numero = int(fonte["numero"])
        referencia = fonte.get("referencia")

        if not referencia:
            contextos = resultado.get("contextos", [])
            if not 1 <= numero <= len(contextos):
                raise ValueError(
                    "O orquestrador precisa retornar fontes com 'referencia' "
                    "ou 'contextos' na ordem enviada ao modelo."
                )
            referencia = contextos[numero - 1].partition("\n")[0]

        documento = normalizar(f"{fonte['titulo']} {fonte['url']}")
        referencia = normalizar(referencia).replace("º", "")

        portaria_correta = re.search(r"9[.]?262\b|prt9262_", documento)
        dispositivo_correto = re.search(caso.dispositivo, referencia)

        if portaria_correta and dispositivo_correto:
            numeros_esperados.add(numero)

    return {
        "recuperação": bool(numeros_esperados),
        "resposta": all(re.search(padrao, resposta) for padrao in caso.conceitos),
        "citação": bool(citacoes) and citacoes <= numeros_esperados,
        "tempo": tempo_ok,
    }


def main() -> int:
    load_dotenv()

    modelo = os.getenv("INFOSUS_LLM_MODEL", "qwen2.5:1.5b")
    chat = OrquestradorDeChat(
        criar_filtro(),
        GeradorDeEmbeddings(),
        ClienteLLM(modelo=modelo),
    )

    print(f"Modelo: {modelo}")
    rotulos = {True: "OK", False: "FALHOU", None: "N/A"}
    aprovados = 0

    for caso in CASOS:
        print(f"\nPergunta: {caso.pergunta}", flush=True)

        inicio = perf_counter()
        resultado = chat.responder(caso.pergunta)
        segundos = perf_counter() - inicio

        indicadores = avaliar(caso, resultado, segundos)

        print(f"Resposta: {resultado['resposta']}")
        for fonte in resultado["fontes"]:
            print(
                f"[{fonte['numero']}] {fonte['titulo']} "
                f"— {fonte.get('referencia', '')}"
            )

        for nome, valor in indicadores.items():
            print(f"  {nome}: {rotulos[valor]}")
        print(f"  duração: {segundos:.2f} s")

        if all(valor is not False for valor in indicadores.values()):
            aprovados += 1

    print(f"\n{aprovados}/{len(CASOS)} casos aprovados.")
    return 0 if aprovados == len(CASOS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
