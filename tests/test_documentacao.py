"""RNF003: todo módulo, classe e função do código da aplicação tem docstring."""
import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
IGNORAR = {"tests", "migrations", ".venv", "venv", "__pycache__", "dados", "medicoes", "node_modules"}


def _arquivos():
    for caminho in sorted(RAIZ.rglob("*.py")):
        partes = set(caminho.relative_to(RAIZ).parts)
        if partes & IGNORAR or caminho.name in {"manage.py", "__init__.py"}:
            continue
        yield caminho


def _sem_docstring(caminho):
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    nome = caminho.relative_to(RAIZ).as_posix()
    if not ast.get_docstring(arvore):
        yield f"{nome}: módulo"
    for no in ast.walk(arvore):
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not ast.get_docstring(no):
                yield f"{nome}:{no.lineno}: {no.name}"


def test_todo_modulo_classe_e_funcao_tem_docstring():
    faltando = [item for caminho in _arquivos() for item in _sem_docstring(caminho)]
    assert not faltando, "Sem docstring:\n" + "\n".join(faltando)


def test_verificacao_enxerga_o_codigo_da_aplicacao():
    """Garante que o teste acima não passa por não encontrar arquivos."""
    nomes = {c.relative_to(RAIZ).as_posix() for c in _arquivos()}
    assert {"chat/services/consulta.py", "accounts/views.py", "core/urls.py"} <= nomes
    assert not any(n.startswith("tests/") for n in nomes)


def test_verificacao_detecta_falta_de_docstring(tmp_path):
    arquivo = tmp_path / "exemplo.py"
    arquivo.write_text("def f():\n    return 1\n", encoding="utf-8")
    antigo = globals()["RAIZ"]
    globals()["RAIZ"] = tmp_path
    try:
        assert len(list(_sem_docstring(arquivo))) == 2  # módulo e função
    finally:
        globals()["RAIZ"] = antigo
