# -*- coding: utf-8 -*-
"""Renumber KOMPAS drawing copies and export each sheet as a 300 DPI PNG."""
from pathlib import Path
import shutil
import sys
import win32com.client

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
TOTAL = 22
# Exact source paths are selected where duplicate names exist.
JOBS = {
    2: ("01/Уголок мебельный.cdw", 1),
    4: ("04/02.04.02.cdw", 1),
    5: ("05/02.04.01.cdw", 1),
    6: ("06/деталь 1/держатель-чертеж.cdw", 1),
    7: ("07/конус-и-шар-чертеж.cdw", 1),
    8: ("08/Пересечение_плоскостей_СБ.cdw", 1),
    9: ("06/Стержень_ОМТ-02.001_Результат.cdw", 1),
    10: ("06/деталь 1/Опора.cdw", 1),
    11: ("07/конус-и-шар-чертеж.cdw", 1),
    12: ("08/Пересечение_плоскостей_СБ.cdw", 1),
    13: ("09/9.25945.001 - Бобышка.cdw", 1),
    20: ("14/Результат/Контактный_элемент.cdw", 1),
    21: ("14/Результат/Контактный_элемент_АБВГ.152.spw", 1),
    22: ("14/Результат/Контактный_элемент_АБВГ.152.spw", 2),
}
# Sheet 03 can only be made after a KOMPAS drawing exists for the fork model.
# Sheet 01 requires its missing title-page source/template.

def find_source(relative):
    exact = ROOT / relative
    if exact.is_file():
        return exact
    wanted = Path(relative).name.casefold()
    matches = [p for p in ROOT.rglob('*') if p.is_file() and p.suffix.casefold() in {'.cdw','.cwd','.spw'} and p.name.casefold() == wanted]
    if len(matches) != 1:
        raise FileNotFoundError(f"{relative}: exact file absent and recursive matches={matches}")
    return matches[0]

def set_number(document, sheet, total):
    # Edit the active sheet's standard title block via the KOMPAS document API.
    # KOMPAS API interfaces differ by release. The common sheet properties are
    # exposed by ksDocument2D.GetLayoutSheets and ksSheetPar.
    sheets = document.GetLayoutSheets()
    info = sheets.GetSheet(sheet)
    if info is None:
        raise RuntimeError(f"Sheet {sheet} not available")
    info.SetSheetNumber(str(sheet))
    info.SetSheetsCount(str(total))
    sheets.SetSheet(sheet, info)

def export_png(document, destination):
    # KOMPAS raster export API accepts DPI in the export parameters.
    params = document.GetRasterExportParam()
    params.SetDPI(300)
    params.SetColorMode(0)
    if not document.SaveAsToImage(str(destination), params):
        raise RuntimeError(f"PNG export failed: {destination}")

def main():
    app = win32com.client.Dispatch("Kompas.Application.7")
    app.Visible = True
    app.HideMessage = True
    errors = []
    for number, (relative, source_sheet) in JOBS.items():
        try:
            source = find_source(relative)
            document = app.DocumentManager.Open(str(source), False, True)
            if document is None:
                raise RuntimeError(f"KOMPAS could not open {source}")
            target = OUT / f"{number:02d}_{source.stem}{source.suffix}"
            if target.exists():
                target.unlink()
            document.SaveAs(str(target))
            set_number(document, source_sheet, TOTAL)
            document.Save()
            export_png(document, OUT / f"{number:02d}.png")
            document.Close(0)
            print(f"OK {number:02d}: {source}")
        except Exception as exc:
            errors.append((number, str(exc)))
            print(f"ERROR {number:02d}: {exc}", file=sys.stderr)
    if errors:
        raise SystemExit("Some sheets failed. Check KOMPAS API version and source paths.")

if __name__ == "__main__":
    main()
