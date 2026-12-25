# Customer buildings, representative NSI records and unit count imputation

A customer location is a **canonical building with residential units**. Microsoft and OSM establish building identity and location. NSI supplies the original residential attributes. The neighbor model fills gaps only where existing sources lack a usable unit count. Start with `evrptw-cle stage1` and follow the [run guide](SERVER_IMPLEMENTATION.md).

## 1. Define building geometry and the candidate population

1. Read Microsoft Global footprints and complete OSM buildings. Retain source IDs, geometry and tags. Exclude `building:part` as a standalone building. Deduplicate identical normalized polygons while retaining their original aliases.
2. Build a graph of positive-area intersections across all use types. Accept two outlines as reliable aliases of a whole building only when each has intersection degree 1 and their IoU is at least 0.5.
3. An OSM child qualifies if at least 50% of its area lies inside the Microsoft parent and the parent covers its interior representative point. When at least two children qualify, replace the composite parent with the complete OSM children. Retain the parent ID for provenance, remove its outline from location counts and obstacles, and keep each child intact.
4. Customer geometry includes reliable MS–OSM aliases and the child buildings described above. Use `covers` on the service area and the canonical polygon's `point_on_surface` to determine city membership. Retain the full outline.
5. Report explicit OSM nonresidential and mixed uses separately. Exclude unknown-use buildings whose only clear NSI evidence indicates zero units. List conflicting zero and positive counts and unresolved assignments separately without assuming one unit. A clear one-unit residential NSI record can support residential use. The remaining residential and unknown-use buildings form a fixed denominator, including cases where imputation fails.

Standalone OSM buildings and Microsoft buildings without a reliable OSM match remain spatial evidence and obstacles. They supply no extra customers. OSM types `house`, `apartments` and `generic` group similar buildings. Count each final location as one building, with no aggregation into complexes.

See `customer_geometry.py` and `building_inputs.py`. The service domain and eligibility scope appear in `scope.parquet` and its manifest.

## 2. Construct spatial NSI candidates

Ordinary residential records in NSI 2026 (RES1, RES2 or RES3) with positive integer `resunits` form the positive count pool. Retain `fd_id`, original coordinates, occupancy, BID, source footprint ID, area and original unit count, including records without candidates.

Spatial matching considers the following evidence.

- Whether the complete canonical polygon covers the NSI point. Count multiple alias paths to the same entity only once.
- The source bounding box decoded from the BID, source footprint area and the minimum rotated rectangle of the target polygon.
- Source bounding box IoU of at least 0.25 and a symmetric source-to-target area ratio no greater than 4.
- For points outside a building, combine convex hull or courtyard evidence with the source box and area. Normalize offsets along the long and short axes separately so a long diagonal cannot mask lateral errors on a narrow building.
- The axial offset threshold `axis_r=0.2853432473555575` is the equally weighted Q99 of a fixed silver reference set stratified by city and genuine source group.

Candidate reconciliation retains the Pareto frontier on common evidence dimensions and any evidence against the original owner. If a full OSM outline contains the point, only canonical candidates that cover it may compete. If several row houses share a boundary containing the point, resolve the match among them without discarding the whole set or choosing an unrelated large outline.

A BID box provides an upstream clue. NSI does not supply the original polygon. NSI unit counts are also modeled attributes. Evaluate coordinate matching separately from the plausibility of the count for the current building size. See `customer_matching.py` and `bid_geometry.py`.

## 3. Screen building size independently

Let $A$ be footprint area, $H$ independent height and $L$ OSM levels. Use the larger available proxy for an upper bound on floors.

$$
f=\max\{\lceil H/3.048\rceil,\lceil L\rceil\},\qquad
U_{\mathrm{scale}}=\max\{1,\lfloor Af/10\rfloor\}.
$$

