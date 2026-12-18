# Graph-Based Analysis of Document Access Under Dynamic Organizational Relationships

A temporary grant has been removed. The audit reports whether an employee can still read a document, whether all routes are blocked or whether evidence is missing. This repository contains the simulation code, synthetic test inputs, recorded authorization decisions and reproducible tables.

## IEEE DG 2027

This repository accompanies our paper prepared for the [2027 IEEE 4th International Student Conference on Digital Generation](https://sc.astanait.edu.kz/) (IEEE DG 2027), scheduled for February 24-26, 2027, in Astana, Kazakhstan.

The paper cites [commit `461ba1a`](https://github.com/Atlaanttt/graph-audit/tree/461ba1a2a5470d543a68a9b8da9dc4cc0d453522). That revision contains the code, synthetic data and recorded authorization decisions used to produce Tables I through VI.

We thank [CORE](https://github.com/core-aitu) for supporting our participation in IEEE DG 2027.

## Reproduce the results

[All six tables as data](tables.json) · [Per-graph counts](validation/by_graph.csv) · [Mask definitions](enumeration/nested/design.json) · [One decision per row](results/pairs.csv)

Run these commands from the repository root. The first command needs only the Python standard library. For the full replay, use a clean environment with Python 3.13.15 on Windows, NumPy 2.5.3 and NetworkX 3.7. Keep assertions enabled. The simulation starts four workers.

~~~sh
python -B paper_tables.py
python -m pip install -r requirements.txt
python -B verify.py --all
~~~

The full replay rebuilds results from archived engine decisions and reruns the larger simulations. No service or cloud account is required. A shorter run with `python -B verify.py` checks the manifest, runs both five-level samples, rebuilds the demo, repeats the secondary analysis and compares all table cells. Use `python -B enumeration/verify.py` for the enumeration alone. The original inputs retain their exact bytes. Hashes check file integrity.

| Result | Method and inputs | Records to inspect |
| --- | --- | --- |
| Fig. 1 and complete access | [Generator](simulate.py), [SQLite and path queries](compare.py) | [Pairs](results/pairs.csv), series A, seed 0, index 548. The path ends in a folder grant. Folder inheritance is implicit. |
| Table I | [Independent traversal and resampling](audit_tables.py) | [Totals](validation/summary.csv), [resampling](validation/graph_bootstrap.csv), [disclosures](results/lookups.csv) |
| Tables II and III | [Masks](enumeration/patterns/check.py), [weights](enumeration/experiments/weights.py) | [Per-mask results](enumeration/patterns/results/masks.csv), [denials](enumeration/experiments/results/denied.csv), [weighted results](enumeration/experiments/results/weights.csv) |
| Tables IV and V, Fig. 2 | [OpenFGA decisions](enumeration/original/results/full_states.json), [engine logs](enumeration/experiments/recordings), [enumeration](enumeration/original/experiment.py) | [Small graphs](enumeration/experiments/results/small.csv), [two-group views](enumeration/original/results/views_2.csv), [rule outcomes](enumeration/original/results/summary.json) |
| Table VI and Fig. 3 | [Templates](enumeration/nested/design.json), [reachability](enumeration/nested/analyze.py), [independent test](enumeration/nested/independent.py) | [Per graph](enumeration/nested/results/summary.csv), [gap pairs](enumeration/nested/results/two_gaps.csv) |
| Inventory checks | [Candidate sensitivity](simulation/inventory.py), [fixed losses](simulation/fixed.py) | [Expanded inventory](simulation/results/inventory.csv), [fixed losses](simulation/results/fixed.csv), [omitted group](enumeration/patterns/results/omitted_team.csv) |

The offline replay reads local records from OpenFGA 1.23.1 and Casbin for Python 1.43.0. [Optional capture instructions](enumeration/nested/README.md) explain how those decisions were obtained. No executables, production credentials or employee records are distributed. The [interactive example in Russian](Graph_Audit_Demo_RU.html) runs locally after download.

## Interpretation

The four SQLite variants change which links the query can use. The recursive query with folder inheritance and the graph traversal agree with complete evidence. The two extreme graphs also recover the exact decision with partial evidence. Timing, staffing, incident rates and comparisons with commercial products are outside the experiment.

### Sampling

Each generated graph has 10,000 employees, 500 groups in five layers, 5,000 folders and 50,000 documents in the main comparison. The primary sample contains 500 distinct employee and document pairs with a candidate route per graph. The separate uniform sample is drawn first. Seeds 0 through 19 form A and 20 through 39 form B. Both use the same generator. Each candidate relation is binary. The auditor can see the candidate inventory but cannot infer missing bits from generator slot order or activation probabilities.

[The comparison plan](PLAN.md) describes the earlier analysis. [The simulation plan](simulation/PLAN.md) covers the full size and depth grid for A. The membership outage comparison, independent set-based traversal and graph bootstrap are secondary analyses. Series A was inspected before these checks were extended to B. Neither series represents field data.

### Table I and robustness checks

The main sample is labelled `route`. The order of missing facts is random for `scattered` and grouped by a shared random ordering of group identifiers for `cluster`. Each mask removes the stated fraction of candidate bits separately in each of the four sources, including zeroes. An outage removes every fact in the indicated source only. M represents employee memberships, H group nesting, F folder grants and D direct group grants on files. FD removes both grant sources. Outages have a different budget from percentage masks.

In each five-level graph, a 20% mask hides 4,000 memberships, 160 nesting records, 2,000 folder grants and 20,000 document grants. This totals 26,160 hidden facts per graph. Losing the entire membership source hides 20,000 facts. The script checks these counts on every graph. For a matched test of placement, use Tables II and III. Each two-gap mask in those tables hides one membership and one grant.

* Coverage equals (confirmed retentions + confirmed denials) / all cases.
* Retention confirmation equals confirmed retentions / all full-state allowances.
* Denial confirmation equals confirmed denials / all full-state denials.
* The gap is denial confirmation minus retention confirmation in percentage points. The counts in Table I use the full-state denominators. An unresolved case is a deferral.

For a separate replay, run `python -B audit_tables.py new_checks` with a new directory name. The script shares the generator and masks with the main study, uses explicit set traversal, checks every primary decision against the recorded pairs and checks all A cell counts against the simulation archive. It evaluates eight settings on the same pairs within each series. It draws 10,000 samples of 20 whole graphs with replacement per series using NumPy seed 20261217. Each sample pools the counts before computing rates. Matched contrasts reuse the same graph indices. The 2.5th and 97.5th percentiles describe sensitivity to the graph sample under the generator. They are not bounds on performance in an organization.

### Original comparison files

The first 10,000 rows in [pairs.csv](results/pairs.csv) use the same cases as [reference.csv](reference.csv), a projection of [events.csv](simulation/results/events.csv) with size 2, five levels and indices 500 through 999. The column doc is renamed document. [Totals](results/totals.json) and [per-graph records](results/graph_results.csv) preserve the original complete-query and adaptive comparisons.

## Data dictionary and calculations

* compare.py function relational contains the SQLite queries. Each query counts distinct pair IDs. The recursive closure and a document or folder grant provide the full binary answer. We also include single-level versions. Full SQL is checked against complete path enumeration and both directions of graph traversal. No advertising comparison is intended.
* results/pairs.csv contains one row per pair. first_doc is first-level membership with direct group grants to the file. first_both adds folder grants. recursive_doc allows nested groups without folder grants. recursive_both includes both features. truth uses the complete post-removal graph. n_paths counts active simple paths. The three masked columns encode 1 for retained, 0 for proven revocation, and ? otherwise. Each proof field has either an active path or a set of verified absent edges meeting all paths. Each is sufficient and inclusion-minimal, not necessarily shortest among cuts. IDs encode membership M(employee.group), nesting H(child.parent), document D(group.document) and folder F(group.folder). The folder-to-document link is implicit. The graph ID and event index identify a specific synthetic row.
* results/graph_results.csv and results/totals.json summarize masks. In A the 284 full-record cases missed by both partial procedures and the 284 retentions unresolved under scattered loss are different sets with 164 shared cases. Neither is a count of Windows errors. Use the mask columns to reconstruct all subsets. batch_min additionally removes redundant supersets before asking for all gaps. The published batch comparison uses all possible path gaps per case.
* results/lookups.csv logs each unresolved pair. Each query reveals one hidden binary evidence item. Compare total fact disclosures with no cross-case reuse. Each adaptive count ending in 32 is summed over 32 shared random orderings, so divide by 32 for mean total across the sample. Each order is used for selecting the next remaining fact at random and also as a tie breaker for the guided strategy. Both stop once a path is complete or every route is blocked. The latter favors shared gaps in inclusion-minimal missing sets and then shorter remaining sets. See functions select and resolve. The realized truth is read only after selection. The example column gives a single guided order. The interactive demo uses a fixed tie order for reproducibility.
* Repeating an event 32 times does not increase the number of independent cases. The comparison counts binary facts, not batches, fees, human review time or API calls. Performing fewer fact checks may still incur more round trips. No general efficiency or optimality claim is supported. A conservative two-bound procedure matches the three-way verdicts and can be extended to extract evidence.
