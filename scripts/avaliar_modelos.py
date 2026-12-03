"""Compara modelos do Ollama no RAG do InfoSUS: qualidade e tempo.

Para cada modelo da lista: baixa (ollama pull), roda o gabarito com cada
número de trechos (k), salva tudo e DESINSTALA o modelo (ollama rm) antes de
baixar o próximo. A busca é feita uma vez por k e reaproveitada por todos os
modelos, então a diferença entre eles vem só do LLM.

Saída em medicoes/avaliacao/<data>/:
  ambiente.json          máquina, commit, configuração da rodada
  <modelo>_k<k>.json     respostas e tempos de cada pergunta
  notas.csv              uma linha por resposta, com colunas para as notas da equipe
  resumo.md              métricas automáticas + tempos por configuração

Uso:
  python scripts/avaliar_modelos.py
  python scripts/avaliar_modelos.py --modelos gemma4:e4b qwen3.5:4b --ks 3
  python scripts/avaliar_modelos.py --retomar medicoes/avaliacao/20261121_180000
  python scripts/avaliar_modelos.py --consolidar medicoes/avaliacao/20261121_180000
  python scripts/avaliar_modelos.py --relatorio medicoes/avaliacao/20261121_180000
  python scripts/avaliar_modelos.py --comparar-busca      (só a busca, sem LLM)

Depois da rodada, a equipe preenche nota_fidelidade e nota_correcao no
notas.csv (0, 1 ou 2) e roda --consolidar para escolher a configuração:
primeiro a qualidade como filtro, depois a mais rápida entre as aprovadas.
"""
if __package__ in (None, ""):  # executado como arquivo (python scripts/avaliar_modelos.py)
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

import argparse
import csv
import json
import math
import platform
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from statistics import mean, median
from time import perf_counter

RAIZ = Path(__file__).resolve().parents[1]
GABARITO_PADRAO = RAIZ / "avaliacao" / "gabarito.json"

MODELOS_PADRAO = ["gemma4:e2b", "gemma4:e4b", "qwen3.5:4b", "qwen3.5:9b"]
KS_PADRAO = [2, 3]

# Critérios de aprovação (qualidade é filtro, não peso).
MIN_FIDELIDADE_MAXIMA = 0.90   # >= 90% das respostas com fidelidade 2
MAX_INVENCOES = 0              # nenhuma resposta com fidelidade 0
MIN_RECUSA_CORRETA = 1.0       # todas as perguntas fora do escopo recusadas

COLUNAS_CSV = [
    "id", "modelo", "k", "pergunta", "fora_do_escopo", "resposta_esperada",
    "fonte_esperada", "resposta", "trechos_recuperados", "busca_ok", "recusou",
    "cita_fonte", "tempo_total_s", "nota_fidelidade", "nota_correcao", "observacao",
]

_REFERENCIA = re.compile(r"\[\d+\]")
_RECUSAS = ("nao encontrei", "nao possuo informac", "nao tenho informac", "nao ha informac", "nao posso")


# ---------------------------------------------------------------- métricas

