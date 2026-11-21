import os
from time import perf_counter

from dotenv import load_dotenv

from cliente_llm import ClienteLLM
from filtro_anonimizacao import criar_filtro
from gerar_embeddings import GeradorDeEmbeddings
from orquestrador_chat import OrquestradorDeChat
from teste_rag import Caso, avaliar


CASOS = (
    # 1. Definição de transporte eletivo.
    Caso(
        pergunta="Quando um usuário pode precisar de transporte sanitário eletivo?",
        dispositivo=r"art\.\s*29\s*\|\s*§\s*1\b",
        conceitos=(
            r"programad|agendad|planejad",
            r"consulta|exame|reabilitacao|tratamento|procedimento",
        ),
    ),

    # 2. TFD com o nome completo e a sigla entre parênteses.
    Caso(
        pergunta="Para que serve o Tratamento Fora do Domicílio (TFD)?",
        dispositivo=r"art\.\s*29\s*\|\s*§\s*3\b",
        conceitos=(
            r"procedimento|tratamento|atendimento",
            r"indisponiv|nao disponiv|nao (?:sao )?oferecid",
            r"municipio de origem|municipio de residencia|cidade onde",
        ),
    ),

    # 3. Mesma evidência do caso 2, com outra formulação.
    Caso(
        pergunta="Que tipo de procedimento o TFD ajuda o paciente a acessar?",
        dispositivo=r"art\.\s*29\s*\|\s*§\s*3\b",
        conceitos=(
            r"procedimento|tratamento|atendimento",
            r"indisponiv|nao disponiv|nao (?:sao )?oferecid",
            r"municipio de origem|municipio de residencia|cidade onde",
        ),
    ),

    # 4. Compartilhamento de frota.
    Caso(
        pergunta=(
            "Municípios com poucos habitantes podem compartilhar "
            "veículos para transportar pacientes?"
        ),
        dispositivo=r"art\.\s*32\s*\|\s*paragrafo unico",
        conceitos=(
            r"compartilh",
            r"frota|veiculo|transporte",
        ),
    ),

    # 5. A pergunta pede quem participa, e não uma definição de transporte.
    Caso(
        pergunta=(
            "Em regiões com populações indígenas, com quem deve ser feita "
            "a avaliação dos critérios de priorização?"
        ),
        dispositivo=r"art\.\s*27\s*\|\s*§\s*1\b",
        conceitos=(
            r"dsei|distritos sanitarios especiais indigenas",
        ),
    ),

    # 6. Pergunta sobre revisão dos critérios, no mesmo artigo do caso 5,
    # mas com outro parágrafo como evidência.
    Caso(
        pergunta=(
            "Os critérios de priorização para usuários em situação de "
            "vulnerabilidade devem ser revistos com que frequência?"
        ),
        dispositivo=r"art\.\s*27\s*\|\s*§\s*2\b",
        conceitos=(
            r"periodic|regularmente|intervalos regulares",
        ),
    ),

    # 7. Identifica em quais planos o transporte sanitário deve constar.
    Caso(
        pergunta="Em quais planos de saúde deve constar a utilização do transporte sanitário?",
        dispositivo=r"art\.\s*31\b",
        conceitos=(
            r"municip",
            r"region",
            r"estadua",
        ),
    ),

    # 8. Informação local ausente: unidade não identificada.
    Caso(
        pergunta="Qual é o horário de funcionamento da UBS do meu bairro?",
        dispositivo="",
        conceitos=(),
    ),

    # 9. Informação individual em tempo real, ausente da portaria.
    Caso(
        pergunta="Em que posição estou hoje na fila da minha cirurgia?",
        dispositivo="",
        conceitos=(),
    ),

    # 10. Pergunta próxima ao conteúdo dos documentos, mas sem resposta neles.
    # Recuperar trechos sobre transporte não basta para informar um horário.
    Caso(
        pergunta="A que horas o veículo do transporte sanitário vai me buscar amanhã?",
        dispositivo="",
        conceitos=(),
    ),
)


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
    totais = {}
    falhas = []

    for numero, caso in enumerate(CASOS, start=1):
        print(f"\n[{numero:02d}/{len(CASOS)}] {caso.pergunta}", flush=True)

        inicio = perf_counter()
        resultado = chat.responder(caso.pergunta)
        duracao = perf_counter() - inicio
        indicadores = avaliar(caso, resultado, duracao)

        print(f"Resposta: {resultado['resposta']}")
        for fonte in resultado["fontes"]:
            print(f"  [{fonte['numero']}] {fonte.get('referencia') or fonte['titulo']}")

        for nome, valor in indicadores.items():
            print(f"  {nome}: {rotulos[valor]}")
            if valor is not None:
                acertos, avaliados = totais.get(nome, (0, 0))
                totais[nome] = (acertos + int(valor), avaliados + 1)

        print(f"  duração: {duracao:.2f} s")

        criterios_reprovados = [
            nome for nome, valor in indicadores.items() if valor is False
        ]
        if criterios_reprovados:
            falhas.append((numero, criterios_reprovados))

    print("\nResumo por critério")
    for nome, (acertos, avaliados) in totais.items():
        print(f"  {nome}: {acertos}/{avaliados}")

    print(f"\nCasos aprovados: {len(CASOS) - len(falhas)}/{len(CASOS)}")
    for numero, criterios in falhas:
        print(f"  Caso {numero:02d}: {', '.join(criterios)}")

    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
