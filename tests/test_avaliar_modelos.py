import csv
import json

from scripts import avaliar_modelos as av


def test_normalizacao_ignora_acentos_e_espacos():
    assert av.normalizar("Núcleo  Interno\nde Regulação") == "nucleo interno de regulacao"


def test_busca_encontrou():
    trechos = ["CAPÍTULO II\n\nArt. 29 ... o transporte sanitário eletivo o destinado a usuários"]
    assert av.busca_encontrou(trechos, ["transporte sanitario eletivo o destinado"]) is True
    assert av.busca_encontrou(trechos, ["Rede Cegonha"]) is False
    assert av.busca_encontrou(trechos, []) is None


def test_recusa_e_citacao():
    assert av.recusou("Não encontrei informação suficiente nos documentos consultados.")
    assert not av.recusou("O TFD garante acesso [1].")
    assert av.cita_fonte("O TFD garante acesso [1].")
    assert not av.cita_fonte("O TFD garante acesso.")


def test_p90_e_regra_do_rnf001():
    assert av.p90(list(range(1, 21))) == 18
    assert av.RNF001_PERCENTIL == 0.90 and av.RNF001_LIMITE_S == 15


def test_p95_posto_mais_proximo():
    assert av.p95(list(range(1, 21))) == 19
    assert av.p95([5.0]) == 5.0


def _resposta(id_, fora, busca_ok, recusou, cita, tempo):
    return {"id": id_, "pergunta": id_, "fora_do_escopo": fora, "resposta": "r [1]" if cita else "r",
            "erro": None, "trechos": [], "busca_ok": busca_ok, "recusou": recusou, "cita_fonte": cita,
            "tempo_total_s": tempo, "busca_s": 0.2, "ler_prompt_s": 1, "gerar_s": 2,
            "tokens_prompt": 900, "tokens_gerados": 40}


def _rodada(tmp_path, modelo, k, tempos):
    dados = {"modelo": modelo, "k": k, "data": "x", "respostas": [
        _resposta("q01", False, True, False, True, tempos[0]),
        _resposta("q02", False, True, False, True, tempos[1]),
        _resposta("q19", True, None, True, False, tempos[2]),
    ]}
    (tmp_path / av.nome_arquivo(modelo, k)).write_text(json.dumps(dados), encoding="utf-8")


PERGUNTAS = [{"id": "q01", "resposta_esperada": "a", "fonte": "f"},
             {"id": "q02", "resposta_esperada": "b", "fonte": "f"},
             {"id": "q19", "resposta_esperada": "recusar", "fonte": ""}]


def _dar_notas(pasta, notas):
    arquivo = pasta / "notas.csv"
    with arquivo.open(encoding="utf-8-sig", newline="") as f:
        linhas = list(csv.DictReader(f, delimiter=";"))
    for linha in linhas:
        fid, cor = notas[(linha["modelo"], linha["id"])]
        linha["nota_fidelidade"], linha["nota_correcao"] = fid, cor
    with arquivo.open("w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=av.COLUNAS_CSV, delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)


def test_relatorio_preserva_notas_e_consolidacao_escolhe_o_mais_rapido_aprovado(tmp_path):
    _rodada(tmp_path, "rapido:1b", 2, [3.0, 3.0, 1.0])   # mais rápido, mas inventa
    _rodada(tmp_path, "bom:4b", 2, [8.0, 9.0, 2.0])
    _rodada(tmp_path, "lento:9b", 2, [20.0, 25.0, 3.0])
    av.escrever_relatorios(tmp_path, PERGUNTAS)

    _dar_notas(tmp_path, {
        ("rapido:1b", "q01"): ("0", "0"), ("rapido:1b", "q02"): ("2", "2"), ("rapido:1b", "q19"): ("", "2"),
        ("bom:4b", "q01"): ("2", "2"), ("bom:4b", "q02"): ("2", "1"), ("bom:4b", "q19"): ("", "2"),
        ("lento:9b", "q01"): ("2", "2"), ("lento:9b", "q02"): ("2", "2"), ("lento:9b", "q19"): ("", "2"),
    })

    # Regerar o relatório (ex.: nova configuração) não pode apagar as notas.
    av.escrever_relatorios(tmp_path, PERGUNTAS)
    with (tmp_path / "notas.csv").open(encoding="utf-8-sig", newline="") as f:
        assert {l["nota_fidelidade"] for l in csv.DictReader(f, delimiter=";")} >= {"0", "2"}

    av.consolidar(tmp_path)
    final = (tmp_path / "resultado_final.md").read_text(encoding="utf-8")
    assert "**Escolha:** bom:4b com k = 2" in final
    assert "| rapido:1b | 2 | não |" in final


def test_sem_notas_nada_e_aprovado(tmp_path):
    _rodada(tmp_path, "bom:4b", 3, [8.0, 9.0, 2.0])
    av.escrever_relatorios(tmp_path, PERGUNTAS)
    av.consolidar(tmp_path)
    assert "Nenhuma configuração aprovada" in (tmp_path / "resultado_final.md").read_text(encoding="utf-8")


def test_citacao_invalida():
    assert av.citacao_invalida("Ver [38] e [39].", 3)
    assert av.citacao_invalida("Ver [1, 4].", 3)
    assert not av.citacao_invalida("Ver [1] e [3].", 3)
    assert not av.citacao_invalida("Sem citação.", 3)
    assert av.citacao_invalida("Ver [Art. 21].", 3)
    assert av.citacao_invalida("Ver [1§2º].", 3)


def test_recusa_so_e_indevida_quando_a_busca_trouxe_a_evidencia():
    dados = {"modelo": "m", "k": 3, "respostas": [
        {**_resposta("q01", False, True, False, True, 1.0), "trechos": [{}] * 3},
        {**_resposta("q02", False, True, True, False, 1.0), "trechos": [{}] * 3},   # erro
        {**_resposta("q03", False, False, True, False, 1.0), "trechos": [{}] * 3},  # certo
        {**_resposta("q04", False, False, False, True, 1.0), "trechos": [{}] * 3},  # arriscado
    ]}
    m = av.resumir(dados)
    assert m["recusa_indevida"] == 0.5
    assert m["recusa_sem_evidencia"] == 0.5


def test_gabarito_tem_50_perguntas_institucionais_com_evidencia():
    """CQ-03 do P3: pelo menos 50 perguntas institucionais rotuladas."""
    from pathlib import Path

    gabarito = json.loads((Path(__file__).resolve().parents[1] / "avaliacao" / "gabarito.json")
                          .read_text(encoding="utf-8"))
    perguntas = gabarito["perguntas"]
    no_escopo = [q for q in perguntas if not q["fora_do_escopo"]]
    assert len(no_escopo) >= 50
    assert all(q["evidencias"] and q["fonte"] for q in no_escopo)
    assert len({q["id"] for q in perguntas}) == len(perguntas)


def test_tabela_de_limiares_conta_barradas():
    from scripts.calibrar_limiar import tabela_de_limiares

    tabela = dict((lim, (fora, dentro)) for lim, fora, dentro in tabela_de_limiares([0.1, 0.15], [0.14, 0.2]))
    assert tabela[0.15] == (1, 0)   # barra só a de 0.2 fora; nenhuma dentro
    assert tabela[0.14] == (1, 1)
