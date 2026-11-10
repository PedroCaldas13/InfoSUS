#!/usr/bin/env python3
"""
PII Obfuscation Application using Docling and Microsoft Presidio
"""
import json
import os
from pathlib import Path
from typing import List, Dict, Any

import ocrmypdf

# Force CPU usage to avoid MPS float64 compatibility issues on Apple Silicon
os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["PYTORCH_MPS_HIGH_WATERMARK_RATIO"] = "0.0"

# Import torch and force CPU device
import torch

torch.set_default_device('cpu')
if torch.backends.mps.is_available():
    torch.backends.mps.is_built = lambda: False

from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider  # [MUDANÇA] para suportar "pt"
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

from dotenv import load_dotenv

# [MUDANÇA] Só o que realmente não deveria estar nos documentos.
# Sem essa lista, o Presidio detecta TUDO (PERSON, LOCATION...) e troca por <REDACTED>.
# Adicionar "CPF" e "CNS" aqui quando os reconhecedores personalizados existirem.
ENTIDADES =  ["PHONE_NUMBER"] #RETIREI O EMAIL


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
        self.anonymizer = AnonymizerEngine()

    def analyze_text(self, text: str, language: str = "pt") -> List[Dict[str, Any]]:
        """
        Analyze text for PII entities

        Args:
            text: Text to analyze
            language: Language code (default: "pt")

        Returns:
            List of detected PII entities
        """
        results = self.analyzer.analyze(text=text, language=language, entities=ENTIDADES)  # [MUDANÇA] entities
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
        analyzer_results = self.analyzer.analyze(text=text, language=language, entities=ENTIDADES)  # [MUDANÇA] entities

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
                "CPF" : OperatorConfig("replace", {'new_value':"<CPF>"}),
                "CNS": OperatorConfig("replace", {'new_value': "<CNS>"}),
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


# MUDANÇA Criação do conversor saiu de dentro do process_document (era recriado a cada PDF).
def criar_converter() -> DocumentConverter:
    """Initialize Docling converter with PDF pipeline options (chamar UMA vez)"""
    # CPU usage is forced via environment variables to avoid MPS float64 issues
    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = False  #aplica ocr, RETIREI POR ENQUANTO
    pipeline_options.do_table_structure = True

    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    )


def process_document(
        file_path: Path,                          # [MUDANÇA] Path, e não str
        obfuscator: PresidioPIIObfuscator,        # [MUDANÇA] recebido pronto
        converter: DocumentConverter,             # [MUDANÇA] recebido pronto
        anonymization_method: str = "replace",
) -> tuple[str, List[Dict[str, Any]]]:            # [MUDANÇA] não devolve mais output_path
    """
    Process a document to detect and obfuscate PII.
    NÃO grava nada em disco: quem salva é o main.

    Args:
        file_path: Path to input document
        obfuscator: Presidio wrapper, already created
        converter: Docling converter, already created
        anonymization_method: Method for anonymization

    Returns:
        Tuple of (obfuscated_text, detected_entities)
    """
    # Convert document
    result = converter.convert(file_path)
    doc = result.document

    # Process document content
    obfuscated_parts = []
    all_entities = []

    # Process text elements
    for element in doc.texts:
        text = element.text
        if text.strip():
            obfuscated_text, entities = obfuscator.obfuscate_text(
                text,
                method=anonymization_method
            )
            obfuscated_parts.append(obfuscated_text)
            all_entities.extend(entities)

    # Process tables
    for table in doc.tables:
        table_text = table.export_to_markdown(doc=doc)  # [MUDANÇA] str(table) gerava a representação do objeto, não a tabela
        if table_text.strip():
            obfuscated_text, entities = obfuscator.obfuscate_text(
                table_text,
                method=anonymization_method
            )
            obfuscated_parts.append(f"\n[TABLE]\n{obfuscated_text}\n")
            all_entities.extend(entities)

    # Combine obfuscated content
    final_text = "\n\n".join(obfuscated_parts)

    # [MUDANÇA] Bloco que criava pasta, timestamp e gravava .txt com cabeçalho foi removido.
    return final_text, all_entities


def main():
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
    i=0
    for arquivo in PASTA_MANIFESTOS.glob("*.json"):  #busca so arquivos com o .json
        caminho_pdf_processado = PASTA_PDF_PROCESSADOS / f"portaria_processada_{id(i)}.pdf"
        i+=1
        if arquivo.is_file(): #nao e necessario comparar o sufixo json aqui porque o glob ja filtrou por ele
            print("Lendo arquivo: ", arquivo)
            dados = json.loads(arquivo.read_text(encoding="utf-8")) #leio como texto e transformo em dicionario python
            path_pdf = dados['path']
            caminho = PASTA_PROJETO / path_pdf

            arquivo_saida = ARQUIVO_MD / f"{dados['id']}.md"  # ou pode ser com o suffixo
            if arquivo_saida.exists():  # se o arquivo md ja existir eu pulo
                print(f"arquivo md ja existe: {dados['id']}")
                continue

            if not caminho.is_file(): #pdf existe?
                print(f"arquivo pdf nao encontrado: {dados['id']}")
                continue #pula pro proximo, erro nao derruba

            #MUDANÇA passa o PDF validado + objetos prontos; erro em um PDF não derruba o lote
            try:
                # vou rodar o OCR aqui para nao precisar rodar dentro da funcao, aqui ele deve ler do main
                ocrmypdf.ocr(
                    caminho,  # vai vir da lista de pdf, input
                    caminho_pdf_processado,
                    language=["por"],
                    skip_text=True  # ele pula oq nao for imagem
                )

                texto, entidades = process_document(caminho_pdf_processado, obfuscator, converter, "replace")
            except Exception as erro:
                print(f"erro ao processar {dados['id']}: {erro}")
                continue

            arquivo_saida.write_text(texto, encoding="utf-8")  # [MUDANÇA] o main é quem salva
            print(f"md salvo: {dados['id']} ({len(entidades)} dado(s) anonimizado(s))")


if __name__ == "__main__":
    main()

