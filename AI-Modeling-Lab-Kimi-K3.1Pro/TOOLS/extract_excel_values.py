from __future__ import annotations

import json
import sys
from pathlib import Path
import pandas as pd


def main(source: str, output_dir: str) -> None:
    src = Path(source).resolve()
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    engine = "xlrd" if src.suffix.lower() == ".xls" else None
    metadata = {"source": str(src), "sheets": []}
    readable = [f"# {src.name} 完整数值提取", ""]
    with pd.ExcelFile(src, engine=engine) as book:
        for index, sheet in enumerate(book.sheet_names, 1):
            frame = pd.read_excel(book, sheet_name=sheet, header=None)
            frame = frame.dropna(axis=0, how="all").dropna(axis=1, how="all")
            filename = f"sheet_{index:02d}.csv"
            frame.to_csv(out / filename, index=False, header=False, encoding="utf-8-sig")
            metadata["sheets"].append({"name": sheet, "rows": len(frame), "columns": len(frame.columns), "csv": filename, "missing_cells": int(frame.isna().sum().sum())})
            readable += [f"## 工作表 {index}：{sheet}", "", f"行列：{len(frame)} × {len(frame.columns)}", "", "```text", frame.to_string(index=True, header=True), "```", ""]
    (out / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "all_values.md").write_text("\n".join(readable), encoding="utf-8")
    print(json.dumps(metadata, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
