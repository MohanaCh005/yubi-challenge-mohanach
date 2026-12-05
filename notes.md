## Notes for SUBMISSION.md (limits and trade-offs)
- Event extraction is regex-based, so it generalizes poorly to unseen paraphrases.
  A probe of 6 unseen phrasings missed 4 (e.g. "chat is being logged",
  "leave me alone, no more calls"). Mitigation planned: wider patterns, a
  hand-written "wild" paraphrase test set, ML fallback tagger.
- Held-out split is only partly held out for the extractor, because the patterns
  were written after seeing both template sets.
- Known gaps: card number split across turns, "oh" as spoken zero, amounts in
  other languages.
- Evidence is redacted (card last 4, OTP fully masked) so the auditor doesn't
  leak PCI data into its own logs.
- Extraction speed: about 2,700 calls/s in a single-threaded sandbox run, against
  a need of roughly 1.2 calls/s average (100k/day). Re-measure on my machine.