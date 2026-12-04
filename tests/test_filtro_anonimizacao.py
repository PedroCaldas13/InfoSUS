"""Usa o spaCy de verdade (pt_core_news_sm); é pulado se o modelo não existir."""
import pytest

pytest.importorskip("presidio_analyzer")
spacy = pytest.importorskip("spacy")
if not spacy.util.is_package("pt_core_news_sm"):
    pytest.skip("modelo pt_core_news_sm não instalado", allow_module_level=True)

from chat.services.anonimizador import criar_filtro  # noqa: E402


@pytest.fixture(scope="module")
def filtro():
    return criar_filtro()


@pytest.mark.parametrize("pergunta", [
    "Como funciona o SUS em Sergipe?",
    "Quais são as diretrizes da Política Nacional de Regulação?",
    "O que faz a Atenção Primária à Saúde em Aracaju?",
    "Como funciona o TFD no Hospital de Urgência de Sergipe?",
    "Qual é o papel da Atenção Primária na regulação do acesso?",
    "Qual é o papel da Atenção Primária na Rede de Atenção à Saúde?",
    "Como acessar a Farmácia Popular?",
])
def test_termos_do_dominio_sao_preservados(filtro, pergunta):
    assert filtro.filtrar(pergunta) == pergunta


def test_dados_do_cidadao_sao_removidos(filtro):
    pergunta = "Sou Maria de Souza, email maria@gmail.com, telefone (79) 99999-1234. O SUS cobre?"
    filtrada = filtro.filtrar(pergunta)
    for dado in ("Maria de Souza", "maria@gmail.com", "99999-1234"):
        assert dado not in filtrada
    assert "SUS" in filtrada


@pytest.mark.parametrize("pergunta, nome", [
    ("Meu nome é Ana Souza e preciso fazer um exame.", "Ana Souza"),
    ("O doutor João Pereira disse que preciso de cirurgia, como entro na fila?", "João Pereira"),
])
def test_nomes_de_pessoas_continuam_removidos(filtro, pergunta, nome):
    assert nome not in filtro.filtrar(pergunta)


@pytest.mark.parametrize("pergunta, dado, marcador", [
    ("Meu CPF é 123.456.789-09, como agendo consulta?", "123.456.789-09", "<BR_CPF>"),
    ("cpf 12345678909 preciso de TFD", "12345678909", "<BR_CPF>"),
    ("CPF: 123 456 789 09 e preciso de TFD", "123 456 789 09", "<BR_CPF>"),
    ("Meu cartão SUS 898 0012 3456 7890 não funciona", "898 0012 3456 7890", "<BR_CNS>"),
    ("CNS 700000000000000 como atualizar?", "700000000000000", "<BR_CNS>"),
    ("Moro na Rua das Flores 123, Aracaju. Como pedir TFD?", "Rua das Flores 123", "<BR_ENDERECO>"),
    ("Av. Beira Mar nº 500, apto 12, posso usar transporte sanitário?", "Beira Mar", "<BR_ENDERECO>"),
    ("Meu CEP é 49000-000, onde fica a UBS?", "49000-000", "<BR_CEP>"),
    ("Me liga no 79 99999-1234 sobre o TFD", "99999-1234", "<PHONE_NUMBER>"),
    ("Tenho diabetes e HIV, como pegar medicamento?", "diabetes", "<DADO_DE_SAUDE>"),
    ("Fui diagnosticada com câncer de mama, como funciona o TFD?", "câncer", "<DADO_DE_SAUDE>"),
    ("Minha mãe tem Alzheimer, ela tem direito a transporte?", "Alzheimer", "<DADO_DE_SAUDE>"),
])
def test_identificadores_e_dados_de_saude_sao_mascarados(filtro, pergunta, dado, marcador):
    filtrada = filtro.filtrar(pergunta)
    assert dado not in filtrada
    assert marcador in filtrada


