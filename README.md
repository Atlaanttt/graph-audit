# Graph-Based Analysis of Document Access Under Dynamic Organizational Relationships

An employee loses a temporary grant to a document. Can the auditor confirm that read access ended? This repository contains the algorithms, synthetic fixtures, recorded decisions and results used to study that question. No production systems or employee records are required. The experiments use a fixed allow-only policy and a known set of potential relationships.

## Reproduce the results

Run from the repository root with Python 3.13.15 on Windows, the environment used for the recorded runs. Use a clean virtual environment. The full replay starts four workers. Keep Python assertions enabled. Git preserves file bytes because recorded hashes and line endings matter.

~~~sh
python -m pip install -r requirements.txt
python -B verify.py --all
~~~

The shorter command `python -B verify.py` checks file hashes and replays the two comparison samples. The full command also rebuilds the small-graph results from recorded local engine decisions and reruns the larger simulations. Neither command starts a server. Use `python -B enumeration/verify.py` for the small graphs alone.

## Where each result comes from

| Paper | Inputs and method | Output |
| --- | --- | --- |
| Table I and Fig. 1 | [Graph generator](simulate.py), [SQLite and path comparison](compare.py), [reference pairs](reference.csv) | [Counts](results/totals.json), [pair decisions](results/pairs.csv), [disclosure trials](results/lookups.csv) |
| Tables II and III | [Masks](enumeration/patterns/check.py), [weights](enumeration/experiments/weights.py) | [Denials](enumeration/experiments/results/denied.csv), [weighted results](enumeration/experiments/results/weights.csv) |
| Tables IV and V and Fig. 2 | [OpenFGA decisions](enumeration/original/results/full_states.json), [two-engine records](enumeration/experiments/recordings), [enumeration](enumeration/original/experiment.py) | [Small graphs](enumeration/experiments/results/small.csv), [rule outcomes](enumeration/original/results/summary.json) |
| Table VI and Fig. 3 | [Edge order](enumeration/nested/design.json), [reachability and certificates](enumeration/nested/analyze.py), [independent check](enumeration/nested/independent.py) | [Per graph](enumeration/nested/results/summary.csv), [gap placements](enumeration/nested/results/two_gaps.csv) |
| Candidate inventory | [Simulation plan](simulation/PLAN.md), [sensitivity test](simulation/inventory.py) | [Inventory results](simulation/results/inventory.csv), [all events](simulation/results/events.csv) |

The local engine recordings use OpenFGA 1.23.1 and Casbin for Python 1.43.0. Capture scripts are included to document how the synthetic decisions were obtained. See the [nested study instructions](enumeration/nested/README.md) for the optional live rerun. No binaries or external field data are distributed. The Amazon feasibility check was excluded from the accuracy analysis.

Download [the Russian interactive demo](Graph_Audit_Demo_RU.html) and open it locally. Its example is seed 0, index 548 in sample A. The [comparison plan](PLAN.md) describes the follow-up study.

## Scope

No Microsoft product was installed or benchmarked. A directory, an operating system access check and an auditor reconstructing a historical decision are different components. An audit layer can consume authorized snapshots from existing systems. The four SQLite queries deliberately vary the information used. Neither an incomplete query nor zero filling stands for Active Directory. Other implementations can also return proofs. No speed, cost, error prevalence, optimality or vendor claim follows.

## Sampling

The full states are fixed synthetic assignments. Only a single document read operation after confirmed deletion is modeled. There is no actual unauthorized access, actual employee or domain data. The results apply to five levels and the 500 potential-route pairs on each graph, not random users or all enterprise data. Each level has 100 groups, and folder membership of a document is known. Assignment rates, closed inventories and monotone grants are strong assumptions. There are no deny rules, cross-domain effects, time mismatches or unlisted routes.

Series A uses the primary corporate sample. reference.csv is the projection of the prior results/events.csv at size 2, levels 5 and index at least 500. The column doc is renamed document. Series B uses the same generator with seeds 20 through 39. Each series includes 20 graphs with 10,000 employees, 500 groups, 5,000 folders and 50,000 documents per graph. The new seeds test replication within the generator, not external validity.

## Data dictionary and calculations

* compare.py function relational contains the SQLite queries. Each query counts distinct pair IDs. The recursive closure and a document or folder grant provide the full binary answer. We also include single-level versions. Full SQL is checked against complete path enumeration and both directions of graph traversal. No advertising comparison is intended.
* results/pairs.csv contains one row per pair. first_doc is first-level membership with direct group grants to the file. first_both adds folder grants. recursive_doc allows nested groups without folder grants. recursive_both includes both features. truth uses the complete post-removal graph. n_paths counts active simple paths. The three masked columns encode 1 for retained, 0 for proven revocation, and ? otherwise. Each proof field has either an active path or a set of verified absent edges meeting all paths. Each is sufficient and inclusion-minimal, not necessarily shortest among cuts. IDs encode membership M(employee.group), nesting H(child.parent), document D(group.document) and folder F(group.folder). The folder-to-document link is implicit. The graph ID and event index identify a specific synthetic row.
* results/graph_results.csv and results/totals.json summarize masks. In A the 284 full-record cases missed by both partial procedures and the 284 retentions unresolved under scattered loss are different sets with 164 shared cases. Neither is a count of Windows errors. Use the mask columns to reconstruct all subsets. batch_min additionally removes redundant supersets before asking for all gaps. The published batch comparison uses all possible path gaps per case.
* results/lookups.csv logs each unresolved pair. Each query reveals one hidden binary evidence item. Compare total fact disclosures with no cross-case reuse. Each adaptive count ending in 32 is summed over 32 shared random orderings, so divide by 32 for mean total across the sample. Each order is used for selecting the next remaining fact at random and also as a tie breaker for the guided strategy. Both stop once a path is complete or every route is blocked. The latter favors shared gaps in inclusion-minimal missing sets and then shorter remaining sets. See functions select and resolve. The realized truth is read only after selection. The example column gives a single guided order. The interactive demo uses a fixed tie order for reproducibility.
* Repeating an event 32 times does not increase the number of independent cases. The comparison counts binary facts, not batches, fees, human review time or API calls. Performing fewer fact checks may still incur more round trips. No general efficiency or optimality claim is supported. A conservative two-bound procedure matches the three-way verdicts and can be extended to extract evidence.
