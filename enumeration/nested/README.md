# Graph extension | December 2026

The local PLAN.md and design.json were recorded before live capture. Each JSONL header contains both hashes and software metadata. The two-gap interaction decomposition in pair_check.py was developed during the experiment and is exploratory. It appears in the interactive report, separate from the manuscript. related.json lists the two background DOI records checked via Crossref. Neither of those records is a measurement of our model.

All eight edges are independently optional. In each two-letter code the first vertex points to the second. S is the employee, T the document, and all other letters are groups. The bit order in each row follows design.json. Nested membership propagates upward. The OpenFGA relation uses team members as possible members of other teams. Casbin uses group inheritance and a direct read policy. We tested local synthetic data only. The cycle is one stress case. We do not generalize engine behavior to arbitrary policies or depth.

1. From the enumeration directory run python -B verify.py for an offline replay of the full study. To rerun just this extension from nested, use the following in order in a fresh output directory.

    python -B analyze.py check
    python -B independent.py check/two_gaps.csv
    python -B pair_check.py check
    python -B report.py local_report.html

The HTML builder uses archived results. Compare the reconstructed CSVs in check to results. independent.py does not use engine logs, path enumeration or the auditor. It uses transitive closure, grouping all complete states for each two-gap mask. analyze.py compares both runs, all engine snapshots and effective decisions to graph traversal. It checks path and cut certificates against all subsets of visible facts, and checks relevance using all compatible pairs differing in exactly one bit.

2. For a live repeat, make a fresh copy with the scripts, PLAN.md, design.json, flat_reference.csv and roles.conf. Use Python with casbin 1.43.0 and simpleeval 1.0.8. Supply the path to the Windows OpenFGA 1.23.1 executable matching the captured SHA-256. Commands create new files and refuse to overwrite logs. Each run uses a new local in-memory server, one store per case, and fresh enforcers.

    python -B capture.py PATH_TO_OPENFGA run1.jsonl
    python -B capture.py PATH_TO_OPENFGA run2.jsonl

3. Source mapping

* summary.csv and proof_sizes.csv provide Table VI and minimum proof sizes. The control row flat is not a new topology. Counts in Table VI include complete views. The two copies of each run are verification, not more observations.
* methods.csv records counts by method. Needless deferrals are included in unresolved. masks.csv includes every mask. In masks a one denotes an unknown. M is employee membership, H group inclusion and G a document grant. two_gaps.csv restricts the results to 28 masks per graph. Use series with SA+AC, SA+BC and SA+CD for Figure 3. Keep the 64 views separate from the 207 denied states. Each of 64 views admits four completions.
* views.csv contains the answer, one minimum proof for conclusive cases, and the relevant and extra unknowns for unresolved cases. Extra means a gap belongs to a possible simple path but cannot change the decision alone in any compatible pair. It does not count decision errors. See series, 111?110?.
* interaction.csv counts individual pivotal assignments, conjunctions, disjunctions and projections for all two-gap masks. The square argument in the report assumes positive monotone reachability and equal weights. This is not a frequency estimate or a priority claim. The method enumerates simple paths and cuts and can be expensive for larger graphs.