The maximum uses only available terms. The configurable values of 3.048 m per floor and 10 m² per unit are deliberately permissive. All gross floor area counts, with room for roofs and nonresidential space. The formula filters clearly excessive values and cannot measure actual housing capacity. Retain the separate exception for a supported single unit. If height and levels are missing, first mark the case unassessed and try the independent neighbor height estimate in Section 6. Final counts U > 1 must pass an available size check. If the check remains unavailable, mark `scale_unassessed_multiunit` and keep the building in the denominator without admitting it.

Independent height comes from Microsoft or OSM for the same building. NSI's own modeled story count cannot independently validate its unit count. Section 6 covers height imputation. Always record whether the height is estimated.

## 4. Freeze the original reference pool

A reference building needs a clear one-record, one-building NSI residential assignment matching the original source, no native conflict, valid location and area, and either one original unit or an available independent size check that it passes. Never sum multiple NSI records or feed neighbor estimates back into the reference pool.

Create stable train, calibration and test splits using 2 km spatial blocks and links between entities or genuine source groups across blocks. Default shares are 80/10/10. Keep related sources together. Once training references are fixed, use the same model for scale fitting, calibration predictions and final imputation. Keep the training pool fixed at inference.

Calibration samples up to 5,000 records per city by default and records population and sampling weights. Test samples serve only as held-out diagnostics. Features exclude the target's unit count, NSI RES3 count bracket and any story count inferred from that count.

## 5. Fit three groups of RMS scales

Group buildings by city, OSM type (house/apartments/generic) and available vertical information. Use the levels branch for valid OSM levels, the height branch when only independent height is available and the area branch when both are missing.

Sample up to 2,000 probes per training group. For each, find the 8 nearest independent references in the group by geographic distance alone, excluding the same entity or source group. No preset position, area or height coefficients enter the selection of pairs. For comparison pairs $P$, compute the following quantities.

$$
s_r^2=\frac1{|P|}\sum_{(i,j)\in P}\|x_i-x_j\|^2,\quad
s_A^2=\frac1{|P|}\sum_{(i,j)\in P}(\log A_i-\log A_j)^2,\quad
s_V^2=\frac1{|P|}\sum_{(i,j)\in P}(\log V_i-\log V_j)^2.
$$

$V$ denotes independent height or OSM levels for the branch. With $m$ available, nonconstant feature groups, define the distance as follows.

$$
d(i,j)=\sqrt{\frac1m\left[
\frac{\|x_i-x_j\|^2}{s_r^2}+
\frac{(\log A_i-\log A_j)^2}{s_A^2}+
\frac{(\log V_i-\log V_j)^2}{s_V^2}\right]}.
$$

Sum only available, nonconstant groups inside the brackets. Omit the vertical term for the area branch. Combine x and y into one radial position group. Each active group contributes $1/m$ on average to squared distance across the fitting pairs. Individual locations and the final KNN set may contribute unequally.

If local comparison pairs show no differences but the full group varies, use the RMS for independent random pairs in that group ($\sqrt{2\operatorname{Var}}$) and record the fallback. Leave truly constant groups unchanged without adding an epsilon. Flag new targets that deviate from that constant as outside support. Record reference counts, pair counts, scales and fallback sources for every group. All 99 groups in the current 11-city run used geographic neighbor pairs. In the 66 groups with vertical information each component contributes 1/3. In the other 33 each contributes 1/2.

## 6. Estimate counts and measure similarity and dispersion

Find the 8 nearest independent references under the fitted distance. With weights $w_j=(1+d_{ij})^{-2}$, compute the weighted median of log unit counts. Exponentiate and round to the nearest integer, with a minimum of one unit. Keep reference IDs, distances and the original range of counts.

Similarity cost is the weighted mean distance. Dispersion is weighted Q90−Q10 of the reference log unit counts. Calibrate empirical limits for both using the same marginal quantile $q$. Choose the smallest $q$ that achieves the target joint retention. The defaults are 95% retention and at least 8 valid neighbors.

Fit thresholds first by city/type/branch. With fewer than 30 observations, pool successively by type/branch, type and all references. These thresholds describe the support of the reference data. The configurable 95% retention target has no direct interpretation as count accuracy. Target building count errors play no role in selecting thresholds.