@pytest.mark.parametrize("pergunta", [
    "Quais são as diretrizes da Portaria 9.262 de 2025 sobre o art. 29?",
    "Tenho direito a transporte sanitário?",
    "Estou com dúvida sobre o TFD",
    "Onde fica a Avenida Presidente Vargas?",
    "Portaria nº 3 de 2017, Anexo 1234",
])
def test_numeros_e_termos_institucionais_nao_sao_mascarados(filtro, pergunta):
    assert filtro.filtrar(pergunta) == pergunta


def test_bateria_sintetica_de_20_consultas_nao_vaza_identificadores(filtro):
    """RF009/RNF007: 20 consultas sintéticas; nenhum identificador original sobra."""
    consultas = [
        ("Meu CPF é 111.444.777-35, posso pedir TFD?", ["111.444.777-35"]),
        ("cpf 11144477735 e telefone (79) 98888-7766", ["11144477735", "98888-7766"]),
        ("Sou João da Silva Santos, CPF 222.333.444-05", ["João da Silva Santos", "222.333.444-05"]),
        ("Maria Aparecida de Souza quer saber do transporte", ["Maria Aparecida de Souza"]),
        ("Escreva para ana.lima@email.com sobre a regulação", ["ana.lima@email.com"]),
        ("Meu e-mail é pedro_99@gmail.com e meu CPF 333.222.111-09", ["pedro_99@gmail.com", "333.222.111-09"]),
        ("Cartão SUS 898 0012 3456 7890, como renovar?", ["898 0012 3456 7890"]),
        ("CNS 700 0000 0000 0000 foi bloqueado", ["700 0000 0000 0000"]),
        ("Ligue 79 99123-4567 para falar do TFD", ["99123-4567"]),
        ("Meu telefone: (79) 3211-0000, preciso de ajuda com a fila", ["3211-0000"]),
        ("Moro na Rua das Palmeiras 45, Aracaju", ["Rua das Palmeiras 45"]),
        ("Endereço: Avenida Hermes Fontes, 1200, apto 301", ["Hermes Fontes"]),
        ("CEP 49010-120, qual UBS atende?", ["49010-120"]),
        ("Tenho diabetes e hipertensão, como retirar insulina?", ["diabetes", "hipertensão"]),
        ("Fui diagnosticado com tuberculose, tenho direito a transporte?", ["tuberculose"]),
        ("Sou portador de HIV, como funciona o atendimento?", ["HIV"]),
        ("Meu filho tem epilepsia e preciso de TFD", ["epilepsia"]),
        ("Sou Carlos Eduardo Pereira, CPF 444.555.666-77, tenho depressão", ["Carlos Eduardo Pereira", "444.555.666-77", "depressão"]),
        ("Lucia Ferreira, 79 98765-4321, lucia@x.com.br, CPF 555.666.777-88", ["Lucia Ferreira", "98765-4321", "lucia@x.com.br", "555.666.777-88"]),
        ("Rua Itabaiana 300, CEP 49015-000, cartão SUS 700 1234 5678 9012", ["Rua Itabaiana 300", "49015-000", "700 1234 5678 9012"]),
    ]
    assert len(consultas) == 20
    for pergunta, originais in consultas:
        filtrada = filtro.filtrar(pergunta)
        vazados = [o for o in originais if o in filtrada]
        assert not vazados, f"vazou {vazados} em: {filtrada}"


def test_falha_do_filtro_nao_devolve_o_texto_original():
    """Fail-closed (RN02): erro interno vira FalhaDoFiltro, sem o texto na mensagem."""
    from chat.services.anonimizador import FiltroAnonimizacao
    from chat.services.falhas import FalhaDoFiltro

    class AnalisadorQuebrado:
        def analyze(self, **_):
            raise RuntimeError("CPF 123.456.789-09 no erro")

    with pytest.raises(FalhaDoFiltro) as erro:
        FiltroAnonimizacao(AnalisadorQuebrado(), None).filtrar("Meu CPF é 123.456.789-09")
    assert "123.456.789-09" not in str(erro.value)


