"""Política de idioma (F19): o InfoSUS responde sempre em português, mas aceita perguntas em
inglês e espanhol.

A base é em português e o modelo de embeddings é multilíngue, então a busca funciona nos três
idiomas; só a distância fica um pouco maior (por isso a margem no limiar, em recuperador.py).
A resposta sai em português, com o aviso AVISO_OUTRO_IDIOMA no início.

A detecção é deliberadamente simples: conta palavras funcionais típicas de cada idioma. Na
dúvida (pergunta curta, empate) fica em português, que é o comportamento de sempre.
"""
import re

AVISO_OUTRO_IDIOMA = "Respondo em português."

# Palavras que quase só aparecem num dos três idiomas (artigos, pronomes, interrogativos,
# verbos auxiliares). Palavras comuns a dois deles (de, para, como, que, a, está, me) ficam de fora;
# "do" conta só para o português, onde é bem mais frequente.
_PALAVRAS = {
    "pt": {"o", "os", "é", "são", "do", "da", "dos", "das", "no", "na", "nos", "nas", "um", "uma",
           "não", "eu", "meu", "minha", "você", "onde", "quem", "quais", "qual", "posso", "pelo",
           "pela", "ao", "às", "tem", "tenho", "faço", "sou", "estou", "também", "mais", "mas"},
    "es": {"el", "los", "las", "del", "es", "son", "un", "una", "qué", "cuál", "cuáles", "cómo",
           "dónde", "quién", "usted", "puedo", "hay", "están", "muy", "pero", "también", "en", "la",
           "y", "mi", "sí", "al", "salud", "sirve", "tarjeta"},
    "en": {"the", "what", "is", "are", "how", "does", "who", "which", "where", "can", "i",
           "my", "of", "for", "to", "and", "in", "at", "with", "get", "health", "free", "users",
           "rights", "you", "your", "it", "an", "be", "this"},
}
_MINIMO_DE_PALAVRAS = 2  # abaixo disso não dá para saber; fica em português


def detectar_idioma(texto: str) -> str:
    """"pt", "es" ou "en". Na dúvida, "pt"."""
    if "¿" in texto or "ñ" in texto.lower():
        return "es"
    palavras = re.findall(r"[a-záéíóúâêôãõçñü]+", texto.lower())
    pontos = {idioma: sum(p in lista for p in palavras) for idioma, lista in _PALAVRAS.items()}
    melhor = max(("es", "en"), key=pontos.get)
    if pontos[melhor] >= _MINIMO_DE_PALAVRAS and pontos[melhor] > pontos["pt"]:
        return melhor
    return "pt"


def e_outro_idioma(texto: str) -> bool:
    """Verdadeiro se a pergunta está em inglês ou espanhol."""
    return detectar_idioma(texto) != "pt"
