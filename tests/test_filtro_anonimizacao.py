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
