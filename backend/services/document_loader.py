from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from docx import Document

from services.pdf_loader import extract_text_from_pdf


def extract_document_pages(file_path: Path, ext: str) -> List[Dict[str, Any]]:
    ext = ext.lower()

    if ext == ".pdf":
        return extract_text_from_pdf(str(file_path))

    if ext in [".txt", ".md"]:
        return extract_text_from_txt(file_path)

    if ext in [".docx"]:
        return extract_text_from_docx(file_path)

    if ext in [".csv"]:
        return extract_text_from_csv(file_path)

    if ext in [".xlsx", ".xls"]:
        return extract_text_from_excel(file_path)

    raise ValueError(f"暂不支持该文件类型：{ext}")


def extract_text_from_txt(file_path: Path) -> List[Dict[str, Any]]:
    text = file_path.read_text(encoding="utf-8", errors="ignore").strip()

    if not text:
        return []

    return [
        {
            "page": 1,
            "text": text,
            "source": "txt",
        }
    ]


def extract_text_from_docx(file_path: Path) -> List[Dict[str, Any]]:
    doc = Document(str(file_path))

    paragraphs = []
    for p in doc.paragraphs:
        text = p.text.strip()
        if text:
            paragraphs.append(text)

    # 表格内容也提取出来
    for table_index, table in enumerate(doc.tables, start=1):
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(" | ".join(cells))
        if rows:
            paragraphs.append(f"表格 {table_index}：\n" + "\n".join(rows))

    text = "\n\n".join(paragraphs).strip()

    if not text:
        return []

    return [
        {
            "page": 1,
            "text": text,
            "source": "docx",
        }
    ]


def extract_text_from_csv(file_path: Path) -> List[Dict[str, Any]]:
    try:
        df = pd.read_csv(file_path, encoding="utf-8")
    except UnicodeDecodeError:
        df = pd.read_csv(file_path, encoding="gbk")

    return dataframe_to_pages(df, source="csv")


def extract_text_from_excel(file_path: Path) -> List[Dict[str, Any]]:
    sheets = pd.read_excel(file_path, sheet_name=None)
    pages = []

    for sheet_name, df in sheets.items():
        sheet_pages = dataframe_to_pages(df, source=f"excel:{sheet_name}")
        for item in sheet_pages:
            item["sheet"] = sheet_name
            pages.append(item)

    return pages


def dataframe_to_pages(
    df: pd.DataFrame,
    source: str,
    rows_per_page: int = 30,
) -> List[Dict[str, Any]]:
    df = df.fillna("")
    pages = []

    columns = list(df.columns)

    for start in range(0, len(df), rows_per_page):
        part = df.iloc[start:start + rows_per_page]

        lines = []
        lines.append("字段：" + "，".join(map(str, columns)))

        for idx, row in part.iterrows():
            row_text = "；".join(
                f"{col}：{row[col]}" for col in columns
            )
            lines.append(f"第 {idx + 1} 行：{row_text}")

        pages.append(
            {
                "page": len(pages) + 1,
                "text": "\n".join(lines),
                "source": source,
                "row_start": start + 1,
                "row_end": start + len(part),
            }
        )

    return pages