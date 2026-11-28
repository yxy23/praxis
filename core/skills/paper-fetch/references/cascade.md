# Acquisition cascade

Try each source in order. Stop at the first successful, verified PDF download.

1. **Open-access location lookup** (Unpaywall): `GET https://api.unpaywall.org/v2/<doi>?email=<contact address from skill data>`. Check `best_oa_location.url_for_pdf`. If not null, download. Its `license` and `is_oa` fields are used in steps 6 and the not-found report.
2. **Citation index open-access PDF** (Semantic Scholar): `GET https://api.semanticscholar.org/graph/v1/paper/DOI:<doi>?fields=openAccessPdf` with the API key header. Check `openAccessPdf.url`. Download if present. Metadata confirmation for a DOI: `/graph/v1/paper/DOI:<doi>?fields=externalIds,title,year,authors`.
3. **Preprint server** (arXiv), for fields that use it: `GET https://export.arxiv.org/api/query?search_query=ti:"<title>"&max_results=3`. Check for an exact or near-exact title match. If found, download `https://arxiv.org/pdf/<arxiv_id>`.
4. **Institutional repositories** by web search: `"<first_author_last>" "<year>" "<abbreviated_title>" filetype:pdf site:.edu OR site:.ac.uk OR site:.edu.au`. Check the top 3 results. Fetch each URL; confirm it returns a PDF (Content-Type: application/pdf or file starts with `%PDF`).
5. **Academic sharing sites and author pages**: `"<first_author_last>" "<title_first_five_words>" filetype:pdf`. Fetch the URL. Verify it's a PDF.
6. **Publisher open access (CC BY)**: if the licence is CC BY, try the publisher's direct PDF URL pattern. Taylor & Francis: `https://www.tandfonline.com/doi/pdf/<doi>` with a browser User-Agent. Emerald: `https://doi.org/<doi>`. Sage: `https://journals.sagepub.com/doi/pdf/<doi>`.
7. **Scholar-search cache (last resort)**: `"<title>" "<first_author_last>" "pdf" OR "[PDF]"`. Check returned URLs for direct PDF links (not landing pages).

## Download and verify

Download with a browser User-Agent and a 30-second limit to a scratch folder as `{AuthorYear-Venue}.pdf`, then
check the file type. "PDF document" is success. HTML, or a file under 10 KB, is failure (an error page): try the
next source.

## Delivery message when the library item exists

> PDF saved to `<staging-dir>` as `{AuthorYear-Venue}.pdf`. In the reference library, right-click the `<title>`
> entry → **Add Attachment** → **Attach Stored Copy of File** → select the PDF. Takes 10 seconds.

## Repository notes

- **Taylor & Francis blocks direct PDF even for CC BY** papers in many cases. Try institutional repo or author page instead.
- **ResearchGate PDF pages** require JS — a plain fetch won't render them. Use web search to find direct PDF links, not ResearchGate landing pages.
- **National institutional repos** (e.g., UK: Warwick WRAP, White Rose, UCL Discovery, Edinburgh Research Explorer; US: HBS Working Knowledge, MIT DSpace; etc.) are reliable. Search them by name when the authors are affiliated with those institutions.
- If the principal's institution has a link-resolver, surface that pattern (e.g., `https://<institution-domain>/link?url=https://doi.org/<doi>`).
