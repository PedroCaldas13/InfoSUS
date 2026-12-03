"""Formato e validação dos dados que chegam nas rotas do chat."""
from rest_framework import serializers

MOTIVOS_FEEDBACK = ["nao_respondeu", "incorreta", "dificil", "outro"]  # PT06


class Pergunta(serializers.Serializer):
    """Pergunta do cidadão (até 500 caracteres, o mesmo limite do campo do site, F18) e,
    opcionalmente, a conversa que ela continua."""
    pergunta = serializers.CharField(max_length=500)
    conversa_id = serializers.UUIDField(required=False, allow_null=True)


class Avaliacao(serializers.Serializer):
    """Avaliação de utilidade de uma resposta, com motivo (obrigatório se negativa) e comentário opcional."""
    resposta_id = serializers.IntegerField(min_value=1)
    util = serializers.BooleanField()
    motivo = serializers.ChoiceField(choices=MOTIVOS_FEEDBACK, allow_blank=True, allow_null=True, required=False)
    comentario = serializers.CharField(max_length=2000, allow_blank=True, required=False)

    def validate(self, dados):
        """Avaliação negativa exige o motivo (RF007, PT06)."""
        if not dados["util"] and not dados.get("motivo"):
            raise serializers.ValidationError({"motivo": ["Informe o motivo da avaliação negativa."]})
        return dados


class AlteracaoConversa(serializers.Serializer):
    """Mudança feita pelo menu da conversa: fixar/desafixar e/ou renomear."""
    fixada = serializers.BooleanField(required=False)
    titulo = serializers.CharField(max_length=100, required=False, trim_whitespace=True)

    def validate_titulo(self, valor):
        """Título é texto simples: sem < e > (relatório F23)."""
        if "<" in valor or ">" in valor:
            raise serializers.ValidationError("O nome não pode ter os sinais < e >.")
        return valor

    def validate(self, dados):
        """Exige ao menos um dos dois campos."""
        if not dados:
            raise serializers.ValidationError("Informe fixada ou titulo.")
        return dados
