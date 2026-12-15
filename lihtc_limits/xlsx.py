"""Read HUD xlsx files that openpyxl rejects as shipped.

Two known defects in HUD's files:
- MTSP FY22: docProps/core.xml has the timestamp '2022- 3-27T...'.
- LIHTCPUB.xlsx: sheet XML uses the misspelled attribute 'synchVertical'.
Both are repaired in memory; the cell data is untouched.
"""
import io
import zipfile

import pandas as pd


def _repaired(path):
    buf = io.BytesIO()
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            if item.filename == "docProps/core.xml":
                continue  # metadata only
            data = zin.read(item.filename)
            if item.filename.startswith("xl/worksheets/"):
                data = data.replace(b"synchVertical", b"syncVertical").replace(b"synchHorizontal", b"syncHorizontal")
            zout.writestr(item, data)
    buf.seek(0)
    return buf


def read_xlsx(path, sheet_name=0, **kw):
    try:
        return pd.read_excel(path, sheet_name=sheet_name, **kw)
    except (ValueError, TypeError):
        return pd.read_excel(_repaired(path), sheet_name=sheet_name, **kw)
