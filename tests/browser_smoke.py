"""Production-build smoke test: see README for prerequisites."""
import os
import tempfile
from pathlib import Path
from urllib.parse import urljoin
from zipfile import ZipFile

import fitz
from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("PAGESLICE_URL", "http://127.0.0.1:4321").rstrip("/")



def fixture_zip(path, member, xml):
    with ZipFile(path, "w") as archive:
        archive.writestr(member, xml)


def pages_text(page):
    with page.expect_download() as download:
        page.locator("#extract-btn").click()
    with fitz.open(download.value.path()) as document:
        return [pdf_page.get_text() for pdf_page in document]


def open_practice(page):
    page.get_by_role("button", name="Open practice PDF").click()
    expect(page.locator("#metadata-total-pages")).to_have_text("4 Pages")
    expect(page.locator("#pages-grid canvas")).to_have_count(4)
    expect(page.locator("#loader-page-0-0")).to_be_hidden()


def main():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
        tmp = Path(tmp)
        with fitz.open() as pdf:
            pdf.new_page().insert_text((60, 70), "Standalone attachment")
            pdf.save(tmp / "locked.pdf", encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="sample-password", owner_pw="sample-owner")
            pixmap = pdf[0].get_pixmap()
            pixmap.save(tmp / "photo.png")
            pixmap.save(tmp / "photo.jpg")
        (tmp / "broken.pdf").write_bytes(b"invalid PDF fixture")
        fixture_zip(tmp / "notes.docx", "word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Word test content</w:t></w:r></w:p></w:body></w:document>')
        fixture_zip(tmp / "slides.pptx", "ppt/slides/slide1.xml", '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:t>Slide test content</a:t></p:sld>')

        chromium = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_BIN"), args=["--no-sandbox"])
        context = chromium.new_context(ignore_https_errors=True, accept_downloads=True)
        page = context.new_page()
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        # Optional: use byte-identical copies fetched separately where the
        # runner's Chromium cannot access cdnjs directly.
        cdn = os.environ.get("PAGESLICE_CDN_FIXTURES")
        if cdn:
            files = {"pdf.min.js": "pg-lib.js", "pdf.worker.min.js": "pg-worker.js", "jszip.min.js": "pg-zip.js"}
            def serve_cdn(route):
                file = files.get(route.request.url.split("/")[-1])
                if file:
                    route.fulfill(path=str(Path(cdn) / file), content_type="application/javascript", headers={"Access-Control-Allow-Origin": "*"})
                else:
                    route.continue_()
            context.route("https://cdnjs.cloudflare.com/**", serve_cdn)

        assert page.goto(BASE).ok
        paths = ["/", "/about/", "/contact/", "/privacy/", "/terms/", "/guides/"]
        assert page.goto(BASE + "/guides/").ok
        guides = set(page.locator("main article a").evaluate_all("(links) => links.map(a => new URL(a.href).pathname).filter(p => p.startsWith('/guides/'))"))
        assert len(guides) == 6, guides
        paths.extend(sorted(guides))
        checked_links = set()
        for path in paths:
            response = page.goto(BASE + path)
            assert response.ok, (path, response.status)
            expect(page.locator("h1")).to_have_count(1)
            assert not page.locator('script[src*="googlesyndication"],script[src*="googletagmanager"]').count()
            for link in page.locator("a[href^='/']").evaluate_all("(els) => els.map(a => a.getAttribute('href'))"):
                if link in checked_links:
                    continue
                checked_links.add(link)
                result = context.request.get(urljoin(BASE, link))
                assert result.ok, (path, link, result.status)
        missing = page.goto(BASE + "/nonexistent-browser-smoke-route/")
        assert missing.status == 404, missing.status
        for file in ("robots.txt", "ads.txt", "sitemap-index.xml", "sitemap-0.xml"):
            assert context.request.get(BASE + "/" + file).ok, file
        assert all("https://pageslice.online" + path in context.request.get(BASE + "/sitemap-0.xml").text() for path in paths)
        print("PASS: 12 public routes, internal links, 404, publisher verification and crawl files", flush=True)

        page.goto(BASE)
        open_practice(page)
        page.locator("#range-input").fill("2-3")
        expect(page.locator("#selected-count-label")).to_have_text("2")
        result = pages_text(page)
        assert len(result) == 2 and result[0].startswith("Notes") and result[1].startswith("Checklist"), result
        page.locator("#range-input").fill("1-999999999")
        expect(page.locator("#selected-count-label")).to_have_text("4")
        page.locator("#search-input").fill("zoom in not present")
        expect(page.locator("#search-select-btn")).to_be_hidden()
        page.locator("#clear-selection-btn").click()
        page.locator("#search-input").fill("submitting")
        page.locator("#search-select-btn").click()
        result = pages_text(page)
        assert len(result) == 1 and result[0].startswith("Notes"), result
        page.locator("#search-input").fill("")
        print("PASS: practice PDFs, actual page content, large range bounds and search", flush=True)

        page.locator("#edit-pages-btn").click()
        item = page.locator("#edit-text-list textarea").first
        expect(item).to_be_visible()
        item.fill("Practice cover revised")
        page.locator("#edit-save-btn").click()
        page.locator("#edit-close-btn").click()
        page.locator("#range-input").fill("1")
        assert "Practice cover revised" in pages_text(page)[0]
        print("PASS: basic text edit and export", flush=True)

        for file in ("broken.pdf", "locked.pdf"):
            page.locator("#add-files-input").set_input_files(tmp / file)
            expect(page.locator("#error-banner")).to_be_visible()
            expect(page.locator("#metadata-total-pages")).to_have_text("4 Pages")
            expect(page.locator("#selected-count-label")).to_have_text("1")
        expect(page.locator("#error-message")).to_contain_text("Password-protected")
        page.locator("#add-files-input").set_input_files([tmp / f for f in ("photo.png", "photo.jpg", "notes.docx", "slides.pptx")])
        expect(page.locator("#metadata-total-pages")).to_have_text("8 Pages")
        expect(page.locator("#selected-count-label")).to_have_text("1")
        page.locator("#select-all-btn").click()
        page.locator("#page-card-0-1").get_by_role("button", name="Move page earlier").click()
        result = pages_text(page)
        assert len(result) == 8 and result[0].startswith("Notes") and "Word test content" in result[6] and "Slide test content" in result[7], result
        page.locator("#reset-btn").click()
        expect(page.get_by_role("button", name="Open practice PDF")).to_be_visible()
        assert not errors, errors
        print("PASS: corrupt/locked PDF handling, PNG/JPG/DOCX/PPTX append, reorder, 8-page export and reset", flush=True)

        page.set_viewport_size({"width": 390, "height": 844})
        open_practice(page)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#page-card-0-1").get_by_role("button", name="Move page earlier").click()
        page.locator("#range-input").fill("1")
        assert pages_text(page)[0].startswith("Notes")
        print("PASS: mobile-sized Chromium layout, reorder and extraction", flush=True)
        chromium.close()


if __name__ == "__main__":
    main()
