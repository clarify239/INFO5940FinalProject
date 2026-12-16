from io import BytesIO
import hashlib

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from research_tracker.main import create_app
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings
from tests.u2_paper_cards.conftest import PAGE_ONE, PAGE_TWO, PAGE_THREE
from tests.u4_summaries_integration.support import combined_script


def make_pdf(title: str) -> bytes:
    writer = PdfWriter()
    pages = [PAGE_ONE.replace("Learning With Notes", title), PAGE_TWO, PAGE_THREE]
    for text in pages:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {
                NameObject("/Font"): DictionaryObject(
                    {NameObject("/F1"): writer._add_object(font)}
                )
            }
        )
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 50 700 Td ({safe}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def submit_and_wait(client, application, title: str):
    response = client.post(
        "/api/trackers/1/papers",
        headers={"x-requested-with": "fetch"},
        files={"file": (f"{title}.pdf", make_pdf(title), "application/pdf")},
    )
    assert response.status_code == 202, response.text
    application.state.runner._queue.join()
    status = client.get("/api/trackers/1/status")
    assert status.status_code == 200
    assert status.json()["state"] == "done", status.json()
    return status.json()["paper_id"]


def test_upload_restart_and_continue(tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    model = FakeModelClient(
        combined_script(kinds=("new_angle", "adds_to", "redundant"))
    )
    app = create_app(settings, model, ollama_check=lambda: None)

    with TestClient(app, base_url="http://127.0.0.1") as client:
        created = client.post(
            "/trackers",
            data={"question": "How does note review affect exam performance?"},
            headers={"sec-fetch-site": "same-origin"},
            follow_redirects=False,
        )
        assert created.status_code == 303

        assert submit_and_wait(client, app, "Paper One") == 1
        assert submit_and_wait(client, app, "Paper Two") == 2
        before_restart = client.get("/")
        assert "Paper Title 1" in before_restart.text
        assert "Paper Title 2" in before_restart.text
        assert "2 of 10 papers" in before_restart.text
        assert client.get("/trackers/1/export").status_code == 200
        pdf_response = client.get("/papers/1/pdf")
        assert pdf_response.status_code == 200
        assert "inline" in pdf_response.headers["content-disposition"]
        job_id = app.state.store.start_job(
            1, hashlib.sha256(b"interrupted").hexdigest(), "Interrupted Paper.pdf"
        )

    app = create_app(settings, model, ollama_check=lambda: None)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        after_restart = client.get("/")
        assert "Paper Title 1" in after_restart.text
        assert "Paper Title 2" in after_restart.text
        assert "2 of 10 papers" in after_restart.text
        assert "Interrupted Paper.pdf was still processing" in after_restart.text
        dismissed = client.post(
            f"/notices/{job_id}/dismiss",
            headers={"sec-fetch-site": "same-origin"},
            follow_redirects=False,
        )
        assert dismissed.status_code == 303
        assert "Interrupted Paper.pdf" not in client.get("/").text

        assert submit_and_wait(client, app, "Paper Three") == 3
        page = client.get("/")
        assert "Paper Title 1" in page.text
        assert "Paper Title 2" in page.text
        assert "Paper Title 3" in page.text
        assert "3 of 10 papers" in page.text
        assert "- Total papers: 3" in (tmp_path / "tracker.md").read_text(
            encoding="utf-8"
        )
