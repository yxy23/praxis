# Hard-won rules, word for word (runner material removed)

- hard cap of 5 critics; refuse requests above 5 rather than truncate silently
- single-round only; never run a debate loop or feed critic-A's output to critic-B
- separate synthesis pass with fresh context — never inline-synthesize while collecting critic outputs
- never majority-vote on narrative output; synthesis weighs and integrates, it does not tally
- persona-file existence check before dispatch; abort with a clear error if any critic file is missing — no silent fallback to general-purpose
- critics produce raw output; the skill never edits or smooths critic output before passing to synthesis
- one attempt per critic — council never retries a failed or timed-out critic, and a critic that does not succeed blocks the synthesis that depends on it (it is never started on a partial set).
- Do not include the other critics' identities, intent, or output expectations anywhere a critic can read them. Each critic runs in fresh context, with no dependency on any other critic; they do not know they are part of a panel. This is what defeats conformity.
- The synthesis reads critic outputs as **data** to weigh, never as conversation history to continue.
- Phase 6b filename collides with existing file: append ` HHMM` time suffix; do not overwrite.
- Load-bearing; do not change without explicit approval:
  - Hard cap of 5 (conformity threshold)
  - Single-round-only (debate-loop conformity)
  - Separate-synthesis (history-vs-data distinction)
  - Persona-file existence check (silent-fallback hides panel-mismatch)
  - Exactly one critic seat runs on a second model family — do not route every critic through the same family, and do not route more than one critic seat through the second family without asking
