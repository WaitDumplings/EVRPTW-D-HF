# One common p or two housing-specific probabilities? A grouped holdout comparison

On 2026-11-17, the analysis ran locally on cached analytical estimates from the Amazon data. It used no servers, generated no new orders or instances and left the canonical method and profile unchanged. The research findings and deployment choice are recorded separately.

## Findings

**The main holdouts support a single scalar p. They provide little evidence for requiring separate house and apartment parameters.**

- Within-city day holdout gave W1 = .053120 for a local scalar and .054690 for two local parameters. The difference (two minus one) was .001570 with a paired 95% interval of [-.011081,.008504]. The two-parameter model showed no consistent advantage.
- Leave-one-city-out (LOCO) evaluation gave .069691 for a shared scalar and .105112 for a shared pair. The difference was .035421 with interval [.001141,.044191]. All five training folds selected p = .03 for the scalar.
- Station holdout gave a different result. The two local parameters beat the local scalar on the full nine-value scalar grid. Restricting the scalar to the same candidate values as the pair produced a pooled interval spanning 0. The sections below discuss BOS and other local results and their implications for deployment.

**A single parameter per city still allows different cities to use different values.** In LA, local scalar calibration improved both cross-day and cross-station performance. After reviewing the results and discussing them with Claude (Opus 5.5), the project chose the full-training local scalar where Amazon data cover the same city and the pooled reference .03 elsewhere. Among the 11 release cities, LA uses .05, Chicago uses .03 and the other nine use .03. All location types, including unknown, share the city's p. This hybrid policy was selected after the analysis and has yet to receive independent validation.

## Fixed cohort, models and scoring

The analysis reused the 324 station-days from the original p diagnostic that met N ≥ 500 and supported positive model quotas (AUS 25, BOS 45, CHI 93, LA 83, SEA 78). It fixed the observed tracts for each day, residential unit counts and use_type, N, mu = 1.4, positive quotas and the within-tract conditional Bernoulli (CB) law. All 18 configurations used exactly the same days.

| Model family | Values tested | Unknown use |
|---|---|---|
| One common scalar p | .003/.005/.01/.02/.03/.05/.06/.08/.1 | Same p as other locations |
| Two housing-specific parameters | Each of p_house and p_apartments takes .02/.03/.05, giving 9 pairs | Fixed at .03 |
| Matched-grid sensitivity check | Scalar restricted to .02/.03/.05 | Same p as other locations |

The two main families are not strictly nested. A scalar p = .05 also changes unknown locations, while the pair (.05,.05) keeps unknown at .03. The comparison evaluates predictive model families. It cannot establish a causal effect of housing type.

Training and testing pool CDFs before computing the full Wasserstein-1 distance (W1). The observed CDF uses the number of valid successful stop bundles B_j as weights. The model CDF uses the expected number of selected locations N_j from the exact CB marginals. Each side keeps its own B or N weights without averaging daily W1 scores. The largest observed bundle contains 113 parcels. The analytical mean accounts for the model's CDF tail beyond this range without truncation.

Shared rules pool CDFs separately within each training city and minimize the equally weighted mean W1 across those cities. Local rules pool only the city's training days. Testing pools CDFs within each fold-city or station cell, averages cells within each city and then weights cities equally. All protocols select parameters using training data only. Test bundle distributions remain excluded from selection.

### Three protocols

1. **Within-city day holdout.** Rank station-days within each city by a fixed SHA-256 ordering and distribute them round-robin across 5 folds. Keep all routes and records from a day together. Training excludes the entire test day, yielding 25 fold-city test cells.
2. **Within-city station holdout.** Hold out a whole station. Fit local parameters on the city's other stations and shared parameters on all remaining stations. AUS has only one station, so the test macro-average covers 16 stations across four cities (BOS, CHI, LA and SEA). AUS can still contribute to training the shared rule.
3. **Leave one city out (LOCO).** Hold out an entire metro area, choose shared parameters on the other four and pool scores in the fifth. No local p or Dirichlet prediction is assigned to the unseen city.

