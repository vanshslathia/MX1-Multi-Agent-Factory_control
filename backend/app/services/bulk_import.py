"""Parse a small spreadsheet into a validated, unsaved workspace preview."""
import csv
from io import BytesIO, StringIO
from itertools import islice
from math import isfinite
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook
from pydantic import ValidationError

from app.models.schemas import ClientOrderSchema

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 500
STOCK_FIELDS = {"initial_stock", "reorder_level", "reorder_quantity", "unit_cost", "holding_cost_per_unit_hr"}


def spreadsheet_rows(data: bytes, extension: str):
    if extension == "csv":
        try:
            yield from csv.reader(StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        except (UnicodeError, csv.Error) as exc:
            raise ValueError("Use a UTF-8 CSV with comma-separated columns.") from exc
        return
    try:
        with ZipFile(BytesIO(data)) as archive:
            if sum(f.file_size for f in archive.infolist()) > 12 * 1024 * 1024:
                raise ValueError("Expanded workbook exceeds 12 MB.")
        book = load_workbook(BytesIO(data), read_only=True, keep_links=False)
        try:
            sheet = book.worksheets[0]
            if (sheet.max_column or 0) > 32:
                raise ValueError("Use at most 32 columns.")
            for row in sheet.iter_rows(values_only=True, max_col=32):
                values = list(row)
                while values and values[-1] is None:
                    values.pop()
                yield values
        finally:
            book.close()
    except (BadZipFile, KeyError, IndexError, TypeError, OSError, SyntaxError) as exc:
        raise ValueError("Cannot read workbook. Save a valid .xlsx file.") from exc


def parse_preview(data: bytes, extension: str, kind: str, config: dict):
    rows = iter(spreadsheet_rows(data, extension))
    header = [str(x or "").strip().lower() for x in next(rows, [])]
    orders = kind == "orders"
    required = set(ClientOrderSchema.model_fields) if orders else {"material_id", "initial_stock"}
    allowed = required if orders else required | STOCK_FIELDS
    if len(header) != len(set(header)) or set(header) - allowed or required - set(header):
        raise ValueError("Use unique template headers. Required columns are " + ", ".join(sorted(required)))
    products = {p["product_id"]: p for p in config["products"]}
    stocks = {m["material_id"]: m for m in config["materials"]}
    parsed = []
    seen = set()
    for number, row in enumerate(islice(rows, MAX_ROWS + 1), 2):
        if number > MAX_ROWS + 1:
            raise ValueError(f"Import at most {MAX_ROWS} rows.")
        cells = [str(x).strip() if x is not None else "" for x in row]
        if not any(cells):
            continue
        if len(cells) != len(header) or not all(cells):
            raise ValueError(f"Row {number} needs a value in every template column.")
        entry = dict(zip(header, cells))
        key = entry["order_id" if orders else "material_id"]
        if key in seen:
            raise ValueError(f"Row {number} repeats ID {key}.")
        seen.add(key)
        try:
            if orders:
                order = ClientOrderSchema.model_validate(entry)
                product = products.get(order.product_id)
                if not product or not product["line_machine_routes"].get(order.assigned_line):
                    raise ValueError("Unknown product or production line.")
                parsed.append(order.model_dump())
            else:
                if key not in stocks:
                    raise ValueError(f"Unknown material {key}.")
                values = {}
                for field in STOCK_FIELDS.intersection(entry):
                    value = float(entry[field])
                    if not isfinite(value) or value < 0 or (field == "reorder_quantity" and not value):
                        raise ValueError(f"Invalid {field}.")
                    values[field] = value
                parsed.append({"material_id": key, **values})
        except ValidationError as exc:
            err = exc.errors()[0]
            raise ValueError(f"Row {number}, {'.'.join(map(str, err['loc']))} — {err['msg']}") from exc
        except ValueError as exc:
            raise ValueError(f"Row {number} — {exc}") from exc
    if not parsed:
        raise ValueError("No data rows found.")
    return parsed
