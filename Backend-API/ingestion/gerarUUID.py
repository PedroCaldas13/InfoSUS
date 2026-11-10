import json
import os
import uuid
from pathlib import Path


#ainda nao detecta ids duplicados
def adicionar_uuid_nos_jsons(diretorio_pasta):
  # Lista todos os arquivos da pasta que terminam com .json
  arquivos = [
      f for f in os.listdir(diretorio_pasta) if f.lower().endswith(".json")
  ]

  contador_atualizados = 0

  for nome_arquivo in arquivos:
    caminho_completo = os.path.join(diretorio_pasta, nome_arquivo)

    try:
      # 1. Ler o conteúdo do arquivo JSON
      with open(caminho_completo, "r", encoding="utf-8") as arquivo:
        dados = json.load(arquivo)

      # 2. Verificar se o ID precisa ser gerado
      # Atualiza se a chave 'id' não existir, se estiver vazia ("") ou nula (None)
      if "id" not in dados or not dados["id"]:
        dados["id"] = str(uuid.uuid4())

        # 3. Salvar as alterações de volta no arquivo
        with open(caminho_completo, "w", encoding="utf-8") as arquivo:
          json.dump(dados, arquivo, indent=2, ensure_ascii=False)

        print(f" UUID adicionado ao arquivo: {nome_arquivo}")
        contador_atualizados += 1
      else:
        # Se o ID já existir e tiver conteúdo, ele ignora o arquivo
        print(f"Ignorado (já possui ID): {nome_arquivo}")

    except Exception as e:
      print(f" Erro ao processar o arquivo {nome_arquivo}: {e}")

  print("\nOs arquivos que já passaram não foram alterados.")
  print(f"Total de arquivos atualizados nesta rodada: {contador_atualizados}")


def main():
    DIRETORIO_ATUAL = Path(__file__).resolve().parent  # le e descoibri o path em que extrair ttexto esta rodando, se utilizar parents ele vai pra raiz(pula todas)
    PASTA_PROJETO = DIRETORIO_ATUAL.parent.parent  # Raiz do repositório InfoSUS

    caminho_da_sua_pasta = PASTA_PROJETO / "dados" / "manifestos"

        # Executa o gerador
    adicionar_uuid_nos_jsons(caminho_da_sua_pasta)

if __name__ == "__main__":
    main()