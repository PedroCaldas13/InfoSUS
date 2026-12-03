"""Orquestra a consulta: busca, prompt, LLM e validação das citações."""
from chat.services.citacoes import agrupar_fontes, e_recusa, numeros_citados, validar_citacoes
from chat.services.prompt import montar_prompt
from chat.services.resultado import ResultadoDaConsulta
from core.contratos import BuscadorDeTrechos, ClienteDeLLM, FiltroDeTexto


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

    def responder_filtrada(self, pergunta_filtrada: str) -> ResultadoDaConsulta:
        """Responde uma pergunta que já passou pelo filtro de anonimização."""
        trechos = self.recuperador.buscar(pergunta_filtrada)

        if not trechos:
            return ResultadoDaConsulta.recusa()

        mensagens = montar_prompt(pergunta_filtrada, trechos)
        resposta_bruta = self.cliente.gerar_resposta(mensagens)
        resposta, removidas = validar_citacoes(resposta_bruta, len(trechos))
        citados = numeros_citados(resposta)

        # Sem citação válida a resposta não tem fonte (RN04) e, sem fonte, não
        # há como mostrá-la como informação oficial (RN01): vira recusa.
        if e_recusa(resposta_bruta) or not citados:
            return ResultadoDaConsulta.recusa(resposta_bruta, removidas)

        return ResultadoDaConsulta(
            resposta=resposta,
            fontes=agrupar_fontes(trechos, citados),
            fora_escopo=False,
            resposta_bruta=resposta_bruta,
            citacoes_removidas=removidas,
        )
