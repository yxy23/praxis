# Hard-won rules, word for word (app names replaced)

- never regenerate the paper note — only write the library-stream signal
- if no paper note exists, refuse and route the user to the reading skill first
- always pass PDF extraction = true when retrieving annotations
- the reading stream is the consumer; this skill is producer-only — do not write directly to the triage folder
- If the existing paper note has zero user-authored annotations, still write the signal — the user's explicit invocation IS the signal.
- Signal file already exists for this paper from today: overwrite. Last invocation wins; the reading stream's idempotency handles routing dedup.
- Do NOT change the no-paper-note refusal rule or the producer-only constraint without explicit user approval.
