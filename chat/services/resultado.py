"""Tipos do resultado de uma consulta: o que o orquestrador devolve às views e scripts."""
from dataclasses import dataclass, field

RESPOSTA_SEM_INFORMACAO = "Não encontrei informação suficiente nos documentos consultados."


@dataclass(frozen=True)
class FonteCitada:
    """Um documento citado e os números dos trechos dele usados na resposta."""
    titulo: str
    url: str
    trechos: list[int]

    def registro(self) -> dict:
        """Formato gravado no histórico e enviado ao front-end."""
        return {"titulo": self.titulo, "url": self.url, "numeros": self.trechos}


@dataclass(frozen=True)
class ResultadoDaConsulta:
    """`fora_escopo` é True quando nenhuma resposta fundamentada pôde ser dada
    (RF004, RN01); nesse caso não há fontes e `resposta` é a recusa padrão."""
    resposta: str
    fontes: list[FonteCitada] = field(default_factory=list)
    fora_escopo: bool = False
    resposta_bruta: str = ""      # o que o modelo escreveu, antes de validar citações
    citacoes_removidas: int = 0

    @classmethod
    def recusa(cls, resposta_bruta: str = "", citacoes_removidas: int = 0) -> "ResultadoDaConsulta":
        """Resultado de recusa padrão: sem resposta fundamentada e sem fontes."""
        return cls(RESPOSTA_SEM_INFORMACAO, [], True, resposta_bruta, citacoes_removidas)