# ---------- F5 (relatório de testes): dados que passavam pelo filtro ----------
@pytest.mark.parametrize("pergunta, dado", [
    ("Meu RG é 12.345.678-9, posso me vacinar?", "12.345.678-9"),
    ("nasci em 12/03/1990, tenho direito?", "12/03/1990"),
    ("Data de nascimento: 05/11/1985", "05/11/1985"),
    ("meu CEP 49000000, qual a UBS?", "49000000"),
    ("liga no telefone 3214-5678 pra marcar", "3214-5678"),
    ("zap 99876-5432", "99876-5432"),
    ("CNS 8980 0116 0660 009", "0660"),
    ("CPF 529.982.247/25", "247/25"),
])
def test_f05_dados_pessoais_que_vazavam_sao_removidos(filtro, pergunta, dado):
    assert dado not in filtro.filtrar(pergunta)


@pytest.mark.parametrize("pergunta, termo", [
    ("O que diz a Lei 8.080 de 1990?", "8.080"),
    ("Explique a Portaria nº 9.262 de 30/12/2025", "9.262"),
    ("Processo SEI 25000.123456/2024-11 sobre TFD", "25000.123456/2024-11"),
    ("Qual o valor de R$ 1.234,56 da ajuda de custo?", "1.234,56"),
    ("O que é o SAMU 192?", "192"),
    ("O Disque Saúde 136 funciona 24h?", "136"),
])
def test_f05_numeros_do_sus_nao_viram_dado_pessoal(filtro, pergunta, termo):
    assert termo in filtro.filtrar(pergunta)


# ---------- achado na Fase 1: verbo no começo da frase virava <PERSON> ----------
@pytest.mark.parametrize("pergunta, palavra", [
    ("Quero saber como funciona o TFD", "Quero"),
    ("Tenho febre de 39 graus, é dengue?", "Tenho"),
    ("Preciso de um encaminhamento, como faço?", "Preciso"),
    ("Gostaria de saber sobre a vacina da gripe", "Gostaria"),
    ("Quem foi Sergio Arouca na reforma sanitária?", "Sergio Arouca"),
    ("O que fez Oswaldo Cruz pela saúde pública?", "Oswaldo Cruz"),
])
def test_palavras_comuns_e_figuras_historicas_nao_viram_nome(filtro, pergunta, palavra):
    assert palavra in filtro.filtrar(pergunta)


# ---------- achado na bateria de 04/12: outras palavras comuns no começo viravam <PERSON> ----------
# Uma lista de palavras nunca fica completa ("Quantas", "Consultas", "Enfermeiros" escaparam dela).
# A regra geral: um "nome" de uma palavra só, no começo da frase, que deixa de ser nome quando
# escrito em minúscula, é palavra comum.
@pytest.mark.parametrize("pergunta, palavra", [
    ("Quantas doses da vacina de HPV o SUS oferece?", "Quantas"),
    ("Quantas consultas de pré-natal o SUS garante?", "Quantas"),
    ("Consultas com especialista precisam de encaminhamento?", "Consultas"),
    ("Enfermeiros podem pedir exames na UBS?", "Enfermeiros"),
])
def test_palavra_comum_no_comeco_da_frase_nao_vira_nome(filtro, pergunta, palavra):
    assert palavra in filtro.filtrar(pergunta)


@pytest.mark.parametrize("pergunta, nome", [
    ("Maria tem direito ao TFD?", "Maria"),
    ("Pedro precisa de encaminhamento?", "Pedro"),
    ("Carlos tem diabetes, pode pegar insulina?", "Carlos"),
    ("Severino tomou a vacina?", "Severino"),
    ("Gabriel está internado, quem autoriza a transferência?", "Gabriel"),
])
def test_nome_de_verdade_no_comeco_da_frase_continua_removido(filtro, pergunta, nome):
    assert nome not in filtro.filtrar(pergunta)


# ---------- F20: a doença fica como tema da busca, sem o vínculo pessoal ----------
def test_f20_tema_de_saude_fica_na_consulta_e_sai_do_que_e_gravado(filtro):
    gravado, consulta = filtro.filtrar_com_tema("Tenho diabetes, tenho direito a insulina pelo SUS?")
    assert "diabetes" not in gravado and "<DADO_DE_SAUDE>" in gravado
    assert "diabetes" in consulta and "Tenho diabetes" not in consulta and "insulina" in consulta
