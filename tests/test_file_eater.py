from pathlib import Path

from src.systems import file_eater


def test_scan_only_accepts_small_food_text_files(tmp_path: Path):
    edible = tmp_path / "苹果食物.txt"
    edible.write_text("apple", encoding="utf-8")
    too_large = tmp_path / "大食物.txt"
    too_large.write_bytes(b"x" * file_eater.MAX_SIZE)
    wrong_name = tmp_path / "notes.txt"
    wrong_name.write_text("not food", encoding="utf-8")

    assert file_eater.scan([str(tmp_path)]) == [edible]


def test_consume_moves_file_to_project_trash_without_overwriting(tmp_path, monkeypatch):
    source = tmp_path / "食物.txt"
    source.write_text("snack", encoding="utf-8")
    trash = tmp_path / "trash"
    trash.mkdir()
    (trash / source.name).write_text("existing", encoding="utf-8")
    monkeypatch.setattr(file_eater, "get_trash_path", lambda: trash)

    assert file_eater.consume(source) is True
    assert not source.exists()
    moved = list(trash.glob("食物.*.txt"))
    assert len(moved) == 1
    assert moved[0].read_text(encoding="utf-8") == "snack"

