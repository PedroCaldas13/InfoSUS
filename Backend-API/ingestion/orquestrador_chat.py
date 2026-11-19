from montador_prompt import montar_prompt
from recuperador import recuperar_documento


class OrquestradorDeChat:
    def __init__(self, filtro, gerador, cliente):
        self.filtro = filtro
        self.gerador = gerador
        self.cliente = cliente

    def responder(self, pergunta: str) -> dict:
        pergunta = pergunta.strip()
        if not pergunta:
            raise ValueError("Digite uma pergunta.")

        pergunta_filtrada = self.filtro.filtrar(pergunta)
        trechos = recuperar_documento(pergunta_filtrada, self.gerador)

        if not trechos:
            return {
                "resposta": "Não encontrei informação suficiente nos documentos consultados.",
                "fontes": [],
            }

        mensagens = montar_prompt(pergunta_filtrada, trechos)
        resposta = self.cliente.gerar_resposta(mensagens)

        fontes = [
            {"numero": numero, "titulo": titulo, "url": url}
            for numero, (_, titulo, url, _) in enumerate(trechos, start=1)
        ]

        return {"resposta": resposta, "fontes": fontes}
