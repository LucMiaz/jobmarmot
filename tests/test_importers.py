"""CSV exports of other trackers."""

from jobmarmot.importers import is_records_file, read_tracker_csv


def test_job_tracker_export(tmp_path):
    """Line breaks inside a description do not start a new record."""
    f = tmp_path / "saved-jobs-export.csv"
    f.write_text('jobTitle,company,location,canonicalUrl,dateSaved,description\n'
                 '"Graphic Designer, 80%",Exemple SA,See more jobs like this,'
                 'https://www.linkedin.com/jobs/view/1234567890/,2026-12-04T10:00:00Z,'
                 '"Line 1\nLine 2;\u2028Line 3"\n', encoding="utf-8")
    (app,) = read_tracker_csv(f)
    assert (app.uid, app.address, app.rate) == ("li:1234567890", "", "80")
    assert app.source == "Job Tracker CSV"
    assert not is_records_file(f)


def test_records_file_is_recognised(tmp_path, record):
    from jobmarmot.storage.csvfile import CSVStore
    store = CSVStore(tmp_path / "p.csv")
    store.upsert(record)
    assert is_records_file(store.path)
