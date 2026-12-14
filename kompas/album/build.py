from pathlib import Path
from PIL import Image
import img2pdf


def layout(width, height, dpi):
    if width > height:
        size = (420, 297)
    else:
        size = (210, 297)

    return img2pdf.get_layout_fun(
        pagesize=tuple(img2pdf.mm_to_pt(x) for x in size),
        fit=img2pdf.FitMode.into,
    )(width, height, dpi)


files = sorted(Path(".").glob("[0-9][0-9].png"))

assert len(files) == 22, "Ожидается 22 листа"

with open("album.pdf", "wb") as output:
    output.write(
        img2pdf.convert(
            [str(file) for file in files],
            layout_fun=layout,
        )
    )
