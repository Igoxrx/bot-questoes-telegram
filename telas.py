"""Transforma a resposta do bot em telas PNG 256x402 para a Galaxy Fit3.

Caminho: texto da resposta -> para_tex() -> arquivo .tex -> render.py -> PNGs
-> pasta sincronizada (SYNC_DIR), com data e hora no nome de cada arquivo.
"""

import asyncio
import os
import re
import shutil
import sys
import tempfile
import time

PASTA = os.path.dirname(os.path.abspath(__file__))
MODELO = os.path.join(PASTA, "telas.tex")   # de onde vem o preâmbulo (cores, fonte, \Q, \R)
RENDER = os.path.join(PASTA, "render.py")

# No KaTeX, \R, \N, \Z e \Q são os conjuntos numéricos. No telas.tex, \R e \Q
# são os nossos comandos de tela, então dentro das fórmulas trocamos pelo nome
# completo. O (?![a-zA-Z]) evita mexer em \Rightarrow, \Re etc.
CONJUNTOS = re.compile(r"\\([RNZQC])(?![a-zA-Z])")

# Fora das fórmulas, estes caracteres têm significado especial no LaTeX
ESPECIAIS = {"\\": r"\textbackslash{}", "%": r"\%", "&": r"\&", "#": r"\#",
             "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
             "^": r"\textasciicircum{}"}

TITULO = re.compile(r"^\s*(Questão \d+)\s*[:.]?\s*$", re.IGNORECASE)
RESPOSTA = re.compile(r"^\s*Resposta final\b", re.IGNORECASE)


def escapar_linha(linha: str) -> str:
    """Escapa o texto e conserta as fórmulas de uma linha.

    Ao cortar a linha nos cifrões, os pedaços de índice par ficam fora das
    fórmulas e os de índice ímpar ficam dentro: "a $x$ b" -> ["a ", "x", " b"].
    """
    pedacos = linha.split("$")
    if len(pedacos) % 2 == 0:  # número ímpar de $: a fórmula não fechou
        pedacos[-2] += pedacos.pop()  # junta o resto como texto
    for i, p in enumerate(pedacos):
        if i % 2 == 0:
            pedacos[i] = "".join(ESPECIAIS.get(c, c) for c in p)
        else:
            pedacos[i] = CONJUNTOS.sub(r"\\mathbb{\1}", p)
    return "$".join(pedacos)


def para_tex(resposta: str) -> str:
    """Converte a resposta do bot no corpo do telas.tex.

    "Questão N"      -> \\Q{Questão N}  (abre uma tela nova)
    "Resposta final" -> \\R{...}        (linha verde)
    o resto          -> passos, separados por \\\\ (quebra de linha)
    """
    saida = []
    passos = []  # passos da tela atual, ainda não escritos

    def fechar_passos():
        # O \\ vai só entre os passos, não depois do último: um \\ seguido de
        # \R ou \Q deixaria uma linha vazia.
        if passos:
            saida.append("\\\\\n".join(passos))
            passos.clear()

    for linha in resposta.splitlines():
        if not linha.strip():
            continue
        titulo = TITULO.match(linha)
        if titulo:
            fechar_passos()
            saida.append(f"\\Q{{{titulo.group(1)}}}")
        elif RESPOSTA.match(linha):
            fechar_passos()
            saida.append(f"\\R{{{escapar_linha(linha.strip())}}}")
        else:
            if not saida:  # resposta sem "Questão N" ainda precisa de um título
                saida.append("\\Q{Questão}")
            passos.append(escapar_linha(linha.strip()))
    fechar_passos()
    return "\n".join(saida)


def montar_documento(corpo: str) -> str:
    """Pega o preâmbulo do telas.tex (até a linha da fonte) e põe o corpo novo."""
    with open(MODELO, encoding="utf-8") as f:
        modelo = f.read()
    fim_preambulo = modelo.index("\\selectfont")
    fim_preambulo = modelo.index("\n", fim_preambulo) + 1
    return modelo[:fim_preambulo] + corpo + "\n\\end{document}\n"


async def gerar_telas(resposta: str, destino: str, timeout: int = 90) -> list[str]:
    """Gera as telas da resposta e copia para `destino`. Retorna os caminhos."""
    with tempfile.TemporaryDirectory() as tmp:
        tex = os.path.join(tmp, "telas.tex")
        with open(tex, "w", encoding="utf-8") as f:
            f.write(montar_documento(para_tex(resposta)))

        # Roda o render.py com o mesmo Python do bot (o da .venv, que tem o Pillow)
        proc = await asyncio.create_subprocess_exec(
            sys.executable, RENDER, tex, os.path.join(tmp, "png"),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, erro = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            raise RuntimeError("render.py demorou demais")
        if proc.returncode != 0:
            raise RuntimeError(f"render.py falhou: {erro.decode(errors='replace')[-300:]}")

        # O render.py apaga os tela_*.png antigos da pasta dele. Por isso ele
        # gera numa pasta temporária e aqui copiamos com data e hora no nome:
        # nada é sobrescrito e a ordem alfabética é a ordem de chegada.
        os.makedirs(destino, exist_ok=True)
        carimbo = time.strftime("%Y%m%d-%H%M%S")
        copiados = []
        for nome in sorted(os.listdir(os.path.join(tmp, "png"))):
            novo = os.path.join(destino, f"{carimbo}_{nome}")
            shutil.copy(os.path.join(tmp, "png", nome), novo)
            copiados.append(novo)
        return copiados


if __name__ == "__main__":
    # Teste sem o bot: python telas.py pasta_de_saida
    exemplo = (
        "Questão 1\n"
        "1. Gradiente: $\\nabla f(x) = (2x_1, 6x_2)$\n"
        "2. Ponto crítico: $\\nabla f = 0 \\Rightarrow x = (0,0)$\n"
        "Resposta final: $x^* = (0,0) \\in \\R^2$\n"
        "Questão 2\n"
        "1. Desconto de 10% & juros: $V = \\dfrac{100}{1{,}1}$\n"
        "Resposta final: $V \\approx 90{,}9$\n"
    )
    print(para_tex(exemplo))
    print(asyncio.run(gerar_telas(exemplo, sys.argv[1] if len(sys.argv) > 1 else "saida")))
