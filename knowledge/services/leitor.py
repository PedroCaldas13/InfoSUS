#!/usr/bin/env python3
"""
PII Obfuscation Application using Docling and Microsoft Presidio
"""
if __package__ in (None, ""):  # executado como arquivo (python knowledge/services/leitor.py)
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))

import json
import os
from pathlib import Path
from typing import Any, Dict, List

from dotenv import load_dotenv
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

from core.reconhecedores_br import reconhecedores_cpf_cns, telefone_plausivel

# Só o que realmente não deveria estar nos documentos públicos (evita mascarar
# nomes de autoridades/órgãos como <REDACTED>). CPF e CNS usam core/reconhecedores_br.py
# com dígito verificador: número de processo ou telefone com o mesmo formato fica no texto.
ENTIDADES = ["PHONE_NUMBER", "BR_CPF", "BR_CNS"]


def _forcar_cpu_torch() -> None:
    """Evita falhas de float64 em MPS (Apple Silicon) ao carregar o Docling."""
    os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    os.environ["PYTORCH_MPS_HIGH_WATERMARK_RATIO"] = "0.0"
    import torch

    torch.set_default_device("cpu")
    if torch.backends.mps.is_available():
        torch.backends.mps.is_built = lambda: False


class PresidioPIIObfuscator:
    """Handles PII detection and obfuscation using Microsoft Presidio"""

    def __init__(self):
        """Initialize Presidio Analyzer and Anonymizer engines"""
        # MUDANÇA AnalyzerEngine() puro só aceita "en"; com language="pt" ele dá erro.
        # Requer: python -m spacy download pt_core_news_sm
        provider = NlpEngineProvider(nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "pt", "model_name": "pt_core_news_sm"}],
        })
        self.analyzer = AnalyzerEngine(nlp_engine=provider.create_engine(), supported_languages=["pt"])
        for reconhecedor in reconhecedores_cpf_cns(validar=True):
            self.analyzer.registry.add_recognizer(reconhecedor)
        self.anonymizer = AnonymizerEngine()

    def _analisar(self, text: str, language: str = "pt"):
        """Roda o Presidio e descarta "telefones" que são CPF ou número de processo (F12)."""
        resultados = self.analyzer.analyze(text=text, language=language, entities=ENTIDADES)
        return [r for r in resultados
                if r.entity_type != "PHONE_NUMBER" or telefone_plausivel(text[r.start:r.end])]

    def analyze_text(self, text: str, language: str = "pt") -> List[Dict[str, Any]]:
        """
        Analyze text for PII entities

        Args:
            text: Text to analyze
            language: Language code (default: "pt")

        Returns:
            List of detected PII entities
        """
        results = self._analisar(text, language)
        return [
            {
                "entity_type": result.entity_type,
                "start": result.start,
                "end": result.end,
                "score": result.score,
                "text": text[result.start:result.end]
            }
            for result in results
        ]

    def obfuscate_text(
            self,
            text: str,
            method: str = "replace",
            language: str = "pt"
    ) -> tuple[str, List[Dict[str, Any]]]:
        """
        Obfuscate PII in text

        Args:
            text: Text to obfuscate
            method: Obfuscation method (replace, mask, hash, redact, encrypt)
            language: Language code (default: "pt")

        Returns:
            Tuple of (obfuscated_text, detected_entities)
        """
        # Analyze text for PII
        analyzer_results = self._analisar(text, language)

        # Get operator configuration based on method
        operators = self._get_operator_config(method)

        # Anonymize the text
        anonymized_result = self.anonymizer.anonymize(
            text=text,
            analyzer_results=analyzer_results,
            operators=operators
        )

        # Extract entity information
        entities = [
            {
                "entity_type": result.entity_type,
                "start": result.start,
                "end": result.end,
                "score": result.score,
                "original_text": text[result.start:result.end]
            }
            for result in analyzer_results
        ]

        return anonymized_result.text, entities

    def _get_operator_config(self, method: str) -> Dict[str, OperatorConfig]:
        """
        Get operator configuration for anonymization method

        Args:
            method: Obfuscation method

        Returns:
            Dictionary of operator configurations
        """

        if method == "replace":
            return {
                "DEFAULT": OperatorConfig("replace", {"new_value": "<REDACTED>"}),
                "EMAIL_ADDRESS": OperatorConfig("replace", {"new_value": "<EMAIL>"}),
                "PHONE_NUMBER": OperatorConfig("replace", {"new_value": "<PHONE>"}),
                "BR_CPF": OperatorConfig("replace", {"new_value": "<CPF>"}),
                "BR_CNS": OperatorConfig("replace", {"new_value": "<CNS>"}),
            }
        elif method == "mask":
            return {
                "DEFAULT": OperatorConfig("mask", {
                    "masking_char": "*",
                    "chars_to_mask": 100,
                    "from_end": False
                })
            }
        elif method == "hash":
            return {
                "DEFAULT": OperatorConfig("hash", {"hash_type": "sha256"})
            }
        elif method == "redact":
            return {
                "DEFAULT": OperatorConfig("redact", {})
            }
        elif method == "encrypt":
            return {
                "DEFAULT": OperatorConfig("encrypt", {"key": os.environ["CHAVE_CRIPTOGRAFIA"]})
            }
        else:
            return {
                "DEFAULT": OperatorConfig("replace", {"new_value": "<REDACTED>"})
            }


