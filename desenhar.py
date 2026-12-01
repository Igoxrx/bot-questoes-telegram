"""Transforma a resposta em uma imagem com as fórmulas desenhadas.

A resposta chega em texto, com as fórmulas em LaTeX entre $...$. O Edge (que já
vem no Windows) abre a página molde.html, o KaTeX desenha as fórmulas e a
página é fotografada. Nada é salvo em disco.
"""

import pathlib

from playwright.async_api import async_playwright

MOLDE = (pathlib.Path(__file__).parent / "molde.html").resolve().as_uri()


async def desenhar(texto: str) -> bytes:
    """Devolve a imagem PNG da resposta."""
    async with async_playwright() as p:
        navegador = await p.chromium.launch(channel="msedge")
        try:
            pagina = await navegador.new_page(
                viewport={"width": 800, "height": 600}, device_scale_factor=2
            )
            await pagina.goto(MOLDE)
            erros = await pagina.evaluate("texto => desenhar(texto)", texto)
            if erros:
                raise RuntimeError(f"{erros} fórmula(s) com erro de LaTeX")
            return await pagina.locator("#folha").screenshot(type="png")
        finally:
            await navegador.close()
