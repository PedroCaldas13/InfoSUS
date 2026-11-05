from docling.document_converter import DocumentConverter
from pathlib import Path
import ocrmypdf
import os

#Vou fazer o seguinte aqui, como muitas portarias contem imagens(sejam assinaturas,etc) utilizarei o metodo
#OCR para ler essas imagens e transformar em texto vetorial, assim consigo aplicar o docling que vai transformar tudo em markdown o que na geracao dos embeddings vai ser melhor
#sempre antes de aplicar o docling faca isso no terminal:
# ocrmypdf -l por --skip-text "caminho do arquivo pdf" "caminho a ser gerado
# l por garante a acentuacao e vocabulario corretos do portugues e o --skip-text pula nao imagens
#exemplo: ocrmypdf -l por --skip-text "/Users/pedrocaldas/Downloads/Portaria de Consolidação nº 3 – 2017 – Ministério da Saúde – Diretrizes para Organização da Rede de Atenção à Saúde do SUS.pdf" "/Users/pedrocaldas/Downloads/portaria_processada.pdf"



# 1. Ancorar caminhos relativos ao diretório do script atual (BDvetorial)
DIRETORIO_ATUAL = Path(__file__).resolve().parent #le e descoibri o path em que extrair ttexto esta rodando
PASTA_PROJETO = DIRETORIO_ATUAL.parent  # Raiz do repositório InfoSUS
#resolve descobri a localizacao exata, o parent devolve o diretorio pai

#definir pastas internas do repositorio para salvar dados
PASTA_PDF_PROCESSADOS = PASTA_PROJETO / "dados" / "pdf_processados"
PASTA_MARKDOWN = PASTA_PROJETO / "dados" / "markdown_extraidos"

# Criar as pastas dentro do repositório se ainda não existirem
PASTA_PDF_PROCESSADOS.mkdir(parents=True, exist_ok=True)
PASTA_MARKDOWN.mkdir(parents=True, exist_ok=True)

# 3. Ler a lista de PDFs a partir do arquivo no próprio repositório
ARQUIVO_PDFS_TXT = DIRETORIO_ATUAL / "Pdfs.txt"

#ler o arquivo de pdfs e colocar em um vetor
vetor = []

with open("Pdfs.txt", "r", encoding="utf-8") as file:
    for linha in file:
        caminho = linha.strip().strip('"') #lembre ele vai vir com aspas duplas
        if caminho:
            vetor.append(caminho)

converter = DocumentConverter()

#pasta onde os markdowns sao extraidos
pasta_markdown = "/Users/pedrocaldas/Downloads/markdown_Extraido"
os.makedirs(pasta_markdown, exist_ok=True) #cria o diretorio


#processo os arquivos
for i, caminho_pdf_original in enumerate(vetor): #faz a contagem automatica , e o caminho_pdf_original ja pega o elemento do vetor

    caminho_pdf_processado = PASTA_PDF_PROCESSADOS / f"portaria_processada_{i}.pdf"  # o i vai ser o indice
    caminho_md_saida = PASTA_MARKDOWN / f"portaria_{i}.md"

    # CHECAGEM 1: Se o Markdown final já existe
    if caminho_md_saida.exists():
        print(f"[{i + 1}/{len(vetor)}] Markdown já existe em disco. Pulando: {caminho_md_saida}")
        continue

    #se nao existe roda
    if  not caminho_pdf_processado.exists():
        try:
            ocrmypdf.ocr(
                caminho_pdf_original,  # vai vir da lista de pdf, input
                caminho_pdf_processado,
                language=["por"],
                skip_text=True  # ele pula oq nao for imagem
                )
        except Exception as e:
            print(f"Erro ao executar OCR no arquivo {caminho_pdf_original}: {e}")
            continue
    else:
        print(f"[{i + 1}/{len(vetor)}] PDF intermediário com OCR já encontrado em cache.")



    result = converter.convert(str(caminho_pdf_processado))
    resultadofinal = result.document.export_to_markdown()  # seria o texto em markdown

    #salvar resultadofinal no arquivo
    with open(caminho_md_saida, "w", encoding="utf-8") as file_out:
        file_out.write(resultadofinal)

    print(f"[{i + 1}/{len(vetor)}] Sucesso ao gerar {caminho_md_saida}")






