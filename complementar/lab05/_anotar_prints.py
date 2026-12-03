"""Marca os cliques nos prints do Capital IQ (retângulos e números em vermelho).

Os prints originais ficam fora do repositório; rode com o caminho da pasta deles:

    python complementar/lab05/_anotar_prints.py <pasta_dos_prints>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ORIGEM = Path(sys.argv[1])
DESTINO = Path(__file__).with_name("img")
DESTINO.mkdir(exist_ok=True)
VERMELHO = (229, 5, 5)

try:
    FONTE = ImageFont.truetype("arialbd.ttf", 22)
except OSError:
    FONTE = ImageFont.load_default()

# arquivo de origem -> (nome final, [(caixa, número), ...], recorte opcional)
PRINTS = {
    "screenshot-1796290469263-3.jpg": ("ciq_1_busca", [((228, 48, 1172, 82), 1), ((222, 157, 768, 201), 2)], None),
    "screenshot-1796290503607-6.jpg": ("ciq_2_perfil_export", [((536, 89, 703, 112), 1), ((1222, 44, 1338, 130), 2)], None),
    "screenshot-1796290489631-4.jpg": ("ciq_3_dados", [((200, 421, 478, 476), 1), ((492, 421, 770, 458), 1),
                                                        ((800, 100, 1080, 350), 2), ((800, 485, 1080, 616), 3)], None),
    "screenshot-1796290512705-7.jpg": ("ciq_4_menu_keydev", [((8, 479, 176, 500), 1), ((14, 517, 100, 537), 2)],
                                       (0, 0, 800, 863)),
    "screenshot-1796290539432-8.jpg": ("ciq_5_keydev_filtro", [((192, 86, 660, 105), 1), ((946, 113, 1353, 298), 2)], None),
}

for arq, (nome, caixas, recorte) in PRINTS.items():
    im = Image.open(ORIGEM / arq).convert("RGB")
    d = ImageDraw.Draw(im)
    for (x0, y0, x1, y1), k in caixas:
        d.rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), outline=VERMELHO, width=4)
        cx, cy, r = x0 - 3, y0 - 3, 15
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=VERMELHO)
        d.text((cx, cy), str(k), fill="white", font=FONTE, anchor="mm")
    if recorte:
        im = im.crop(recorte)
    im.save(DESTINO / f"{nome}.jpg", quality=85, optimize=True)
    print(nome, im.size)
