# Hard-won rules, word for word (app names replaced by interface)

- try the PDF cascade in order — do not jump to manual instructions without exhausting automated sources
- always verify the downloaded file is a valid PDF before attaching (file command or size check)
- never fabricate PDF URLs — only use URLs returned by APIs or search results
- the library's local interface does not support PATCH or direct attachment upload — use a staging directory + user drag as the attachment method
- batch mode must report results per-paper (not aggregate summary)
- always save PDFs with readable names: LastnameYear-Venue.pdf
- Resolve ambiguous author/year matches against the supplied title, DOI, library item, and project references first. If identity remains ambiguous, show the candidates and ask only for that paper; continue unambiguous items in a batch.
- **Do not retry** a source that returned 403 or HTML unless the URL format changes.
- After a run, if a new source pattern works reliably or a source proves consistently blocked, record a dated note. Update the cascade order if empirical results warrant it.
