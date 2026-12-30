"""The source check, on a made-up workbook. The published spreadsheet is not in the repository."""
import openpyxl
import pytest

from plc import source

CODEBOOK = {"Cancer": {"1": "Y", "2": "N"}}
ROWS = [[1, 1, 61, 25.5], [2, 2, 73, -99]]


def write_files(tmp_path, csv_text, rows=ROWS):
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(["Number", "Cancer", "Age", "Size"])
    for row in rows:
        sheet.append(row)
    sheet.append(["#NULL!"] * 4)  # the published file ends in padding rows
    xlsx, csv_path = tmp_path / "published.xlsx", tmp_path / "local.csv"
    book.save(xlsx)
    csv_path.write_text(csv_text, encoding="utf-8")
    return xlsx, csv_path


def run(tmp_path, csv_text, codebook=CODEBOOK, rows=ROWS):
    xlsx, csv_path = write_files(tmp_path, csv_text, rows)
    return source.compare(source.read_published(xlsx), source.read_local(csv_path), codebook)


def test_matching_files_pass(tmp_path):
    result = run(tmp_path, "Cancer,Age,Size\nY,61,25.5\nN,73,NA\n")
    assert result.ok
    assert result.published_rows == 2
    assert result.published_only == ["Number"]


@pytest.mark.parametrize(
    "csv_text, column",
    [
        ("Cancer,Age,Size\nY,62,25.5\nN,73,NA\n", "Age"),
        ("Cancer,Age,Size\nN,61,25.5\nN,73,NA\n", "Cancer"),
        ("Cancer,Age,Size\nY,61,25.5\nN,73,40\n", "Size"),
    ],
)
def test_a_changed_cell_is_counted_in_its_column(tmp_path, csv_text, column):
    result = run(tmp_path, csv_text)
    assert not result.ok
    assert result.mismatches == {column: 1}


def test_a_number_missing_from_the_codebook_is_a_mismatch(tmp_path):
    result = run(tmp_path, "Cancer,Age,Size\nY,61,25.5\nN,73,NA\n", codebook={"Cancer": {"1": "Y"}})
    assert result.mismatches == {"Cancer": 1}


def test_a_different_record_count_fails(tmp_path):
    assert not run(tmp_path, "Cancer,Age,Size\nY,61,25.5\n").ok


def test_source_command_prints_counts_not_values(tmp_path, capsys):
    xlsx, csv_path = write_files(tmp_path, "Cancer,Age,Size\nY,62,25.5\nN,73,NA\n")
    codebook = tmp_path / "codebook.csv"
    codebook.write_text("column,code,label\nCancer,1,Y\nCancer,2,N\n", encoding="utf-8")
    assert source.main([str(xlsx), "--csv", str(csv_path), "--codebook", str(codebook)]) == 1
    printed = capsys.readouterr().out
    assert "Differing cells in Age: 1" in printed
    assert not any(value in printed for value in ("61", "62", "73", "25.5"))


def test_codebook_covers_every_label_in_the_repository_file():
    codebook = source.read_codebook()
    columns, records = source.read_local()
    assert set(codebook) <= set(columns)
    for column, labels in codebook.items():
        assert {r[column] for r in records} - {None} <= set(labels.values()), column
        assert len(set(labels.values())) == len(labels), column
