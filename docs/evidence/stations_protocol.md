# Paired comparison of charging station budgets in development cities

The comparison used frozen local r1 inputs for Philadelphia, Fort Worth and Chicago. Remote customers and budgets were defined before reviewing station selections. All four sizes used the same three depots in each city, each from a different Census block group. First, retain r1 depots with enough independent seeds at all four sizes. Choose the depot closest to the mean coordinates of eligible depots. Then choose two more in succession, each maximizing its minimum distance to the selected depots. For each depot and size, take the first successful customer footprints in the original draw order. Use three for Cus100 and two for each larger size. Run greedy station selection once per footprint from the entire city pool. Evaluate each budget using a prefix of that same ordering.

| Customers | Footprints per city | Paired station budgets | Provisional budget before testing |
|---:|---:|---|---:|
| 100 | 9 | 5, 10, 20 | 5 |
| 500 | 6 | 20, 30, 40 | 30 |
| 1000 | 6 | 20, 30, 40 | 30 |
| 2000 | 6 | 40, 50, 60 | 50 |

Archived development-city samples supplied the customer footprints. The original tract eligibility rules used an earlier road network. Each customer list was linked again using r1 residential footprints and road access. Where linkage failed, conditional Bernoulli sampling filled the shortfall from positive-unit residential buildings in the original tract. Each instance records the replacement count and final location IDs. All three budgets for a footprint share the customers, depot, physical candidate stations and weekday road costs. The comparison evaluates station selection alone. It excludes order windows, full-day routes and neural model training.

## Metrics

- Build a minimum spanning tree on the depot and all customers. Weight each edge by the arithmetic mean of the shortest road distances in both directions. Score each direction separately. The combined cost averages two components after min-max normalization over the full station pool. The components are detour distance in kilometers and extra driving time plus charging time. Estimate the energy to replenish from consumption between the origin of the directed edge and the station, using that station's effective power.
- Define remote customers as the farthest 10% in each instance by directed road distance from the depot. Evaluate directed tree edges leaving those customers. Measure how often the selected stations retain the full pool's minimum combined cost, allowing ties. For a holdout check, evaluate the edge from each customer to its nearest non-tree neighbor. Also recompute coverage over the full tree for a fixed 20 kWh charge with the original station order.
- Compute retention within each instance and average instances equally. Report the number of footprints with misses, missed directions and affected remote customers. For missed Cus100 directions, record the best stations in the full and budgeted pools, extra road kilometers and extra minutes of driving plus charging. Use signed differences for both components to preserve trade-offs such as a shorter but slower detour.
- The full-pool score is a station selection reference. A route may use no charging on a direction that matches this score. A gap for one direction alone cannot establish a worse complete route.

## Reproduction

Use the unpacked Stage 1 r1 code and each city's roads, speeds, depots, charging and customer_inputs/geometry components. The commands below ran in the original analysis workspace using the maojie Python environment. The plan for each city lists the preselected depots, block groups (BG), draws and seeds. Each instance JSON contains final customer IDs, station order and results by budget. Footprints are saved independently. An existing output with the same selection list is reused. Choose a new output directory for an independent run.

```sh
python analysis/charging_budget_multicity/run.py "$R1_ROOT" philadelphia --scratch "$LOCAL_SCRATCH"
python analysis/charging_budget_multicity/run.py "$R1_ROOT" fort-worth --scratch "$LOCAL_SCRATCH"
python analysis/charging_budget_multicity/run.py "$R1_ROOT" chicago --scratch "$LOCAL_SCRATCH"
python analysis/charging_budget_multicity/summarize.py
python analysis/charging_budget_multicity/plot.py
```

The local run restored the required r1 components for all three cities, checked the SHA-256 digests of road source files and verified the available depot and physical station counts. It used locally rebuilt binary tables. The input_index.json file retains digests for local components and the original receipts. Some temporary GraphML files were losslessly compressed with gzip after computation. Decompress them before linking new endpoints from that directory. Weekday shortest-path matrices were computed by source row and checked against the native router on sampled rows in each instance. An earlier check reproduced the station order and all four coverage metrics for all four Dallas sizes.

## Additional Cus100 comparison for disconnected areas

All 27 Cus100 footprints in the main sample had one geographically connected component. Among 720 archived Cus100 footprints in the three cities, select every footprint with K_geo greater than 1 and check whether its original depot remains eligible in r1. Of 25 such footprints, 23 could be linked. The other two remain in disconnected/eligibility.csv. Apply the same customer road linkage, station selection and metrics to those 23 cases. Report them separately to test spatially disconnected areas and exclude them from the main sample mean. Add --disconnected to run.py and summarize.py to reproduce this comparison.
