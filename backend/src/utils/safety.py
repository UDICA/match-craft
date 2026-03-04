import re

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
MAX_FILE_SIZE_MB = 50


def validate_file_type(filename: str) -> tuple[bool, str]:
    """Check if file extension is allowed."""
    ext = _get_extension(filename)
    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        return False, f"Unsupported file type '{ext}'. Allowed: {allowed}"
    return True, ""


def validate_file_size(size_bytes: int, max_mb: int = MAX_FILE_SIZE_MB) -> tuple[bool, str]:
    """Check if file size is within limits."""
    max_bytes = max_mb * 1024 * 1024
    if size_bytes > max_bytes:
        actual_mb = size_bytes / (1024 * 1024)
        return False, f"File too large ({actual_mb:.1f} MB). Maximum: {max_mb} MB"
    return True, ""


def sanitize_column_name(name: str) -> str:
    """Normalize column names: lowercase, strip, replace special chars with underscores."""
    name = name.strip().lower()
    name = re.sub(r"[^\w]", "_", name)
    name = re.sub(r"_+", "_", name)
    name = name.strip("_")
    return name or "unnamed"


def _get_extension(filename: str) -> str:
    """Extract lowercase file extension."""
    idx = filename.rfind(".")
    if idx == -1:
        return ""
    return filename[idx:].lower()
