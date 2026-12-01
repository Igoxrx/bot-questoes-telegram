"""Gera PNGs 256x402 (Galaxy Fit3) a partir de telas.tex.
Uso: python render.py telas.tex saida/
Requer: pdflatex (TeX Live com sansmath), pdftoppm (poppler), Pillow.
"""
import glob, os, subprocess, sys, tempfile
from PIL import Image

tex, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()
subprocess.run(["pdflatex", "-interaction=nonstopmode", f"-output-directory={tmp}", tex],
               check=True, stdout=subprocess.DEVNULL)
pdf = os.path.join(tmp, os.path.splitext(os.path.basename(tex))[0] + ".pdf")
# renderiza em 4x e reduz: texto mais nítido
subprocess.run(["pdftoppm", "-scale-to-x", "1024", "-scale-to-y", "1608", "-png", pdf,
                os.path.join(tmp, "r")], check=True)
for f in glob.glob(os.path.join(out, "tela_*.png")):
    os.remove(f)
for n, f in enumerate(sorted(glob.glob(os.path.join(tmp, "r-*.png"))), 1):
    c = Image.open(f).convert("RGB").resize((256, 402), Image.LANCZOS)
    # aumenta contraste: fundo bem preto, traços cheios
    mask = c.convert("L").point(lambda v: 0 if v < 40 else 255 if v > 180 else int((v - 40) * 255 / 140))
    img = Image.composite(c.point(lambda v: min(255, int(v * 1.3))),
                          Image.new("RGB", (256, 402), "black"), mask)
    img.save(os.path.join(out, f"tela_{n:02d}.png"))
print("ok")
