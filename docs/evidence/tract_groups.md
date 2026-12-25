# Modeling the tract group count K across customer counts

**Status update.** On 2026-11-05 the project selected this rule for method v1. The analysis below preserves the original results and sources. The analysis script and parameter example alone do not establish production integration.

The original study fitted the candidate to existing Amazon station-day statistics. It generated no instances, left the generator unchanged and used no servers. The candidate was designed to accept arbitrary N, including Cus300. At the time of the analysis, it was still under consideration.

## Model and sources

K = 1 + Y, where Y ~ Poisson(λ(N)) and λ(N) = log(1 + exp(a + b·ln(N/100))). All logarithms are natural. Softplus keeps λ strictly positive for finite N, avoiding zero probability for multiple groups observed in a held-out city under the earlier hard threshold. Draw from the Poisson distribution and add 1 without rounding the mean.

Of 521 station-days, the 354 with observed N ∈ [100,2000] entered the fit with equal weight. The source was `all_station_day_tract_groups.csv` in the parent directory of the original analysis, SHA-256 `5b4b3a097123d821cadd0d5a0c38e935caa3c7d6ad5ac663c915d251704192ae`. The [customer profile](../../config/customer_profile.json) contains the released coefficients.

The fit gives a = -3.213676259806 and b = 3.100844600501 for predictor ln(N/100). With ln(N) as the predictor, the intercept becomes -17.493593365415 and the slope remains 3.100844600501.

## Comparison with the hard-threshold model

| Model | Parameters | Mean training NLL | Pooled mean NLL across five city holdouts | Zero-probability observations in holdout |
|---|---:|---:|---:|---:|
| Refit hard-threshold Poisson | 2 | 1.719714 | +∞ | 1 |
| softplus Poisson | 2 | 1.688315 | 1.704395 | 0 |

The comparison reads the saved `shifted_poisson_review.json` for the same source table and cohort. With LA held out, the original model assigned zero probability to one observation with N = 159 and K = 2. Its overall held-out NLL is therefore infinite. That observation remains in the average.

| Held-out metro area | Days | Mean softplus NLL |
|---|---:|---:|
| Austin | 29 | 1.864022 |
| Boston | 50 | 1.512088 |
| Chicago | 89 | 1.737021 |
| Los Angeles | 109 | 1.812629 |
| Seattle | 77 | 1.578225 |

## Integer distribution conditional on N

| N | λ | E[K] | P25/P50/P75 |
|---|---:|---:|---|
| 100 | 0.039421 | 1.039421 | 1/1/1 |
| 200 | 0.296362 | 1.296362 | 1/1/2 |
| 300 | 0.794269 | 1.794269 | 1/2/2 |
| 500 | 1.933222 | 2.933222 | 2/3/4 |
| 1000 | 3.945807 | 4.945807 | 4/5/6 |
| 1500 | 5.189159 | 6.189159 | 5/6/8 |
| 2000 | 6.077920 | 7.077920 | 5/7/9 |

The natural size band 240–360 around Cus300 contains 27 station-days. K values of 1, 2, 3 and 4 occur 7, 16, 3 and 1 times, respectively, with a mean of 1.925926. The band covers a range of N. Its mean and the prediction at exactly N = 300 describe different quantities.

## Scope

The two-parameter change retains a common mapping from N to integer K, removes the hard zero region and gives finite predictive log losses in this city holdout comparison. It retains the Poisson mean-variance constraint Var(K) = E[K] − 1. The comparison does not establish that the model reproduces the concentration seen at sizes such as Cus500. See the [R documentation for the Poisson distribution](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/Poisson.html).

The current calibration covers 100–2000 customers. N > 2000 is outside the supported range. In the source data, K counts the final rook-connected components of tracts with customers. Applying this distribution to K_seed when adjacent seeds are allowed is a transfer assumption. Report K_geo after generation separately.

The original analysis used `/private/tmp/evrptw_stage1_remediation_env/bin/python review_continuous_count.py`.