For missing height, use same-type training references with original independent heights and find neighbors by the area branch's RMS distance. Estimate height by the weighted P90. Use this estimate in the permissive size check only when similarity passes. Do not rerun unit prediction with imputed height as an original vertical feature. Save the original height and `height_neighbor_estimated` separately.

## 7. Select representative NSI records globally

First remove ineligible spatial edges, native source conflicts, explicit nonresidential or mixed-use containment, nonpositive or noninteger counts and any assessable size violations. Process the remaining edges between source groups and buildings as follows.

1. Rank direct point containment matches first. Then order by available neighbor count discrepancy, differences in source and target area and height, geometry gap and stable ID.
2. Keep only the best representative edge for each genuine source group and building pair.
3. Solve a bipartite matching within each connected conflict component. Maximize direct matches first, then inferred matches, then break ties by the evidence ranking. Use a sparse solver for large components.
4. Select each building, NSI record and genuine source footprint group at most once. Treat a missing or placeholder source identifier as an individual fd record to avoid merging unrelated records.

The final NSI count equals the selected record's `resunits`. Never sum sources or allocate complex totals by area. Clear original references use their own known NSI counts to help select representatives. Other buildings use neighbor predictions only where the support checks pass.

## 8. Final assignments, unresolved cases and road access

First apply one size rule to all candidates. For U > 1, `capacity_units` must be available and the count must stay within this permissive proxy. Leave the final count empty for unassessed multiunit buildings and record `scale_unassessed_multiunit`. An accepted NSI representative receives `units_source=nsi` and `units_method=nsi_representative`. Without a representative, assign `units_source=neighbor` and `units_method=neighbor_estimated` only to valid buildings with no native conflict, sufficient neighbor support, a positive integer estimate and a passing size check for U > 1. If all originally assigned NSI records failed because of building size, keep that anomaly visible without substituting a neighbor estimate.

All remaining buildings keep `units_source=unresolved`, an empty final count and one mutually exclusive reason. Reasons include native conflict, missing building features, unassessed multiunit size, an original size anomaly, too few independent neighbors, insufficient similarity, excessive dispersion, failure of both support checks or an estimate exceeding the size proxy. Record the order of precedence and count each building once.

Preserve all original NSI records, candidate edges, selected sources and rejection reasons. Construction uses only fixed inputs, configuration and random seed. Connect the complete canonical footprint to the common directed network. Count attribute eligibility and road access separately. The current [11-city statistics](STATISTICS.md) describe the attribute layer. The later assembly reports road-accessible locations separately.

## 9. Implementation and saved files

| Responsibility | Files and main entry points |
|---|---|
| Canonical geometry and initial spatial candidates | `customer_geometry.py`, `customer_matching.py`, `building_inputs.py` |
| Unified candidates, zero counts, conflicts and raw features | `unit_features.py` |
| Reference splits by area and source group | `unit_reference.make_reference_splits` |
| RMS scales and unit count and height queries | `unit_neighbors.EmpiricalMetricNeighborModel` |
| Calibrated support thresholds | `unit_quality.fit_quality_thresholds`, `apply_quality` |
| Permissive building size proxy | `unit_scale.annotate_capacity` |
| Representative NSI edges and global selection | `unit_matching.select_representatives` |
| Preparation, calibration, estimation and final attributes | `building_units.prepare_units_city`, `calibrate_units`, `estimate_units`, `finalize` |
| CLI and end-to-end workflow | `stage1.py` |

The code lives in `src/evrptw_cle/`. Each city's `customer_inputs/` contains `unit_features.parquet`, `unit_candidate_edges.parquet`, `unit_reference_roster.parquet`, `nsi_representatives.parquet`, `nsi_assignment_ledger.parquet`, `unit_results.parquet`, `unit_uncovered_reasons.csv` and the standard `final_buildings.parquet`. The project-level `units/` directory stores RMS scales, calibration predictions, thresholds and a configuration manifest. The original source ledger remains separate.
