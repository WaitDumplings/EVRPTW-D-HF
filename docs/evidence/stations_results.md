# Charging station budgets in three cities

The initial release uses 10, 30, 40 and 50 external stations for Cus100, Cus500, Cus1000 and Cus2000, respectively. The depot is counted separately. Cus100 retains a 5-station option for a smaller comparison. When recharge energy equals the energy consumed from the origin to the station, 10 stations preserved the full pool's best score in every remote direction for both the main and disconnected samples. In two cities, the 5-station option added more than 10 minutes to some detours in disconnected areas.

The local comparison covered 81 residential delivery footprints in the main sample and 23 disconnected Cus100 footprints in a separate tail check. Philadelphia, Fort Worth and Chicago each contributed 3 depots from different block groups (BG). Each depot used 3 independent seeds for Cus100 and 2 for every other size. Each footprint kept customers and the full eligible city station pool fixed while comparing prefixes of a single station order. The original analysis reports the earlier Dallas case separately. The three new cities had 148, 95 and 273 candidate stations, respectively.

## Remote customers in Cus100

In each instance, select the 10 farthest customers by directed road distance from the depot. For every directed spanning tree edge leaving these customers, check whether the retained stations match the full pool's minimum combined cost. Percentages average the retention rates of individual footprints with equal weight.

| City | 5 stations | 10 stations | 20 stations | Footprints with misses at 5 | Missed / remote directions at 5 | Max extra km | Max extra minutes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Philadelphia | 88.9% | 100.0% | 100.0% | 1/9 | 19/157 | 0.061 | 0.66 |
| Fort Worth | 98.8% | 100.0% | 100.0% | 1/9 | 2/163 | 0.074 | 0.48 |
| Chicago | 100.0% | 100.0% | 100.0% | 0/9 | 0/169 | 0.000 | 0.00 |
| Total | 95.9% | 100.0% | 100.0% | 2/27 | 21/489 | 0.074 | 0.66 |

Only two footprints showed gaps with five stations. In Philadelphia draw 84, the best station changed for 19 directions, adding up to about 61 meters or 40 seconds. In Fort Worth draw 227, it changed for 2 directions, adding up to about 74 meters or 29 seconds. The gaps affected 12 of 270 remote customer slots. Ten stations closed all gaps in both footprints.

An independent check used each customer's nearest non-tree neighbor. Across 27 Cus100 footprints, remote non-tree directions retained the full pool's best score 96.3%, 100% and 100% of the time at 5, 10 and 20 stations. Across all customers, the corresponding rates were 97.0%, 99.5% and 100%.

## Tail check for disconnected Cus100 footprints

All 27 main Cus100 footprints had a single connected component. Of the 720 archived Cus100 footprints from the three cities, 25 had two or more disconnected tract components. The original depot could still be linked to r1 for 23 of these. The screening table lists the city, draw and depot for the other two. This sample was selected by component count and its frequencies are reported separately.

| City | Footprints | Missed / remote directions at 5 | Misses at 10 | Misses at 20 | Max extra km at 5 | Max extra minutes at 5 |
|---|---:|---:|---:|---:|---:|---:|
| Philadelphia | 16 | 2/288 | 0 | 0 | 1.041 | 11.65 |
| Fort Worth | 2 | 3/38 | 0 | 0 | 0.389 | 10.97 |
| Chicago | 5 | 0/89 | 0 | 0 | 0.000 | 0.00 |
| Total | 23 | 5/415 | 0 | 0 | 1.041 | 11.65 |

Philadelphia draw 50 spanned two components and six tracts. Two remote customers were about 18 km from the depot. The station with the best combined score among the first five offered 8.64 kW, compared with 90 kW for the best in the full pool. The two directed edges each added about 1.04 km and incurred 11.39 and 11.65 extra minutes of driving plus charging. Fort Worth draw 101 also had two components. Its best station among the first five offered 5.85 kW, compared with 9.9 kW in the full pool. The largest time gap was 10.97 minutes. Keeping ten stations eliminated the remote gaps in both footprints.

Ten stations matched the full pool's minimum combined cost on 489 remote tree directions in the main sample, 415 in the disconnected sample and 500 remote non-tree nearest-neighbor directions across the two samples. Twenty stations improved some directions for other customers. Raising the budget from 5 to 10 increased the Cus100 input from 106 to 111 nodes including the depot.

## Sensitivity to a fixed 20 kWh charge

With customers and station order held fixed, reevaluate each station assuming a 20 kWh charge. In the main sample, remote retention was 52.8%, 60.2% and 63.9% for budgets of 5, 10 and 20 stations. On one remote direction in Philadelphia draw 65, the best of 20 stations offered 5.85 kW and the best in the full pool offered 90 kW. Using the former saved about 7.15 km but added about 182.56 minutes of driving plus charging. In the disconnected sample, remote retention was 51.9%, 60.4% and 60.4%. These time differences assume the specified charge amount.

## Three larger sizes

Each size has 18 footprints. Each cell lists mean retention for all tree edges, remote tree edges and all non-tree nearest-neighbor directions, in that order. Bold counts mark the initial release budgets.

| Size | Smaller budget | Middle budget | Larger budget |
|---|---|---|---|
| Cus500 | 20 stations, 98.928% / 96.719% / 98.967% | **30 stations**, 99.878% / 99.885% / 99.878% | 40 stations, 100.000% / 100.000% / 99.989% |
| Cus1000 | 20 stations, 99.581% / 100.000% / 99.644% | 30 stations, 99.997% / 100.000% / 99.994% | **40 stations**, 100.000% / 100.000% / 100.000% |
| Cus2000 | 40 stations, 99.536% / 99.485% / 99.550% | **50 stations**, 99.908% / 99.861% / 99.925% | 60 stations, 100.000% / 100.000% / 100.000% |

## Scope of the evidence

Depots were chosen for geographic dispersion. Archived footprints kept the earlier tract eligibility rules. Customers and stations were linked again using current r1 building footprints and directed roads. Replacement customers came from the original tract. The statistics measure differences in weekday station insertion choices. The comparison did not measure actual charging on full-day routes, solution costs or neural training time.
