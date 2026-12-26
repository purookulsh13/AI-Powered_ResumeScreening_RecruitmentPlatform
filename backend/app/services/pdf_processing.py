from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from ..api.errors import api_error

MAX_PDF_BYTES = 20 * 1024 * 1024


def read_pdf(data: bytes) -> str:
    if not data:
        raise api_error(422, "EMPTY_PDF", "The PDF is empty.")
    if not data.startswith(b"%PDF-"):
        raise api_error(415, "INVALID_PDF", "Choose a valid PDF file.")
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise api_error(422, "ENCRYPTED_PDF", "This PDF is encrypted. Upload an unencrypted PDF.")
        if not reader.pages:
            raise api_error(422, "EMPTY_PDF", "This PDF has no pages.")
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except (PdfReadError, ValueError, EOFError, IndexError) as exc:
        raise api_error(422, "CORRUPT_PDF", "This PDF could not be read. Upload a valid PDF.") from exc
