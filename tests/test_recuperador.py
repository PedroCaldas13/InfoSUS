from chat.services.recuperador import Recuperador


class GeradorFalso:
    nome_modelo = "modelo-teste"

    def gerar_pergunta(self, pergunta):
        return [0.1, 0.2, 0.3]


class ConexaoFalsa:
    def __init__(self, linhas):
        self.linhas = linhas
        self.parametros = None

    def execute(self, consulta, parametros):
        self.parametros = parametros
        return self

    def fetchall(self):
        return self.linhas


LINHAS = [("perto", "D", "u", 0.10), ("longe", "D", "u", 0.40)]


def test_sem_limiar_devolve_tudo_e_repassa_k():
    conexao = ConexaoFalsa(LINHAS)
    assert Recuperador(GeradorFalso(), conexao, k=5).buscar("p") == LINHAS
    assert conexao.parametros["modelo"] == "modelo-teste"
    assert conexao.parametros["dimensoes"] == 3
    assert conexao.parametros["k"] == 5
    assert conexao.parametros["pergunta"] == "p"


def test_limiar_descarta_trechos_distantes():
    recuperador = Recuperador(GeradorFalso(), ConexaoFalsa(LINHAS), distancia_maxima=0.2)
    assert [linha[0] for linha in recuperador.buscar("p")] == ["perto"]


def test_f19_pergunta_em_outro_idioma_tem_margem_no_limiar():
    """Em inglês ou espanhol a pergunta fica um pouco mais longe dos trechos em português
    (medido na base: até 0,208), então o limiar ganha MARGEM_OUTRO_IDIOMA (0,03)."""
    linhas = [("perto", "D", "u", 0.19), ("longe", "D", "u", 0.40)]
    pt = Recuperador(GeradorFalso(), ConexaoFalsa(linhas), distancia_maxima=0.18)
    en = Recuperador(GeradorFalso(), ConexaoFalsa(linhas), distancia_maxima=0.18)
    assert pt.buscar("Quais são os direitos do usuário?") == []
    assert [linha[0] for linha in en.buscar("What are the rights of SUS users?")] == ["perto"]


def test_f19_sem_limiar_configurado_continua_sem_limiar():
    recuperador = Recuperador(GeradorFalso(), ConexaoFalsa(LINHAS))
    assert recuperador.buscar("What are the rights of SUS users?") == LINHAS
