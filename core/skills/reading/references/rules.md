# Hard-won rules, word for word (app names replaced by interface)

- always pass PDF extraction = true when retrieving library annotations — never false. Without this flag, margin notes and free-text comments are silently dropped. This has caused missing annotations in past runs. Non-negotiable.
- never modify files in `hubs/`, `projects/`, or `concepts/` during processing — single exception is the reading log the home names
- the paper note is Layer 1 — analyse the paper on its own terms; NEVER force a connection to the user's own constructs/frameworks. The construct connection is Layer 2 and runs only via the synthesize skill
- default tier is 3; promotion to Tier 2 or Tier 1 happens only when the user explicitly requests it, and triggers the synthesize skill, not extra sections in the reading note
- annotation count must match between library extraction and the final paper note — every personal annotation appears verbatim
- Step 0 (templates and analysis frame) runs every run, no exceptions.
- Retrieve ALL annotations BEFORE reading the paper. This step is mandatory.
- Integration rule: every personal annotation must appear in the Critical Notes and Annotations sections. Annotations that contradict the synthesis: flag explicitly, do not silently override.
- No local-model first read is required. The assigned reader reads the full extracted article directly. Keep source identity, annotations, coverage, citation lineage and critical passage checks. Verify extraction is complete before treating the paper as read. A reading receipt alone does not establish a completed paper note or citation audit.
- Library page cap suspected (paper long, processing looks thin): check the library connector's maximum-pages settings; a default of 10 silently truncates — typical fix is raise to 100 on both.
- Annotation count zero: verify the user has actually annotated the PDF; do not fabricate.
- Existing note found at target path: read it first; preserve annotations; offer to upgrade or replace.
- Paper-note template missing: stop and ask for template path; do not proceed with an invented structure.
- Do NOT change the rule that hub, project and concept notes are never modified (above) or the PDF-extraction requirement.
- Before using an installed helper, verify the installed runtime pointer resolves to the approved runtime and its inventory verifies; if absent or changed, hold that command and report the missing bootstrap; do not run a development-checkout substitute.