def criar_converter(fazer_ocr: bool = False):
    """Inicializa o conversor Docling (DT04: do_ocr=False por padrão, pois o
    preparar_pdf já aplica OCR único via ocrmypdf apenas nas páginas sem texto)."""
    _forcar_cpu_torch()
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = fazer_ocr
    pipeline_options.do_table_structure = True

    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    )


# Pré-processamento por formato: cada um recebe o original e devolve o arquivo
# que o Docling deve converter. Novo formato = nova função + nova entrada no mapa.
def preparar_pdf(caminho: Path, pasta_processados: Path, doc_id: str) -> Path:
    """PDF: OCR só nas páginas sem texto (skip_text), com cache pelo id."""
    import ocrmypdf

    destino = pasta_processados / f"{doc_id}.pdf"
    if not destino.exists():
        ocrmypdf.ocr(caminho, destino, language=["por"], skip_text=True)
    return destino


def preparar_html(caminho: Path, pasta_processados: Path, doc_id: str) -> Path:
    """HTML: já é texto digital, vai direto para o Docling."""
    return caminho


PREPARADORES = {
    ".pdf": preparar_pdf,
    ".html": preparar_html,
    ".htm": preparar_html,
}


def process_document(
        file_path: Path,
        obfuscator: PresidioPIIObfuscator,
        converter: Any,
        anonymization_method: str = "replace",
) -> tuple[str, List[Dict[str, Any]]]:
    """
    PDF -> Markdown completo (Docling) -> anonimizado (Presidio).
    NÃO grava nada em disco: quem salva é o main.
    """
    # 1. Converte o PDF já processado pelo ocrmypdf
    doc = converter.convert(file_path).document

    # 2. Exporta o documento INTEIRO: o Docling monta títulos, listas e
    #    tabelas na ordem em que aparecem na página
    markdown = doc.export_to_markdown(image_placeholder="")

    # 3. Anonimiza o texto pronto, numa chamada só
    texto_anonimizado, entidades = obfuscator.obfuscate_text(
        markdown,
        method=anonymization_method,
    )

    return texto_anonimizado, entidades


def main():
    """Converte os documentos listados em dados/manifestos para Markdown anonimizado em
    dados/markdowns_extraidos, pulando os que já existem.
    """
    DIRETORIO_ATUAL = Path(__file__).resolve().parent  # le e descoibri o path em que extrair ttexto esta rodando, se utilizar parents ele vai pra raiz(pula todas)
    PASTA_PROJETO = DIRETORIO_ATUAL.parent.parent  # Raiz do repositório InfoSUS

    PASTA_MANIFESTOS = PASTA_PROJETO / "dados" / "manifestos"
    ARQUIVO_MD = PASTA_PROJETO / "dados" / "markdowns_extraidos"
    PASTA_PDF_PROCESSADOS = PASTA_PROJETO / "dados" / "pdf_processados"
    PASTA_PDF_PROCESSADOS.mkdir(parents=True, exist_ok=True)




    # MUDANÇA lógica invertida: falha cedo, sem else pendurado
    if not PASTA_MANIFESTOS.exists(): #verifico se existe
        raise FileNotFoundError("pasta manifestos nao existe.")
    ARQUIVO_MD.mkdir(parents=True, exist_ok=True)

    # MUDANÇA objetos caros criados UMA vez, antes do for
    obfuscator = PresidioPIIObfuscator()
    converter = criar_converter()

    #env
    load_dotenv()

    for arquivo in PASTA_MANIFESTOS.glob("*.json"):
        if arquivo.is_file():
            print("Lendo arquivo: ", arquivo)
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
            caminho = PASTA_PROJETO / dados["path"]

            arquivo_saida = ARQUIVO_MD / f"{dados['id']}.md"

            if arquivo_saida.exists():
                print(f"arquivo md ja existe: {dados['id']}")
                continue
            if not caminho.is_file():
                print(f"arquivo original nao encontrado: {dados['id']}")
                continue

            # escolhe o pré-processamento pela extensão do arquivo
            preparar = PREPARADORES.get(caminho.suffix.lower())
            if preparar is None:
                print(f"formato nao suportado ({caminho.suffix}): {dados['id']}")
                continue

            try:
                caminho_convertivel = preparar(caminho, PASTA_PDF_PROCESSADOS, dados["id"])
                texto, entidades = process_document(caminho_convertivel, obfuscator, converter, "replace")
            except Exception as erro:
                print(f"erro ao processar {dados['id']}: {erro}")
                continue


            arquivo_saida.write_text(texto, encoding="utf-8")  # [MUDANÇA] o main é quem salva
            print(f"md salvo: {dados['id']} ({len(entidades)} dado(s) anonimizado(s))")


if __name__ == "__main__":
    main()