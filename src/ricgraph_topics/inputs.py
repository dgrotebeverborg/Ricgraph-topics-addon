"""Read only explicitly listed OpenAlex abstract CSVs; never discover stale output."""
import csv
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from .models import AbstractRecord, InputBatch, InputIssue


class InputError(ValueError):
    """The batch cannot be processed unambiguously."""


def _normalize_doi(value: str) -> str:
    value = value.strip()
    if value.lower().startswith('doi:'):
        value = value[4:].strip()
    if value.lower().startswith(('https://', 'http://')):
        try:
            url = urlsplit(value)
        except ValueError:
            return ''
        if url.netloc.lower() not in {'doi.org', 'dx.doi.org'} or url.query or url.fragment:
            return ''
        value = unquote(url.path.removeprefix('/'))
    if not re.fullmatch(r'10\.\d{4,9}/\S+', value):
        return ''
    return value.lower()


def _read_paths(paths: list[Path]) -> InputBatch:
    records = {}
    origins = {}
    issues = []
    rows_read = duplicates = 0
    for path in paths:
        try:
            with path.open(encoding='utf-8-sig', newline='') as stream:
                reader = csv.DictReader(stream, strict=True)
                header = reader.fieldnames or []
                required = {'NAME', 'CATEGORY', 'VALUE', 'ABSTRACT'}
                if not required.issubset(header) or len(header) != len(set(header)):
                    raise InputError(f'{path}: missing required or duplicate CSV columns')
                for row_number, row in enumerate(reader, start=2):
                    rows_read += 1
                    if None in row or any(value is None for value in row.values()):
                        raise InputError(f'{path}: row {row_number}: inconsistent number of columns')
                    doi_text = row['VALUE'].strip()
                    abstract = ' '.join(row['ABSTRACT'].split())
                    category = row['CATEGORY'].strip()
                    doi = _normalize_doi(doi_text)
                    reason = None
                    if row['NAME'].strip() != 'DOI':
                        reason = 'unsupported_name'
                    elif not doi_text:
                        reason = 'missing_doi'
                    elif not doi:
                        reason = 'invalid_doi'
                    elif not abstract:
                        reason = 'missing_abstract'
                    elif not category:
                        reason = 'missing_category'
                    if reason:
                        issues.append(InputIssue(path, row_number, reason))
                        continue
                    record = AbstractRecord(doi, category, abstract)
                    if doi in records:
                        if record != records[doi]:
                            previous_path, previous_row = origins[doi]
                            raise InputError(f'DOI conflict for {doi}: {previous_path} row '
                                             f'{previous_row} and {path} row {row_number}')
                        duplicates += 1
                    else:
                        records[doi] = record
                        origins[doi] = (path, row_number)
        except (OSError, UnicodeError, csv.Error) as exc:
            # Do not include parser details that might contain abstract text.
            raise InputError(f'{path}: cannot read valid UTF-8 CSV ({type(exc).__name__})') from exc
    return InputBatch(tuple(records.values()), tuple(issues), rows_read, duplicates)


def read_abstract_csv(path: Path) -> InputBatch:
    """Validate one CSV. Source provenance must be checked by the caller."""
    return _read_paths([Path(path).resolve()])


def read_manifest(path: Path) -> InputBatch:
    """Validate source before opening CSVs; resolve file paths beside the manifest."""
    path = Path(path).resolve()
    try:
        manifest = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InputError(f'{path}: cannot read JSON manifest ({type(exc).__name__})') from exc
    if not isinstance(manifest, dict) or set(manifest) != {'source', 'files'}:
        raise InputError('manifest must contain exactly source and files')
    if manifest['source'] != 'openalex':
        raise InputError('manifest source must be openalex')
    files = manifest['files']
    if not isinstance(files, list) or any(not isinstance(p, str) or not p.strip() or '\0' in p for p in files):
        raise InputError('manifest files must be a list of nonempty paths without NUL characters')
    paths = [(path.parent / p).resolve() for p in files]
    if len(paths) != len(set(paths)):
        raise InputError('manifest contains duplicate file paths')
    return _read_paths(paths)
