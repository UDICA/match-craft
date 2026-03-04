import shutil
from pathlib import Path

import pandas as pd
from fastapi import UploadFile

from src.config import settings
from src.utils.safety import sanitize_column_name, validate_file_type


async def save_upload(file: UploadFile, upload_dir: Path | None = None) -> Path:
    """Save an uploaded file to disk and return the path."""
    upload_dir = upload_dir or settings.upload_dir
    upload_dir.mkdir(parents=True, exist_ok=True)

    filename = file.filename or "upload"
    valid, error = validate_file_type(filename)
    if not valid:
        raise ValueError(error)

    dest = upload_dir / filename
    # Avoid overwriting: append a counter if file exists
    counter = 1
    while dest.exists():
        stem = Path(filename).stem
        suffix = Path(filename).suffix
        dest = upload_dir / f"{stem}_{counter}{suffix}"
        counter += 1

    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    return dest


def read_file(filepath: Path) -> pd.DataFrame:
    """Read a CSV or Excel file into a DataFrame with sanitized column names."""
    ext = filepath.suffix.lower()
    if ext == ".csv":
        df = pd.read_csv(filepath, dtype=str, keep_default_na=False)
    elif ext in (".xlsx", ".xls"):
        df = pd.read_excel(filepath, dtype=str, keep_default_na=False)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    # Sanitize column names
    df.columns = [sanitize_column_name(str(c)) for c in df.columns]

    # Replace empty strings with None for consistent null handling
    df = df.replace("", None)

    return df


async def ingest_file(
    file: UploadFile, upload_dir: Path | None = None,
) -> tuple[Path, pd.DataFrame]:
    """Save an upload and read it into a DataFrame."""
    filepath = await save_upload(file, upload_dir)
    df = read_file(filepath)
    return filepath, df


def read_database_table(
    connection_string: str, table_name: str, schema: str | None = None,
) -> pd.DataFrame:
    """Read a database table into a DataFrame (read-only)."""
    from sqlalchemy import create_engine

    engine = create_engine(connection_string)
    df = pd.read_sql_table(table_name, engine, schema=schema)

    df.columns = [sanitize_column_name(str(c)) for c in df.columns]
    df = df.astype(str).replace("", None)

    return df
