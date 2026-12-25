# Can expected residential activity alone guide nominations within each group?

Both proposals keep the original second step. Each group nominates one adjacent, reachable, unassigned tract. After deduplicating the nominations, draw one tract in proportion to $W_t$. Here $W_t=\sum_{i\in t}\pi_i$ and $\pi_i=1-(1-p)^{u_i}$. Before conditioning on the final customer count, $W_t$ is the expected number of residential locations with orders in tract t. Uniform nominations give each eligible neighbor an equal chance. Weighted nominations divide the tract's $W_t$ by the total weight of the group's frontier. If only one group can nominate, its first step determines the outcome. With multiple groups, higher-weight tracts may benefit at both steps. Final probabilities depend on the other nominations.

## Footprints on different days with the same starting point

The analysis reuses 217 Amazon route pairs from different days, matched on station, day type, size band, inferred starting point and other criteria. Each route's budget equals the candidate count in its observed footprint. The table averages within stations first, then weights stations equally within each city. Overlap is the size of the intersection of two tract sets divided by the size of their union.

| Within-group nomination rule | Chicago | Los Angeles |
|---|---:|---:|
| Observed overlap across days | 70.1% | 68.2% |
| Nearest neighbor to a fixed center | 81.5% | 78.1% |
| Road travel time with a 15-second half-life | 71.9% | 68.8% |
| Uniform draw from the eligible frontier | 28.1% | 28.7% |
| Draw proportional to $W_t$ from the eligible frontier | 31.3% | 31.8% |
| Randomly choose a selected tract with room to expand, then nominate its eligible neighbor nearest to the fixed group center | 58.2% | 61.6% |

Of 236 distinct source routes, 234 had one inferred starting point. The pairs therefore mainly test within-group nominations. They cover 80–190 delivery locations. Road times use the archived weekday costs between representative tract points. The same pairs informed the choice of 15 seconds. The final row tests an additional rule with no new parameters. If a selected tract has only one eligible neighbor, that neighbor is nominated automatically when the tract is drawn.

## Controlled comparison across ten cities

The experiment covers ten development cities, five sizes and eight archived tasks per combination, with 32 repetitions per task and rule. All rules use the same depot, starting points, $N$, candidate budget and random numbers. Of the 80 Cus100 tasks, 73 had one starting point. Span is the largest planar distance between tract representative points. The mean weight of added tracts counts each actual addition. All 64,000 simulated footprints contained at least $N$ candidate locations. Replaying the nearest-neighbor and 15-second rules reproduced all prior per-slot metrics and pairwise overlaps.

| Cus100 nomination rule | Mean tracts | Mean span (km) | Mean $W_t$ of added tracts |
|---|---:|---:|---:|
| Nearest neighbor | 8.56 | 3.82 | 29.88 |
| 15 seconds | 8.49 | 3.84 | 29.98 |
| Uniform | 7.72 | 5.16 | 30.27 |
| Proportional to $W_t$ | 6.73 | 4.62 | 36.72 |
| Random expandable tract, then nearest neighbor | 8.06 | 3.98 | 30.37 |

Weighting nominations by $W_t$ selected tracts with higher expected activity on average and met a similar candidate budget with fewer tracts. Both pure sampling rules yielded less overlap across days than the source records. Among rules without new parameters, retaining the road proximity preference to a fixed group center better reflects how often these public routes repeat across days.
