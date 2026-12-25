# Additional comparison of fixed and empirical candidate multipliers

One reference task consists of one public route or the union of all published routes for the same station and day. When only one route is available, count it once. N counts distinct locations with successful deliveries after coordinate deduplication. M counts all reconstructed residential candidate locations in the TIGER/Line 2025 tracts containing those deliveries. Each task contributes one ratio R = M/N.

The original eligibility rules require 100 ≤ N ≤ 2000, M ≥ N, at least one residential candidate in every occupied tract and at most N occupied tracts. Eligible tasks within each public station-day share a total weight of 1 equally. The sample contains 5,685 tasks from 513 station-days. With these weights, the 10th, 50th and 90th percentiles of R are 18.87, 39.58 and 62.95. Rounding the full-sample median gives 40.

Compare predictive distributions for the candidate budget using the continuous ranked probability score (CRPS) for out-of-fold log M with the same station-day weights. Lower scores are better. A fixed multiplier gives a point mass with score $|\ln(M/N)-\ln(R_{\mathrm{fixed}})|$ per task. The empirical distribution and original location-scale model reuse their original out-of-fold scores. Recomputing the weighted median on each training fold also tests a deterministic multiplier estimated only from training data.

| Holdout | Fixed 40 | Training-fold median | Empirical distribution of R | Original location-scale model |
|---|---:|---:|---:|---:|
| One metro area | 0.410119 | 0.413967 | 0.313060 | 0.314281 |
| One station | 0.410119 | 0.414589 | 0.314316 | 0.314513 |

The training medians by held-out metro area were AUS 40.05, BOS 40.27, CHI 39.06, LA 40.60 and SEA 38.28.

The fixed value of 40 and the training-fold median were added as point forecasts after reviewing the original results. The prespecified primary comparison was between the two distribution models under metro holdout. These scores measure the number of candidate locations inside published route footprints. Generated spatial extent, road distance and the distribution conditional on depot capacity require separate evaluation.

## Reproduce the comparison

The original analysis ran `python compare_constant_r.py` with NumPy and pandas. This repository records the input and output hashes below. Reproduction requires the original analysis files. The source manifest records SHA-256 digests for the Amazon inputs, tract-level residential supply and original spatial crosswalk files. The table below identifies the files used in this calculation.

| File | SHA-256 |
|---|---|
| `compare_constant_r.py` | `b9c5e521de1e2a5e984821917501f0a70fec64cccdb692e3c6c011f3d2a769a3` |
| `reference_manifest.json` | `02e551a3216159cfb9b1f3e17bec28f6ccb67967ba3c069dd9865c1aa1896c00` |
| `reference_tasks.csv` | `7cfc8ce498a8f17281411fcd884f3968953cead308786bfe43ac30af32d9fa97` |
| `mass_comparison.json` | `7b030446e4f4e26b85b673cae2d03c375d56360b382d7b335d2889d2f31debe3` |
| `oof_mass_comparison_metro.csv` | `896aeedae8cd079c236ef5b73ee058464bfbeab9c348eef8cf0102a9461e6637` |
| `oof_mass_comparison_station.csv` | `bce80e822f8e14b097e5cff7d8246b97dc6963a27a2112993a5f2265a2d31f23` |
