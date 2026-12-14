# PageSlice

[PageSlice](https://pageslice.online/) is a browser-based workspace for extracting, reordering, and merging PDF pages without uploading documents. It supports PNG and JPG as pages, and plain-text conversion of DOCX and PPTX. Office import does not preserve original formatting. Password-protected PDFs, OCR, and secure redaction are not supported.

## Run locally

Requires Node 22.12 or later.

```sh
npm ci
npm run build
npm run preview
```

For live editing use `npm run dev`. Static output is written to `dist/` and can be deployed to Cloudflare Pages.

## Release checks

- Open each public page from the header or footer, and open all six guide cards. Check that unknown URLs return the custom 404 rather than the homepage.
- Open the practice PDF, extract range `2-3`, and verify that Notes and Checklist are the only pages in the output, in order. Select all, append another file, and verify output page order and count after moving a thumbnail.
- Test corrupt and password-protected documents, and confirm a failed append leaves the current workspace intact.
- Check the sitemap, robots.txt, and ads.txt at their production URLs after deployment.

For a repeatable Chromium smoke test, start the production preview above, then run:

```sh
python -m pip install playwright pymupdf
python -m playwright install chromium
python tests/browser_smoke.py
```

The test generates its own nonsensitive fixtures and checks the downloaded PDF contents, not just the download button. It defaults to `http://127.0.0.1:4321`; set `PAGESLICE_URL` for a different preview.

## AdSense

This build keeps the existing publisher’s ownership verification meta tag and ads.txt record, but does not run the AdSense or Google Analytics scripts. The previous locale-based notice was not a certified consent management platform. Before enabling ad serving, configure [AdSense Privacy & messaging or another certified CMP](https://support.google.com/adsense/answer/13554116) where required, update the privacy policy, and exclude error and other non-content screens from ads. A deploy and site review in AdSense are separate from committing the code.

## Support

Maintained by [Nived Mohan](https://www.linkedin.com/in/nived-mohan-23170432b/). Report reproducible issues with a nonsensitive file or the bundled practice example.