Report shared and city-specific rules separately. A city's best local training score cannot stand in for a LOCO result. The cached unit model, mu, p grid and physical support set remain fixed. This retrospective grouped cross-validation covers existing model components. External validation of the entire residential model and all hyperparameters would require a separate study.

## Main holdout results and uncertainty

| Protocol and parameter strategy | One p, W1 | Two p, W1 | Two minus one | Paired 95% interval |
|---|---:|---:|---:|---:|
| Within-city 5-fold, local fit | .053120 | .054690 | +.001570 | [-.011081,.008504] |
| Within-city 5-fold, shared fit | .082505 | .081335 | −.001170 | [-.010769,.006932] |
| Station holdout, local fit | .173770 | .148464 | −.025307 | [-.036433,−.008298] |
| Station holdout, local fit, matched scalar grid | .157026 | .148464 | −.008562 | [-.018527,.005354] |
| Station holdout, shared fit | .144041 | .153504 | +.009463 | [-.034795,.013380] |
| LOCO, shared fit | .069691 | .105112 | +.035421 | [.001141,.044191] |

The matched scalar grid gave the same point estimates as the nine-value grid for day holdout and LOCO. Station holdout was more sensitive to extreme scalar candidates and is shown separately.

Each protocol used 1,000 paired station-day bootstrap replicates. Within each fixed city/fold, city/station or city stratum, observed and model days used the same resampling counts. Each replicate reselected p on training data and then computed pooled test W1. The bootstrap reused the orders and CB calculations. Intervals capture parameter selection and daily sampling variation conditional on the fixed folds, available cities and stations, unit model, mu and candidate grid. They do not predict a population of new cities or describe a separate bootstrap at a permanently fixed p. `bootstrap_fraction_below_zero` reports a descriptive fraction and does not measure statistical significance.

### Within-city day holdout

| City | Held-out W1, local scalar | Held-out W1, local pair | 95% interval for pair minus scalar |
|---|---:|---:|---|
| AUS | .055611 | .055574 | [-.005366,.041252] |
| BOS | .057173 | .068392 | [-.026537,.015957] |
| CHI | .033944 | .040537 | [-.020046,.015761] |
| LA | .076507 | .069911 | [-.032447,.007241] |
| SEA | .042367 | .039034 | [-.022787,.018423] |

LA's pair had a better point estimate, but the interval crossed 0. In CHI the pair selected (.02,.02) on one training fold and produced a large test W1. Reporting only the full-sample optimum (.05,.03) for CHI would hide this selection instability.

### Conflicting evidence from station holdout

The local pair outperformed the local scalar on the broad grid, particularly in BOS. On some training station sets the scalar selected .005 or .06 and overfit. On the common grid {.02,.03,.05}, the overall interval for the two-parameter advantage crossed 0. BOS still showed a local cross-station improvement but performed worse on day holdout, so the housing effect was inconsistent. In LA the pair performed worse than the restricted scalar (pair minus scalar = .021292, interval [.010955,.024999]).

The decision to simplify to one p draws mainly on the day holdout, LOCO and grid sensitivity results. The station transfer tests give mixed evidence about using a single value everywhere.

## Scalar values and deployment

Selecting a scalar again on the full training cohort gave the following results.

| Reference city | Common p including unknown locations | Local training W1 |
|---|---:|---:|
| AUS | .03 | .020781 |
| BOS | .03 | .040812 |
| CHI | .03 | .026727 |
| LA | .05 | .076234 |
| SEA | .03 | .036065 |

The table reports **full-training parameter selection**. Held-out scores appear above. All 5 within-city day folds selected the same scalar as full training for their respective cities. All five LOCO folds selected the shared p = .03, supporting it as a conditional reference default where local Amazon calibration is unavailable.

Station holdout provides separate evidence for a new depot. The following differences subtract the shared strategy's score from the local strategy's score.

| City in station holdout | Difference on the nine-value scalar grid | 95% interval |
|---|---:|---|
| BOS | +.075545 | [.046897,.083187] |
| CHI | +.043855 | [.023043,.072765] |
| LA | −.049002 | [−.083987,−.027701] |
| SEA | +.048519 | [.024331,.051782] |

