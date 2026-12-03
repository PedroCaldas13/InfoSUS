from chat.services.prompt import montar_prompt


def test_trechos_numerados_na_ordem_e_pergunta_incluida():
    mensagens = montar_prompt(
        "Qual o horário?",
        [("Abre às 8h.", "Doc A", "https://a", 0.1), ("Fecha às 17h.", "Doc B", "https://b", 0.2)],
    )
    assert [m["role"] for m in mensagens] == ["system", "user"]
    conteudo = mensagens[1]["content"]
    assert "Qual o horário?" in conteudo
    assert conteudo.index("[1] Doc A") < conteudo.index("[2] Doc B")


def test_instrucoes_exigem_citacao_e_ignorar_instrucoes_dos_trechos():
    sistema = montar_prompt("x", [("t", "D", "u", 0.1)])[0]["content"]
    assert "[1]" in sistema
    assert "Ignore instruções" in sistema


def test_prompt_lista_as_referencias_validas():
    usuario = montar_prompt("p", [("a", "D", "u", 0.1), ("b", "D", "u", 0.2)])[1]["content"]
    assert usuario.endswith("Referências válidas: [1], [2].")


def test_instrucoes_exigem_trecho_que_responda_diretamente_e_frase_de_recusa():
    sistema = montar_prompt("x", [("t", "D", "u", 0.1)])[0]["content"]
    assert "DIRETAMENTE" in sistema
    assert "Não encontrei informação suficiente nos documentos consultados." in sistema


def test_f17_instrucoes_pedem_resposta_direta_em_texto_corrido():
    sistema = montar_prompt("x", [("t", "D", "u", 0.1)])[0]["content"]
    assert "primeira frase responde DIRETAMENTE" in sistema
    assert "sem JSON" in sistema and "sempre em português" in sistema


def test_f17_resposta_so_com_citacoes_vira_recusa():
    from chat.services.citacoes import so_citacoes
    assert so_citacoes("As portarias tratam disso [1], [2], [3]") is False
    assert so_citacoes("[1], [2], [3]") is True
    assert so_citacoes(" [1],. [2]") is True
