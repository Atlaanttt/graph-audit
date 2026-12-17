# Corporate-scale graph extension | 16 December 2026

This is a local exploratory protocol fixed before the new simulations, following the six-template experiment. No public preregistration. Do not merge synthetic trials with the previous enumeration or with field evidence.

## Question and design

For one employee S and one document T, assume one verified temporary direct grant before and its removal as the only event. The direct grant makes the initial decision true. Evaluate residual read permission after removal, independently for every pair. Include positive group inheritance and one known containing folder per ten documents. Closed inventory of optional facts, fixed snapshot, monotone permissions, no explicit deny, stale exports, unlisted edges, or time rules. No claim about specific companies.

Cross three sizes (employees, groups, documents) of (100,20,500), (1000,100,5000) and (10000,500,50000) with 2, 5 and 10 group levels and 20 seeds per cell. This is a balanced layered design. The layer count is a maximum, not the length of every active path. Holding group count fixed changes layer widths. Depth comparisons are descriptive. Compare loss modes on identical graphs and queries.

Each employee has two distinct candidate entry groups in the first layer, one present plus a second with probability 0.25. Each nonfinal group has two distinct possible parents one level above, present with probabilities 0.80 and 0.20. Each folder has two candidate grants, one present plus a second with probability 0.10. Each document has two candidate grants, present with probabilities 0.45 and 0.05. Grant groups are chosen from the entire group set. All probabilities and source sizes are design choices. Outside the inventory facts are known absent. An auditor may not use the generator probabilities, order, quotas or guaranteed positives to infer missing facts. The exact audit concerns arbitrary binary completions of the masked inventory.

Sample without replacement 500 distinct uniform employee and document pairs per graph, then 500 more distinct pairs conditional on at least one structural route in the inventory ignoring status. Draw the second sample by uniform rejection excluding the first sample. Compare separately. No outcome-based balancing. Identical ordered pairs across loss conditions, no resampling for the state of access.

## Missing evidence

Four sources are M employee membership, H group inheritance, F folder grants and D document grants. Each candidate row is a positive or a confirmed negative. An unknown is neither. At 5, 10, 20, 30 and 50 percent remove the same number of facts per source (round to nearest) for scattered and clustered losses. Scattered uses a uniform row permutation, clustered uses a common random group priority across sources and random order within each group. The owner is the employee's entry group for M, the child group for H and the grantee group for F and D. Loss budgets are nested within a mechanism. Hide complete M, H, F, D separately and F plus D jointly, in addition to an intact control. This is an outage experiment on candidate records, not random deletion of active permissions.

## Evaluation

Primary comparison: large, five levels, structural sample, 20 percent scattered versus clustered. Other rates, sizes and depths are planned sensitivity comparisons. Report true post-removal denials certified, actual retained permissions certified, total coverage, unresolved and unsupported revocations from treating unknown as absent. Aggregate numerator and denominator within each cell. Report between-seed variation and paired differences. No pooling of different workloads. Full ground truth by forward reachability. Independently check lower, upper and complete decisions by backward reachability. A false conclusion or monotonicity failure stops the analysis. Confirm the no-loss baseline and compare a subset to exhaustive completions.

For the first ten unresolved structural events per graph at each of 20 and 50 percent in each mechanism, identify relevant missing positions by exact path witnesses, comparing to the set on any possible path. A position is influential if two unrestricted completions differ only there and change access. Report the size of this subsample, positions, and cases with redundant requests. Independently enumerate completions for tractable cases. Do not interpret flags as time saved. No live enterprise, performance, or field-prevalence claim. The large simulation uses independent graph calculations, distinct from the previous small live engine tests.
