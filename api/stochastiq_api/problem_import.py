"""Lecture des CSV de problèmes, avec des bornes strictes (aucun code client exécuté).

Deux formats, avec ou sans ligne d'en-tête :

- ``probabilities`` : ``bitstring,probabilite`` par ligne (qubit n-1 à gauche) ;
- ``samples`` : échantillons bruts, une colonne numérique par variable.

Le séparateur est la virgule et le séparateur décimal le point (CSV standard).
"""

import csv
import io

MAX_CSV_BYTES = 1_000_000
MAX_CSV_ROWS = 100_000


def _rows(content: str) -> list[list[str]]:
    if len(content.encode("utf-8")) > MAX_CSV_BYTES:
        raise ValueError("The CSV file exceeds 1 MB.")
    rows = []
    for row in csv.reader(io.StringIO(content)):
        cells = [cell.strip() for cell in row]
        if not any(cells) or cells[0].startswith("#"):
            continue  # lignes vides et commentaires
        rows.append(cells)
        if len(rows) > MAX_CSV_ROWS + 1:  # + 1 : ligne d'en-tête éventuelle
            raise ValueError(f"The CSV file exceeds {MAX_CSV_ROWS} rows.")
    if not rows:
        raise ValueError("The CSV file is empty.")
    return rows


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def parse_probabilities(content: str) -> dict[str, float]:
    """Lit ``bitstring,probabilite`` ; refuse les doublons et les lignes mal formées."""
    rows = _rows(content)
    if not (set(rows[0][0]) <= {"0", "1"} and len(rows[0]) >= 2 and _is_number(rows[0][1])):
        rows = rows[1:]  # ligne d'en-tête
    if not rows:
        raise ValueError("No probability in the CSV file: it is empty after the header line.")
    if len(rows) > MAX_CSV_ROWS:
        raise ValueError(f"The CSV file exceeds {MAX_CSV_ROWS} rows.")
    mapping: dict[str, float] = {}
    for line, row in enumerate(rows, start=1):
        if len(row) != 2 or not row[0] or set(row[0]) - {"0", "1"} or not _is_number(row[1]):
            raise ValueError(f"Invalid line {line}: \"bitstring,probability\" expected.")
        if row[0] in mapping:
            raise ValueError(f"The bitstring {row[0]} appears more than once.")
        mapping[row[0]] = float(row[1])
    return mapping


def parse_samples(content: str) -> list[list[float]]:
    """Lit des échantillons numériques ; toutes les lignes ont le même nombre de colonnes."""
    rows = _rows(content)
    if not all(_is_number(cell) for cell in rows[0]):
        rows = rows[1:]  # ligne d'en-tête
    if not rows:
        raise ValueError("No sample in the CSV file.")
    if len(rows) > MAX_CSV_ROWS:
        raise ValueError(f"The CSV file exceeds {MAX_CSV_ROWS} rows.")
    width = len(rows[0])
    samples = []
    for line, row in enumerate(rows, start=1):
        if len(row) != width or not all(_is_number(cell) for cell in row):
            raise ValueError(f"Invalid line {line}: {width} numeric value(s) expected.")
        samples.append([float(cell) for cell in row])
    return samples
