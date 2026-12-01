"""Agrupamento das perguntas frequentes por tópico (RF008)."""
import json
from pathlib import Path

from dashboard.topicos import OUTROS, agrupar, chave, classificar

TFD = "Para que serve o Tratamento Fora do Domicílio (TFD)"


def test_variacoes_da_mesma_pergunta_viram_uma_so():
    assert chave(TFD) == chave(TFD + "?") == chave(TFD + " 18:21") == chave(TFD.upper())
    ranking, topicos = agrupar([TFD, TFD + " 18:21", TFD + "?", "O que é a RNDS?"])
    assert ranking[0] == {"tema": TFD, "topico": "Transporte e TFD", "quantidade": 3}
    assert topicos[0]["topico"] == "Transporte e TFD" and topicos[0]["quantidade"] == 3


def test_classificacao_por_topico():
    esperado = {
        "O que é o TFD, o Tratamento Fora do Domicílio?": "Transporte e TFD",
        "O posto de saúde faz acompanhamento de pré-natal?": "Saúde da mulher e da criança",
        "Posso ter acesso ao meu prontuário?": "Direitos e deveres do usuário",
        "O que é a fila única no SUS?": "Regulação e fila de espera",
        "O que é a Rede de Atenção à Saúde (RAS)?": "Rede de Atenção à Saúde",
        "Onde devo ir para usar os serviços da atenção primária?": "Atenção Primária",
        "Qual é a capital da França?": OUTROS,
    }
    for pergunta, topico in esperado.items():
        assert classificar(pergunta) == topico, pergunta


def test_quase_todo_o_gabarito_cai_em_algum_topico():
    caminho = Path(__file__).resolve().parents[1] / "avaliacao" / "gabarito.json"
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados = dados if isinstance(dados, list) else dados["perguntas"]
    perguntas = [i["pergunta"] for i in dados if isinstance(i, dict) and not i.get("fora_do_escopo")]
    sem_topico = [p for p in perguntas if classificar(p) == OUTROS]
    assert len(sem_topico) <= len(perguntas) * 0.1, sem_topico


def test_outros_assuntos_fica_por_ultimo():
    _, topicos = agrupar(["Qual é a capital da França?"] * 5 + ["O que é a RAS?"])
    assert topicos[-1]["topico"] == OUTROS