New stations generally favored shared parameters, mainly because local selection overfit in BOS, CHI and SEA. LA showed the opposite pattern. Restricting the scalar to the matched grid gave an overall local-minus-shared difference of .012985 with interval [.002655,.021307]. LA still had −.089153 with interval [−.100957,−.068209]. The shared rule chose .03 in all 16 station folds. The restricted LA rule chose .05 in all six local station folds.

The review considered two deployment options.

- Use .03 in all 11 cities. This minimizes city exceptions and follows LOCO and the overall new-station result, at the cost of LA's observed calibration gain.
- Use a single scalar within each city, with LA at .05 and the remaining release cities at .03. This avoids relying on house, apartment or unknown classifications and retains the evidence for new stations in LA. The calibrated p cannot be interpreted as an observed household purchase rate.

The main cross-validation design remained unchanged. A post hoc **exploratory** reaggregation tested a hybrid with local adaptation only for LA and shared values elsewhere. In `deployment_reaggregation.csv` the station holdout macro difference is −.012250 with interval [−.020997,−.006925]. On the matched grid it is −.022288 with interval [−.025239,−.017052]. This calculation reuses scores from the original bootstrap selection rules. It neither reruns fixed p = .03/.05 trials nor constitutes a prespecified primary test.

**The final choice was a single scalar per city, with .05 for LA and .03 for all other release cities.** For an unseen city, .03 minimized the equally weighted mean training CDF-W1 across the five reference cities among the scalar candidates. The method neither averages the five optimal p values nor samples from a Dirichlet interpolation. This record documents the choice and its limits. It left the canonical profile unchanged.

## Sources, validation and computation

The original analysis supplied `conditional_selected_unit_histogram.csv` (scalar model quotas), the tagged `selected_unit_histogram.csv`, the list of 324 eligible days and `donor_daily_counts.csv`. The original analytical order model produced 2,997 (u,p) kernels, yielding a cache of 18 × 324 daily CDFs and exact means.

Across the 90 city and configuration combinations, reconstructed full-training W1 scores differed from saved scores by at most 1.95e−13. This checks the weights, membership, quotas and full tails. A separate agent independently recomputed parameter selection and pooled test W1 for all four strategies in CHI fold 0 without the Comparison class. The maximum discrepancy from the results table was 9.83e−15.

Rebuilding the cache took 3.55 seconds. All three protocols, including 1,000 bootstrap replicates per protocol, took 2.99 seconds in total. Calculations used existing analytical expectations without generating orders, drawing customers or contacting servers. The cache and comparison manifests retain package versions and SHA-256 digests for inputs and scripts. The original files were unchanged.

## Reproduction commands and files in the original analysis workspace

```bash
python analysis/customer_activation_comparison_20261117/p/build_daily_cdf_cache.py
python analysis/customer_activation_comparison_20261117/p/compare_p_policies.py --bootstrap 1000 --batch 100
python analysis/customer_activation_comparison_20261117/p/reaggregate_deployment.py
```

- `cache_manifest.json` and `cache_pooled_score_checks.csv` bind inputs and verify 90 configurations.
- `fixed_day_folds.csv` contains the full set of 324 days and their fixed folds.
- `heldout_scores.csv` gives scores by protocol, strategy and city.
- `fold_choices_and_scores.csv` gives each held-out cell's training-only choice and test score.
- `bootstrap_intervals.csv` and `bootstrap_scores.npz` contain paired intervals and all replicate scores.
- `full_cohort_training_choices.csv` records final training choices only. It contains no held-out performance estimates.
- `deployment_reaggregation.csv` separates the additional deployment comparison and post hoc LA hybrid from the primary tests.
- `comparison_manifest.json` records scoring, grouping, bootstrap assumptions and timing.

This analysis evaluates parcel count predictions conditional on observed footprints and the existing residential proxy. It does not directly validate the new frontier's spatial distribution, actual daily household purchase rates or complete depot-days. The earlier Dirichlet interpolation policy was outside the evaluation. The shared two-parameter results therefore provide no direct test of that policy.
