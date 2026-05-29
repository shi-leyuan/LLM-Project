from pathlib import Path
from typing import List, Dict, Any

from pypdf import PdfReader

from core.config import settings
from services.rag_config_service import get_rag_config


def extract_text_from_pdf(pdf_path: str) -> List[Dict[str, Any]]:
    """
    提取 PDF 文本。
    优先使用 pypdf 提取文字型 PDF。
    如果提取不到文本，并且开启 OCR，则自动使用 OCR 识别扫描件 PDF。
    """
    pdf_file = Path(pdf_path)

    pages = extract_text_by_pypdf(pdf_file)

    total_text = "\n".join([item["text"] for item in pages]).strip()

    if total_text:
        return pages

    config = get_rag_config()
    if bool(config.get("ocr_enabled", getattr(settings, "OCR_ENABLED", False))):
        return extract_text_by_ocr(pdf_file)

    raise ValueError("PDF 未解析到文本，可能是扫描件图片 PDF，需要 OCR。")


def extract_text_by_pypdf(pdf_file: Path) -> List[Dict[str, Any]]:
    """
    使用 pypdf 提取文字型 PDF。
    """
    reader = PdfReader(str(pdf_file))
    pages = []

    for index, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        text = text.strip()

        if text:
            pages.append(
                {
                    "page": index + 1,
                    "text": text,
                    "source": "pypdf",
                }
            )

    return pages


def extract_text_by_ocr(pdf_file: Path) -> List[Dict[str, Any]]:
    """
    使用 OCR 识别扫描型 PDF。
    依赖：
    - pytesseract
    - pdf2image
    - Tesseract OCR 软件
    - Poppler
    """
    try:
        import pytesseract
        from pdf2image import convert_from_path
    except ImportError as exc:
        raise RuntimeError(
            "当前 PDF 需要 OCR，但缺少依赖。请先安装：pip install pytesseract pdf2image"
        ) from exc

    tesseract_cmd = getattr(settings, "TESSERACT_CMD", "")
    poppler_path = getattr(settings, "POPPLER_PATH", "")
    ocr_lang = get_rag_config().get("ocr_lang") or getattr(settings, "OCR_LANG", "chi_sim+eng")

    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    convert_kwargs = {
        "pdf_path": str(pdf_file),
        "dpi": 200,
    }

    if poppler_path:
        convert_kwargs["poppler_path"] = poppler_path

    images = convert_from_path(**convert_kwargs)

    pages = []

    for index, image in enumerate(images):
        text = pytesseract.image_to_string(image, lang=ocr_lang)
        text = text.strip()

        if text:
            pages.append(
                {
                    "page": index + 1,
                    "text": text,
                    "source": "ocr",
                }
            )

    if not pages:
        raise ValueError("OCR 未识别到有效文本，请检查 PDF 清晰度或 OCR 中文语言包是否安装。")

    return pages

def extract_pdf_pages(pdf_path: str):
    """
    兼容旧代码 file_service.py 的函数名。
    返回格式保持为：
    [
        {"page": 1, "text": "..."},
        {"page": 2, "text": "..."}
    ]
    """
    return extract_text_from_pdf(pdf_path)