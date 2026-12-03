"""Orquestra a consulta: busca, prompt, LLM e validação das citações."""
import re

from chat.services.citacoes import agrupar_fontes, e_recusa, numeros_citados, so_citacoes, validar_citacoes
from chat.services.idioma import AVISO_OUTRO_IDIOMA, e_outro_idioma
from chat.services.prompt import montar_prompt
from chat.services.resultado import ResultadoDaConsulta
from core.contratos import BuscadorDeTrechos, ClienteDeLLM, FiltroDeTexto


# Pergunta de seguimento: curta ou apoiada na anterior ("e quem tem direito a ele?", "resuma").
_SEGUIMENTO = re.compile(
    r"^\s*(?:e|mas|entao|então)\b|\b(?:ele|ela|eles|elas|dele|dela|deles|delas|isso|isto|esse|essa|"
    r"esses|essas|disso|nisso|desse|dessa|nesse|nessa|anterior|acima|resum\w*|explique melhor|"
    r"mais detalhes|o mesmo|a mesma)\b",
    re.IGNORECASE,
)


def consulta_de_busca(pergunta: str, historico=None) -> str:
    """Texto usado na BUSCA: numa pergunta de seguimento, junta a pergunta anterior da conversa,
    para "E quem tem direito a ele?" achar os trechos do assunto de antes (F6)."""
    if not historico:
        return pergunta
    if _SEGUIMENTO.search(pergunta) or len(pergunta.split()) <= 4:
        return f"{historico[-1][0]} {pergunta}"
    return pergunta


class OrquestradorDeChat:
    """Coordena a consulta: busca, prompt, LLM e validação das citações.

    O resultado traz `fora_escopo=True` quando nenhuma resposta fundamentada
    pôde ser dada (RF004, RN01) e, nesse caso, nunca traz fontes.
    """

    def __init__(self, filtro: FiltroDeTexto, recuperador: BuscadorDeTrechos, cliente: ClienteDeLLM):
        """Recebe o filtro de anonimização, o buscador de trechos e o cliente do LLM."""
        self.filtro = filtro
        self.recuperador = recuperador
        self.cliente = cliente

    def responder(self, pergunta: str) -> ResultadoDaConsulta:
        """Filtra a pergunta (LGPD) e responde. Pergunta vazia levanta ValueError."""
        pergunta = pergunta.strip()
        if not pergunta:
            raise ValueError("Digite uma pergunta.")

        return self.responder_filtrada(self.filtro.filtrar(pergunta))

    def responder_filtrada(self, pergunta_filtrada: str, historico=None) -> ResultadoDaConsulta:
        """Responde uma pergunta que já passou pelo filtro de anonimização. historico: pares
        (pergunta, resposta) anteriores da conversa, já anonimizados (F6)."""
        trechos = self.recuperador.buscar(consulta_de_busca(pergunta_filtrada, historico))

        if not trechos:
            return ResultadoDaConsulta.recusa()

        mensagens = montar_prompt(pergunta_filtrada, trechos, historico)
        resposta_bruta = self.cliente.gerar_resposta(mensagens)
        resposta, removidas = validar_citacoes(resposta_bruta, len(trechos))
        citados = numeros_citados(resposta)

        # Sem citação válida a resposta não tem fonte (RN04) e, sem fonte, não
        # há como mostrá-la como informação oficial (RN01): vira recusa.
        # Resposta que é só "[1], [2], [3]" também não informa nada (F17).
        if e_recusa(resposta_bruta) or not citados or so_citacoes(resposta):
            return ResultadoDaConsulta.recusa(resposta_bruta, removidas)

        if e_outro_idioma(pergunta_filtrada):  # F19: aceita inglês e espanhol, responde em português
            resposta = f"{AVISO_OUTRO_IDIOMA}\n\n{resposta}"

        return ResultadoDaConsulta(
            resposta=resposta,
            fontes=agrupar_fontes(trechos, citados),
            fora_escopo=False,
            resposta_bruta=resposta_bruta,
            citacoes_removidas=removidas,
        )