def normalizar(texto: str) -> str:
    """Texto em minúsculas, sem acentos e com espaços simples."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento).lower().strip()


def busca_encontrou(trechos: list[str], evidencias: list[str]) -> bool | None:
    """True se algum trecho recuperado contém alguma evidência; None se não se aplica."""
    if not evidencias:
        return None
    textos = [normalizar(t) for t in trechos]
    return any(normalizar(e) in t for e in evidencias for t in textos)


def recusou(resposta: str) -> bool:
    """True se a resposta contém uma das frases de recusa."""
    texto = normalizar(resposta)
    return any(marca in texto for marca in _RECUSAS)


def cita_fonte(resposta: str) -> bool:
    """True se a resposta tem uma referência no formato [n]."""
    return bool(_REFERENCIA.search(resposta))


def citacao_invalida(resposta: str, quantidade_trechos: int) -> bool:
    """Cita trecho inexistente ([38] com 3 trechos) ou fora do formato [n]
    ("[Art. 21]", "[1§2º]")."""
    for grupo in re.findall(r"\[([^\[\]]*)\]", resposta):
        if not re.search(r"\d|\bart", grupo, re.IGNORECASE):
            continue
        for parte in grupo.split(","):
            if not re.fullmatch(r"\s*\d+\s*", parte) or not 1 <= int(parte) <= quantidade_trechos:
                return True
    return False


# RNF001: pelo menos 90% das respostas em até 15 segundos.
RNF001_PERCENTIL, RNF001_LIMITE_S = 0.90, 15


def percentil(valores: list[float], fracao: float) -> float:
    """Percentil pelo método do posto mais próximo."""
    ordenados = sorted(valores)
    return ordenados[math.ceil(fracao * len(ordenados)) - 1]


def p95(valores: list[float]) -> float:
    """Percentil 95 dos valores."""
    return percentil(valores, 0.95)


def p90(valores: list[float]) -> float:
    """Percentil de referência do RNF001 (p90) dos valores."""
    return percentil(valores, RNF001_PERCENTIL)


def nome_arquivo(modelo: str, k: int) -> str:
    """Nome do arquivo de resultados de um modelo e de um k (caracteres inválidos viram _)."""
    return f"{re.sub(r'[^A-Za-z0-9._-]', '_', modelo)}_k{k}.json"


def resumir(dados: dict) -> dict:
    """Métricas automáticas e tempos de uma configuração (modelo, k)."""
    itens = dados["respostas"]
    dentro = [i for i in itens if not i["fora_do_escopo"]]
    fora = [i for i in itens if i["fora_do_escopo"]]
    totais = [i["tempo_total_s"] for i in itens]
    com_llm = [i for i in itens if i.get("tokens_gerados")]
    tempo_gerar = sum(i["gerar_s"] for i in com_llm)

    def taxa(lista, condicao):
        """Proporção dos itens da lista que cumprem a condição (0 se a lista for vazia)."""
        return sum(1 for i in lista if condicao(i)) / len(lista) if lista else 0.0

    com_evidencia = [i for i in dentro if i["busca_ok"]]
    sem_evidencia = [i for i in dentro if i["busca_ok"] is False]
    respondidas = [i for i in dentro if not i["recusou"]]

    return {
        "modelo": dados["modelo"],
        "k": dados["k"],
        "busca_ok": taxa(dentro, lambda i: i["busca_ok"]),
        # recusou mesmo com a evidência nos trechos: erro do modelo
        "recusa_indevida": taxa(com_evidencia, lambda i: i["recusou"]),
        # a busca falhou: o certo é recusar, responder é arriscado
        "recusa_sem_evidencia": taxa(sem_evidencia, lambda i: i["recusou"]) if sem_evidencia else None,
        "cita_fonte": taxa(respondidas, lambda i: i["cita_fonte"]),
        # medida na resposta do modelo, antes da correção automática
        "citacao_invalida": taxa(
            respondidas, lambda i: citacao_invalida(i.get("resposta_bruta", i["resposta"]), len(i["trechos"]))
        ),
        "recusa_correta": taxa(fora, lambda i: i["recusou"]),
        "mediana_s": median(totais),
        "p90_s": p90(totais),
        "p95_s": p95(totais),
        "cumpre_rnf001": p90(totais) <= RNF001_LIMITE_S,
        "media_tokens_prompt": mean(i["tokens_prompt"] for i in com_llm) if com_llm else 0,
        "media_tokens_gerados": mean(i["tokens_gerados"] for i in com_llm) if com_llm else 0,
        "tokens_por_s": sum(i["tokens_gerados"] for i in com_llm) / tempo_gerar if tempo_gerar else 0,
    }


# ------------------------------------------------------------------ ollama

def ollama(*argumentos: str) -> subprocess.CompletedProcess:
    """Executa o comando ollama com os argumentos dados."""
    return subprocess.run(["ollama", *argumentos], text=True)


def modelos_instalados() -> str:
    """Saída do comando ollama list."""
    resultado = subprocess.run(["ollama", "list"], text=True, capture_output=True)
    return resultado.stdout


# ------------------------------------------------------------------ rodada

class RecuperadorEmCache:
    """Devolve a busca já feita para a pergunta (anonimizada)."""

    def __init__(self, resultados: dict[str, list]):
        """Recebe o resultado da busca de cada pergunta, já calculado."""
        self.resultados = resultados

    def buscar(self, pergunta: str):
        """Devolve o resultado guardado da pergunta, sem consultar o banco."""
        return self.resultados[pergunta]


def info_maquina() -> dict:
    """Dados da máquina (sistema, arquitetura e, quando disponíveis, CPU e memória) para registrar a
    medição.
    """
    info = {"sistema": f"{platform.system()} {platform.release()}", "arquitetura": platform.machine()}
    if platform.system() == "Darwin":
        for chave, sysctl in (("cpu", "machdep.cpu.brand_string"), ("memoria_bytes", "hw.memsize")):
            saida = subprocess.run(["sysctl", "-n", sysctl], text=True, capture_output=True).stdout.strip()
            info[chave] = int(saida) if saida.isdigit() else saida
        if isinstance(info.get("memoria_bytes"), int):
            info["memoria_gb"] = round(info.pop("memoria_bytes") / 1024**3)
    return info


def commit_atual() -> str:
    """Hash curto do commit atual do repositório."""
    saida = subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "--short", "HEAD"], text=True, capture_output=True)
    return saida.stdout.strip()


def rodar(args) -> Path:
    """Executa a rodada: para cada modelo e k, roda o gabarito e salva respostas e tempos em
    medicoes/avaliacao/<data>/.
    """
    from dotenv import load_dotenv

    load_dotenv(RAIZ / ".env")

    from chat.services.llm_client import ClienteLLM
    from chat.services.anonimizador import criar_filtro
    from knowledge.services.embeddings import GeradorDeEmbeddings
    from chat.services.orquestrador import OrquestradorDeChat
    from chat.services.recuperador import Recuperador, conectar, ler_distancia_maxima, ler_peso_textual

    if shutil.which("ollama") is None:
        sys.exit("O comando 'ollama' não foi encontrado. Abra o Ollama e tente de novo.")

    perguntas = json.loads(Path(args.gabarito).read_text(encoding="utf-8"))["perguntas"]
    pasta = Path(args.retomar) if args.retomar else RAIZ / "medicoes" / "avaliacao" / f"{datetime.now():%Y%m%d_%H%M%S}"
    pasta.mkdir(parents=True, exist_ok=True)

    ambiente_arquivo = pasta / "ambiente.json"
    if not ambiente_arquivo.exists():
        ambiente_arquivo.write_text(json.dumps({
            "inicio": datetime.now().isoformat(timespec="seconds"),
            "maquina": info_maquina(),
            "commit": commit_atual(),
            "modelos": args.modelos,
            "ks": args.ks,
            "gabarito": str(Path(args.gabarito).resolve().relative_to(RAIZ)),
            "perguntas": len(perguntas),
            "distancia_maxima": ler_distancia_maxima(),
            "busca": args.busca,
            "peso_textual": ler_peso_textual(),
            "modelos_instalados_antes": modelos_instalados(),
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    filtro = criar_filtro()
    gerador = GeradorDeEmbeddings()

    # 1) Busca: uma vez por k, reaproveitada por todos os modelos.
    buscas: dict[int, dict[str, list]] = {}
    tempos_busca: dict[int, dict[str, float]] = {}
    with conectar() as conexao:
        for k in args.ks:
            recuperador = Recuperador(
                gerador, conexao, k=k, distancia_maxima=ler_distancia_maxima(), hibrida=args.busca == "hibrida",
            )
            buscas[k], tempos_busca[k] = {}, {}
            for item in perguntas:
                pergunta_filtrada = filtro.filtrar(item["pergunta"])
                buscas[k][pergunta_filtrada] = recuperador.buscar(pergunta_filtrada)
                tempos_busca[k][pergunta_filtrada] = recuperador.ultimo_tempo_s
    print(f"Busca feita para k = {args.ks}.")

    # 2) Geração: um modelo por vez, desinstalado no final.
    for numero, modelo in enumerate(args.modelos):
        pendentes = [k for k in args.ks if not (pasta / nome_arquivo(modelo, k)).exists()]
        if not pendentes:
            print(f"\n== {modelo}: já avaliado, pulando.")
            continue

        print(f"\n== {modelo}: baixando...")
        if ollama("pull", modelo).returncode != 0:
            print(f"Não foi possível baixar {modelo}; seguindo para o próximo.")
            continue

        try:
            cliente = ClienteLLM(modelo=modelo)
            print("Aquecimento (descartado)...")
            cliente.gerar_resposta([{"role": "user", "content": "Responda apenas: ok"}])

            for indice_k, k in enumerate(pendentes):
                if indice_k or numero:
                    print(f"Pausa de {args.pausa} s para o computador esfriar...")
                    time.sleep(args.pausa)

                chat = OrquestradorDeChat(filtro, RecuperadorEmCache(buscas[k]), cliente)
                respostas = []
                for item in perguntas:
                    pergunta_filtrada = filtro.filtrar(item["pergunta"])
                    trechos = buscas[k][pergunta_filtrada]
                    cliente.ultima_medicao = {}

                    inicio = perf_counter()
                    try:
                        resultado = chat.responder(item["pergunta"])
                        resposta = resultado.resposta
                        resposta_bruta = resultado.resposta_bruta or resposta
                        erro = None
                    except Exception as excecao:  # registra e segue
                        resposta, resposta_bruta, erro = "", "", str(excecao)
                    tempo_llm_e_filtro = perf_counter() - inicio
                    total = tempo_llm_e_filtro + tempos_busca[k][pergunta_filtrada]

                    medicao = cliente.ultima_medicao
                    respostas.append({
                        "id": item["id"],
                        "pergunta": item["pergunta"],
                        "fora_do_escopo": item["fora_do_escopo"],
                        "resposta": resposta,
                        "resposta_bruta": resposta_bruta,
                        "erro": erro,
                        "trechos": [{"titulo": t[1], "distancia": round(float(t[3]), 4), "texto": t[0]} for t in trechos],
                        "busca_ok": busca_encontrou([t[0] for t in trechos], item["evidencias"]),
                        "recusou": recusou(resposta),
                        "cita_fonte": cita_fonte(resposta),
                        "tempo_total_s": round(total, 3),
                        "busca_s": round(tempos_busca[k][pergunta_filtrada], 3),
                        "ler_prompt_s": round(medicao.get("ler_prompt_s", 0), 3),
                        "gerar_s": round(medicao.get("gerar_s", 0), 3),
                        "tokens_prompt": medicao.get("tokens_prompt", 0),
                        "tokens_gerados": medicao.get("tokens_gerados", 0),
                    })
                    print(f"[{modelo} k={k}] {item['id']} {total:5.1f} s | {item['pergunta'][:60]}")

                dados = {"modelo": modelo, "k": k, "data": datetime.now().isoformat(timespec="seconds"), "respostas": respostas}
                (pasta / nome_arquivo(modelo, k)).write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
                escrever_relatorios(pasta, perguntas)
        finally:
            if modelo in args.manter:
                print(f"Mantendo {modelo} instalado (--manter).")
            else:
                print(f"Desinstalando {modelo}...")
                ollama("rm", modelo)

    escrever_relatorios(pasta, perguntas)
    print(f"\nResultados em {pasta.relative_to(RAIZ)}")
    return pasta


def comparar_busca(args) -> None:
    """Só a busca (sem LLM): % de perguntas com a evidência nos k trechos,
    para busca vetorial e híbrida. Rápido; serve para escolher a busca."""
    from dotenv import load_dotenv

    load_dotenv(RAIZ / ".env")

    from chat.services.anonimizador import criar_filtro
    from knowledge.services.embeddings import GeradorDeEmbeddings
    from chat.services.recuperador import Recuperador, conectar

    perguntas = [p for p in json.loads(Path(args.gabarito).read_text(encoding="utf-8"))["perguntas"]
                 if not p["fora_do_escopo"]]
    filtro, gerador = criar_filtro(), GeradorDeEmbeddings()
    ks = sorted(set(args.ks) | {3, 5})

    modos = [("vetorial", None), ("hibrida 1.0", 1.0), ("hibrida 0.5", 0.5), ("hibrida 0.25", 0.25)]
    resultados: dict[tuple[str, int], list[bool]] = {}
    with conectar() as conexao:
        for nome, peso in modos:
            for k in ks:
                recuperador = Recuperador(gerador, conexao, k=k, hibrida=peso is not None, peso_textual=peso)
                resultados[(nome, k)] = [
                    bool(busca_encontrou([t[0] for t in recuperador.buscar(filtro.filtrar(p["pergunta"]))], p["evidencias"]))
                    for p in perguntas
                ]

    linhas = ["# Comparação da busca (sem LLM)", "",
              "| Pergunta | " + " | ".join(f"{m} k={k}" for m, k in resultados) + " |",
              "|---|" + "---|" * len(resultados)]
    for i, p in enumerate(perguntas):
        linhas.append(f"| {p['id']} {p['pergunta'][:50]} | " +
                      " | ".join("ok" if v[i] else "**falhou**" for v in resultados.values()) + " |")
    linhas.append("| **Total** | " + " | ".join(f"**{sum(v)}/{len(v)}**" for v in resultados.values()) + " |")

    pasta = RAIZ / "medicoes" / "busca"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / f"busca_{datetime.now():%Y%m%d_%H%M%S}.md"
    arquivo.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("\n".join(linhas))
    print(f"\nSalvo em {arquivo.relative_to(RAIZ)}")


# -------------------------------------------------------------- relatórios

def carregar_configuracoes(pasta: Path) -> list[dict]:
    """Lê os resultados <modelo>_k<k>.json de uma pasta de rodada."""
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(pasta.glob("*_k*.json"))]


def escrever_relatorios(pasta: Path, perguntas: list[dict]) -> None:
    """Gera resumo.md e notas.csv de uma rodada, preservando as notas humanas já preenchidas."""
    gabarito = {p["id"]: p for p in perguntas}
    configuracoes = carregar_configuracoes(pasta)

    # notas.csv: preserva notas já preenchidas se o arquivo existir
    arquivo_csv = pasta / "notas.csv"
    notas_existentes = {}
    if arquivo_csv.exists():
        with arquivo_csv.open(encoding="utf-8-sig", newline="") as f:
            for linha in csv.DictReader(f, delimiter=";"):
                notas_existentes[(linha["modelo"], linha["k"], linha["id"])] = linha

    with arquivo_csv.open("w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUNAS_CSV, delimiter=";")
        escritor.writeheader()
        for dados in configuracoes:
            for r in dados["respostas"]:
                anterior = notas_existentes.get((dados["modelo"], str(dados["k"]), r["id"]), {})
                esperado = gabarito.get(r["id"], {})
                escritor.writerow({
                    "id": r["id"],
                    "modelo": dados["modelo"],
                    "k": dados["k"],
                    "pergunta": r["pergunta"],
                    "fora_do_escopo": "sim" if r["fora_do_escopo"] else "não",
                    "resposta_esperada": esperado.get("resposta_esperada", ""),
                    "fonte_esperada": esperado.get("fonte", ""),
                    "resposta": r["resposta"] or f"ERRO: {r['erro']}",
                    "trechos_recuperados": " || ".join(
                        f"[{n}] {t['texto'][:300]}" for n, t in enumerate(r["trechos"], start=1)
                    ),
                    "busca_ok": {True: "sim", False: "não", None: ""}[r["busca_ok"]],
                    "recusou": "sim" if r["recusou"] else "não",
                    "cita_fonte": "sim" if r["cita_fonte"] else "não",
                    "tempo_total_s": str(r["tempo_total_s"]).replace(".", ","),
                    "nota_fidelidade": anterior.get("nota_fidelidade", ""),
                    "nota_correcao": anterior.get("nota_correcao", ""),
                    "observacao": anterior.get("observacao", ""),
                })

    linhas = [
        "# Avaliação de modelos do InfoSUS",
        "",
        "Métricas automáticas (as notas humanas entram com `--consolidar`).",
        "",
        "| Modelo | k | Busca ok | Recusa indevida | Recusa sem evidência | Cita fonte | Citação inválida | Recusa correta (fora) | Mediana (s) | p90 (s) | RNF001 (p90 ≤ 15 s) | Tokens prompt | Tokens gerados | Tokens/s |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for dados in configuracoes:
        m = resumir(dados)
        linhas.append(
            f"| {m['modelo']} | {m['k']} | {m['busca_ok']:.0%} | {m['recusa_indevida']:.0%} | "
            f"{'—' if m['recusa_sem_evidencia'] is None else format(m['recusa_sem_evidencia'], '.0%')} | "
            f"{m['cita_fonte']:.0%} | {m['citacao_invalida']:.0%} | {m['recusa_correta']:.0%} | {m['mediana_s']:.1f} | {m['p90_s']:.1f} | {'sim' if m['cumpre_rnf001'] else 'não'} | {m['media_tokens_prompt']:.0f} | "
            f"{m['media_tokens_gerados']:.0f} | {m['tokens_por_s']:.1f} |"
        )
    linhas += [
        "",
        "**Legenda**",
        "- *Busca ok*: entre as perguntas do escopo, % em que algum trecho recuperado contém a evidência do gabarito.",
        "- *Recusa indevida*: entre as perguntas em que a busca trouxe a evidência, % respondidas com \"não encontrei\" (erro do modelo).",
        "- *Recusa sem evidência*: entre as perguntas em que a busca NÃO trouxe a evidência, % recusadas (o certo; responder aqui é arriscado).",
        "- *Cita fonte*: % das respostas (não recusadas) com referência [n].",
        "- *Citação inválida*: % das respostas que citam um trecho inexistente (ex.: [38] com 3 trechos).",
        "- *Recusa correta*: % das perguntas fora do escopo que foram recusadas.",
        "- Tempo total = busca + anonimização + LLM. O aquecimento de cada modelo é descartado.",
    ]
    (pasta / "resumo.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")


def consolidar(pasta: Path) -> None:
    """Junta as notas humanas do notas.csv às métricas e escolhe a configuração."""
    configuracoes = {(d["modelo"], str(d["k"])): d for d in carregar_configuracoes(pasta)}
    notas: dict[tuple[str, str], list[dict]] = {}
    with (pasta / "notas.csv").open(encoding="utf-8-sig", newline="") as f:
        for linha in csv.DictReader(f, delimiter=";"):
            notas.setdefault((linha["modelo"], linha["k"]), []).append(linha)

    resultados = []
    for chave, dados in configuracoes.items():
        m = resumir(dados)
        avaliadas = [
            l for l in notas.get(chave, [])
            if l["fora_do_escopo"] == "não" and l["nota_fidelidade"].strip() != ""
        ]
        faltando = sum(1 for l in notas.get(chave, []) if l["fora_do_escopo"] == "não") - len(avaliadas)
        fidelidade = [int(l["nota_fidelidade"]) for l in avaliadas]
        correcao = [int(l["nota_correcao"]) for l in avaliadas if l["nota_correcao"].strip() != ""]

        # Fora do escopo: se a equipe deu nota de correção, ela vale mais que a
        # detecção automática de recusa (ex.: "procure um médico" também é recusa).
        fora = [l for l in notas.get(chave, []) if l["fora_do_escopo"] == "sim"]
        if fora and all(l["nota_correcao"].strip() != "" for l in fora):
            m["recusa_correta"] = sum(1 for l in fora if int(l["nota_correcao"]) == 2) / len(fora)

        m["notas_faltando"] = faltando
        m["fidelidade_maxima"] = sum(1 for n in fidelidade if n == 2) / len(fidelidade) if fidelidade else 0
        m["invencoes"] = sum(1 for n in fidelidade if n == 0)
        m["correcao_media"] = mean(correcao) if correcao else 0
        m["aprovado"] = (
            faltando == 0
            and m["fidelidade_maxima"] >= MIN_FIDELIDADE_MAXIMA
            and m["invencoes"] <= MAX_INVENCOES
            and m["recusa_correta"] >= MIN_RECUSA_CORRETA
        )
        resultados.append(m)

    aprovados = sorted((r for r in resultados if r["aprovado"]), key=lambda r: (r["mediana_s"], r["p90_s"]))
    linhas = [
        "# Resultado consolidado",
        "",
        f"Regra: aprovado se fidelidade 2 em ≥ {MIN_FIDELIDADE_MAXIMA:.0%} das respostas, "
        f"{MAX_INVENCOES} invenção (fidelidade 0) e {MIN_RECUSA_CORRETA:.0%} de recusa correta fora do escopo. "
        "Entre os aprovados, vence a menor mediana de tempo.",
        "",
        "| Modelo | k | Aprovado | Fidelidade 2 | Invenções | Correção média | Recusa correta | Mediana (s) | p90 (s) | RNF001 (p90 ≤ 15 s) | Notas faltando |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(resultados, key=lambda r: (not r["aprovado"], r["mediana_s"])):
        linhas.append(
            f"| {r['modelo']} | {r['k']} | {'sim' if r['aprovado'] else 'não'} | {r['fidelidade_maxima']:.0%} | "
            f"{r['invencoes']} | {r['correcao_media']:.2f} | {r['recusa_correta']:.0%} | {r['mediana_s']:.1f} | "
            f"{r['p90_s']:.1f} | {'sim' if r['cumpre_rnf001'] else 'não'} | {r['notas_faltando']} |"
        )
    linhas += ["", f"**Escolha:** {aprovados[0]['modelo']} com k = {aprovados[0]['k']}" if aprovados
               else "**Nenhuma configuração aprovada.** Veja quais critérios falharam antes de trocar por velocidade."]
    (pasta / "resultado_final.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("\n".join(linhas))


def main():
    """Lê os argumentos e executa a rodada, a retomada, o relatório, a consolidação ou a comparação
    de busca.
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--modelos", nargs="+", default=MODELOS_PADRAO)
    parser.add_argument("--ks", nargs="+", type=int, default=KS_PADRAO)
    parser.add_argument("--gabarito", default=str(GABARITO_PADRAO))
    parser.add_argument("--pausa", type=int, default=60, help="segundos de pausa entre configurações (resfriamento)")
    parser.add_argument("--manter", nargs="*", default=[], help="modelos que NÃO devem ser desinstalados no fim")
    parser.add_argument("--retomar", help="pasta de uma rodada interrompida, para continuar de onde parou")
    parser.add_argument("--consolidar", help="pasta de uma rodada com notas preenchidas")
    parser.add_argument("--relatorio", help="refaz resumo.md e notas.csv de uma rodada (preserva as notas)")
    parser.add_argument("--busca", choices=["hibrida", "vetorial"], default="hibrida")
    parser.add_argument("--comparar-busca", action="store_true", help="só compara busca vetorial x híbrida, sem LLM")
    args = parser.parse_args()

    if args.comparar_busca:
        comparar_busca(args)
    elif args.consolidar:
        consolidar(Path(args.consolidar))
    elif args.relatorio:
        perguntas = json.loads(Path(args.gabarito).read_text(encoding="utf-8"))["perguntas"]
        escrever_relatorios(Path(args.relatorio), perguntas)
        print((Path(args.relatorio) / "resumo.md").read_text(encoding="utf-8"))
    else:
        rodar(args)


if __name__ == "__main__":
    main()
