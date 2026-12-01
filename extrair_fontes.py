"""Converte os PDFs da pasta de fontes em .txt pesquisáveis (rode de novo se adicionar PDFs)."""
import logging, os, re, sys, unicodedata
from pathlib import Path
from dotenv import load_dotenv
from pypdf import PdfReader

logging.getLogger("pypdf").setLevel(logging.ERROR)
load_dotenv()
src = Path(os.environ.get("FONTES_DIR", "fontes"))
out = Path(__file__).parent / "fontes_texto"
out.mkdir(exist_ok=True)

ACENTOS = {"´": "\u0301", "˜": "\u0303", "ˆ": "\u0302", "`": "\u0300", "¸": "\u0327", "¨": "\u0308"}

def corrigir(t: str) -> str:
    # PDFs do LaTeX separam o acento da letra: "Programa¸ c˜ ao" -> "Programação"
    t = t.replace("ı", "i")
    t = re.sub(r"([´˜ˆ`¨])\s?([A-Za-z])", lambda m: m.group(2) + ACENTOS[m.group(1)], t)
    t = re.sub(r"¸\s?([cC])", lambda m: m.group(1) + ACENTOS["¸"], t)
    t = re.sub(r"([a-zA-Z])¸\s?([cC])", lambda m: m.group(1) + m.group(2) + ACENTOS["¸"], t)
    t = unicodedata.normalize("NFC", t)
    return re.sub(r"(\w) (ç|ã|õ)", r"\1\2", t)  # "Programa ção" -> "Programação"

for pdf in sorted(src.glob("*.pdf")):
    r = PdfReader(pdf)
    paginas = [f"===== {pdf.name} | página {i} =====\n{corrigir(p.extract_text() or '')}"
               for i, p in enumerate(r.pages, 1)]
    txt = "\n\n".join(paginas)
    (out / (pdf.stem + ".txt")).write_text(txt, encoding="utf-8")
    pouco = " (pouco texto: provavelmente digitalizado, ler o PDF)" if len(txt) < 200 * len(r.pages) else ""
    print(f"{pdf.name}: {len(r.pages)} páginas{pouco}")
