from playground.tidy import apply_moves, plan_moves, undo_last


def test_sorts_and_undoes(tmp_path):
    for name in ["photo.JPG", "bill.pdf", "mystery"]:
        (tmp_path / name).write_text(name)

    apply_moves(tmp_path, plan_moves(tmp_path))
    assert (tmp_path / "Images/photo.JPG").exists()
    assert (tmp_path / "PDFs/bill.pdf").exists()
    assert (tmp_path / "Other/mystery").exists()
    assert plan_moves(tmp_path) == []

    assert undo_last(tmp_path) == 3
    assert (tmp_path / "photo.JPG").read_text() == "photo.JPG"


def test_never_overwrites(tmp_path):
    (tmp_path / "PDFs").mkdir()
    (tmp_path / "PDFs/bill.pdf").write_text("old")
    (tmp_path / "bill.pdf").write_text("new")

    apply_moves(tmp_path, plan_moves(tmp_path))

    assert (tmp_path / "PDFs/bill.pdf").read_text() == "old"
    assert (tmp_path / "PDFs/bill (1).pdf").read_text() == "new"


def test_leaves_folders_hidden_and_unfinished_files(tmp_path):
    (tmp_path / "project").mkdir()
    (tmp_path / ".hidden").touch()
    (tmp_path / "movie.mp4.crdownload").touch()

    assert plan_moves(tmp_path) == []
