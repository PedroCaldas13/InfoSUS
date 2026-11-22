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
