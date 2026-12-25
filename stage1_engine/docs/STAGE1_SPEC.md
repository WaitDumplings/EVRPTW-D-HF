# Stage 1 construction of the City Logistics Environment (CLE)

This document describes the original r1 rules and input versions. For download dates, raw files and charging power statistics in the public workflow, see the [current sources and run lock](../../docs/SOURCES.md).

Version `stage1_building_units_rms_20261102` covers five layers in order, **roads → speeds → customer buildings with residential units → depots → charging stations**.

Stage 1 builds the fixed geographic environment, original and estimated attributes and directed road access. Each customer represents a building. Apartment buildings remain separate even within one complex. Retain original NSI records without summing units across sources. For missing unit counts, use a neighbor model with data-driven scales and calibrated support thresholds. Stage 2 selects active locations and defines parcels, time windows, service times and the fleet.

- [Execution and configuration](stage1/SERVER_IMPLEMENTATION.md)
- [Full customer algorithm](stage1/CUSTOMER_METHOD.md)
- [Depot and charging details](stage1/DEPOT_CHARGING.md)
- [Attribute results and statistics for the 11 cities](stage1/STATISTICS.md)

The primary entry point is `evrptw-cle stage1`. Equivalent commands are `evrptw-data stage1` and `evrptw-stage1`. The `run` command chains preparation, scope definition, unit count calibration and estimation, finalization and the five-layer build. Each step can also run independently.

### Sources and vintages

The fixed cohort includes New York, Los Angeles, Chicago, Houston, Phoenix, Philadelphia, San Antonio, San Diego, Dallas, Jacksonville and Fort Worth. Selection uses city proper populations from Census Vintage 2025 as of 2025-07-01.

| Source | Data and version used | Meaning of the date |
|---|---|---|
| Census TIGER/Line 2025 Places and Area Hydrography | Administrative polygons and service areas with water removed | 2025 boundaries |
| Geofabrik OSM PBF | Roads, access tags, building geometry and use, logistics facilities | Common snapshot at 2026-10-25T21:21:21Z. Object edit times and the PBF SHA digest are stored separately. |
| Microsoft GlobalMLBuildingFootprints | Primary building outlines from the 2026-08-13 index snapshot | The index date does not date individual building images. The legacy source is excluded. |
| NSI 2026 public API | Points, residential attributes and source footprint evidence archived on 2026-10-26 | Upstream vintages vary. The resunits field is a model estimate. |
| AFDC station | Public operating station inventory retrieved at 2026-10-26 23:28:25 UTC | The timestamp records inventory retrieval, independent of installation year. |
| AFDC charging-unit CSV | Connectors, ports and power retrieved at 2026-10-27 00:03:57 UTC | Separate from station retrieval, still October 26 in Los Angeles |
| Census Geocoder | Auxiliary Address responses retrieved at 2026-10-26 23:47:41 UTC | Public_AR_Current. Native GPS/Point coordinates remain unchanged. |
| EPA 2023 NEI final MOVES CDB | Speed distribution for source type 32 | StreetLight observations from 2022-01 to 2023-05 with EPA gap filling. Most final processing took place in 2025. |
| EPA 2022v2 StreetLight COMM-MD temporal data | Hourly and day-of-week VMT weights | Commercial vehicle observations from 2022-11 to 2023-05, processed in 2025-04 and archived in 2025-09 |
| NEI 2023 monthly VMT | Annual weights for representative day types | Activity year 2023, table dated 2025-09 and archived in 2025-10 |

Store observation, modeling, release and acquisition dates separately. Leave the imagery year unknown where building-specific information is missing. All cities share the same core sources and method.

## 1. Road network construction


### 1.1 City boundaries, service area and road selection

Census TIGER/Line 2025 city proper polygons define administrative boundaries. Remove water from the same release to form the service area for potential locations. The road selection envelope extends 20 km beyond the administrative boundary within the United States. Roads outside the city support travel, detours and access.

Determine city membership using geo_assignment_point. Use the interior representative point of the canonical building for customers, the representative point of the canonical member for depots and the original AFDC point for charging stations. Store full source geometry and members separately. Assign cross-boundary objects by their representative points. If a building's extent differs from the scope of its NSI attributes, preserve the original count separately and leave the building assignment unresolved.

The 20 km buffer is a configurable choice for the road envelope. It was selected independently of segment-level statistics. OSM sources cover this envelope, with cross-state areas using regional files from the same 2026-10-25T21:21:21Z snapshot. Merge duplicates by native OSM identity and object version. Record SHA digests for parent PBFs and derived extracts. Store geographic coordinates in WGS84 and compute distances, areas and projections in the city's metric CRS.

### 1.2 Native roads, directed topology and access rules

Select highway ways in the OSM PBF that intersect the road envelope. Preserve complete geometry, original node sequences, all source tags, object versions and edit timestamps. A second pass keeps restriction and barrier nodes referenced by the complete selected ways, including nodes outside the envelope.

Split ways at actual shared nodes, road endpoints and access restriction nodes. Keep intermediate shape points in the geometry. Create a directed edge for every permitted direction of each physical segment, retaining parallel edges. Graph nodes encode road topology. Access tables connect locations to the graph.

Interpret direction relative to the original way. Values oneway=yes/true/1 follow the way, -1/reverse run against it and no/false/0 allow both directions. By default, motorways and roundabout/circular junctions follow the original direction. Other supported roads allow both directions. Retain the source status for unresolved directions. Measure segment length along the full polyline. Edge identity includes the source way and segment position. [OSM oneway reference](https://wiki.openstreetmap.org/wiki/Key:oneway)

A generic motor vehicle represents a light electric delivery van. Static access rules use vehicle class, delivery purpose, locks and physical barrier tags. Vehicle access takes precedence in the order motorcar, motor_vehicle, vehicle and access. Explicit delivery prohibitions apply independently.

| Access condition | Routing behavior |
|---|---|
| Missing, yes, permissive or applicable designated vehicle type on a supported road | Allow through delivery traffic |
| Ordinary private roads and nodes | Allow through traffic and shortcuts for deliveries. Record private_through_routing_assumed. |
| Roads limited to destination, customers, delivery or another purpose | Allow access for the specified purpose |
| residents | Allow invited deliveries and record the assumed authorization |
| Explicit motor vehicle or delivery ban, locked access or impassable barrier | Block travel for the affected purpose |
| Conditional use such as permit, military, agricultural or forestry | Evaluate applicable authorizations or delivery exceptions in the source |
| Unresolved access value | Retain the original evidence and pending status |

Through travel on ordinary private roads is a shared assumption of this delivery model. Preserve the native private tag. Explicit directions, prohibitions, locks and physical barriers still apply. Facility class, name/operator and institution codes create no spatial exclusion. Restrictions apply to the object's original point, line or polygon. [OSM access reference](https://wiki.openstreetmap.org/wiki/Key:access)

Motorways, trunks and their links support through routing. A versioned profile defines roads eligible to host location connections. It includes primary, secondary, tertiary and their links, unclassified, residential, living_street, service and road. Retain construction, proposed, raceway and track in the source inventory with their status.

### 1.3 Delivery routing graph and location access

The delivery routing graph $G^{route}$ contains roads open to ordinary motor vehicles and private roads where the model permits through traffic. Select the main weakly connected component by city node coverage. Within it, choose the largest directed strongly connected component by node count as the reference SCC. Break ties by stable ID.

Connect each location's outbound and inbound paths separately to this reference SCC. Preserve the remaining destination-restricted roads and actual access segments outside the core as delivery or charging paths. Entry and exit gateways may differ. Ordinary private roads participate directly in shortest paths. Core locations on the same private network can use its internal roads.

Access has two parts. The connector is a geometric link from the source geometry to a road anchor. When needed, the terminal is an actual directed OSM path between the anchor and the reference SCC. For an anchor inside an edge, store the directional offset and partial edge cost. AFDC records determine public station eligibility and access conditions separately.

Find the nearest pair of points between each customer's full canonical footprint and the road. Use a depot's interior representative point while retaining its native extent. Use a station's original AFDC coordinates. First check the nearest physical road for permission, direction and geometric barriers. If a building blocks access or directed access remains unconfirmed, try nearby alternatives in order of geometry gap, OSM way ID and segment ID.

Check up to 8 distinct ways locally. With a source extent, the search radius is the initial gap plus twice the extent's bounding box diagonal. Otherwise use twice the initial gap. Apply the same checks for water, other buildings, restricted road crossings and actual prohibited objects. On failure, retain the location, source geometry, unit count and reason. Keep distances for records and diagnostics.

Outputs include the native physical road inventory, delivery routing graph, purpose-specific access graphs, reference SCC, gateways, inbound and outbound paths, partial edges and connectors. Together these support speed assignment and subsequent origin–destination calculations.


### 1.4 Outputs and implementation

Export boundaries, native ways, physical segments, the shared directed graph, reference SCC and access by purpose. Speeds and all three location types refer to the same native directed edge identities. Count source ways, physical segments, directed edges and SCC nodes separately. The server records counts for the current build.

The original extraction step used `extract_frozen_access_roads.py`. The public workflow provides [complete way extraction](../../sources/road_extract.py), [physical segments and directions](../src/evrptw_cle/local_road_access.py), [purpose-specific access](../src/evrptw_cle/delivery_access.py) and [directed terminal paths](../src/evrptw_cle/terminal_access.py). Construction, charging, assembly and the reader share the access rules above. See the [run guide](stage1/SERVER_IMPLEMENTATION.md) for the call sequence.

The current static directed graph uses native direction and access tags. The run profile documents the scope of support for full turn restriction relations and time-dependent conditional rules.


## 2. Speed assignment


### 2.1 Design and source roles

The speed layer assigns a speed limit, weekday and weekend reference speeds and travel times to each native directed edge. OSM supplies road type, direction and speed limit for each edge. EPA commercial vehicle statistics describe operating conditions by state and broad road class.

Multiply the edge speed limit by a relative operating factor to preserve local speed differences. This structure follows a model that scales speed limits (reference 4 below). Here the factor is the ratio of EPA effective speed to a low-flow reference speed. Roads in the same state and broad class share that ratio. OSM edge limits capture finer differences.

### 2.2 Sources and dates

| Input | Data used | Version and years |
|---|---|---|
| OSM PBF | Native directed edges, highway tags, general and directional speed limits | Snapshot at 2026-10-25T21:21:21Z |
| 2023 NEI final MOVES CDB | AvgSpeedDistribution and speed bins for sourceType32 | StreetLight observations from 2022-01 to 2023-05, including EPA gap filling |
| EPA 2022v2 public SMOKE temporal tables | Hourly and day-of-week VMT fractions | Commercial vehicle observations mainly from 2022-11 to 2023-05 |
| 2023 NEI activity tables | VMT by state, month, road class and sourceType32 | Monthly VMT for 2023 supports annual aggregation for representative weekdays and weekends |

SourceTypeID 32 (Light Commercial Truck) serves as a statistical proxy for the electric van. The frozen inputs use state-level StreetLight COMM-MD profiles processed by EPA. State profile configurations store source tables, archive members, SHA digests, transformation SQL and parameters (references 1–2 below).

Weekdays are Monday through Friday and weekends are Saturday and Sunday. Aggregate the seven daily hourly distributions using monthly 2023 VMT and the original weekday shares to obtain hourly vehicle miles traveled (VMT) weights for each day type. Each CLE uses its city's state profile even for roads beyond the city boundary.

### 2.3 Road classes and OSM mapping

| OSM highway | MOVES class |
|---|---|
| motorway, motorway_link, trunk, trunk_link | road4, urban restricted-access |
| Other roads in the motor vehicle network | road5, urban unrestricted-access |

Restricted access refers to control of road entrances and exits. The urban reference model uses MOVES types 4 and 5, with OSM trunk assigned to road4 as a proxy. Primary, secondary, tertiary, residential and service roads belong to road5 and share a factor for the same state and day type. Their absolute speeds depend on their individual limits. Ordinary private roads use their own highway classification and speed limits.

H/M/U groups support speed limit imputation. MOVES road4/5 classes determine operating factors.

### 2.4 Parse and impute speed limits by edge

For each directed edge, read the applicable maxspeed:forward or maxspeed:backward first, then general maxspeed. Determine the applicable direction from the original way and current edge directions. Multiply mph by 1.609344 to obtain km/h. Interpret unitless numbers as km/h. Use the minimum of multiple parseable values. Preserve both the source fields and parsed result.

For missing, invalid or unparseable limits, use road-length-weighted medians of valid observations in this order.

1. Same highway class.
2. Same H/M/U group. H covers motorway and trunk. M covers their links and roads such as primary, secondary and tertiary. U includes residential, service, living_street and unclassified.
3. Predefined parent class, such as primary for primary_link or residential for service.
4. All valid speed limit observations in the city's CLE.

The pool spans the CLE's shared road graph, including roads outside the city in the selection envelope. Compute all statistics from valid observations before imputation. Save each edge's limit, source, imputation level and imputed flag.

### 2.5 Effective speed and the low-flow reference

For state $s$, road class $r$, day type $d$ and hour $h$, let $v_b$ denote the representative speed of bin $b$, $p_{srdhb}$ the fraction of vehicle hours traveled (VHT) and $w_{srdh}$ the hourly VMT weight. Compute hourly speed first, then aggregate by VMT/VHT.

$$
u_{srdh}=\sum_b p_{srdhb}v_b,\qquad
V_{srd}^{eff}=
\frac{\sum_{h\in H}w_{srdh}}{\sum_{h\in H}w_{srdh}/u_{srdh}}.
$$

The default reference window H is 08:00–24:00 local time. The project defines these configurable endpoints for a representative delivery day independently of official rules and Amazon statistics. MOVES hourID 9 covers 08–09 and hourID 24 covers 23–24.

For the low-flow reference, pool weekend speed bins from 06:00–10:00 by VHT and take the 85th percentile. This adapts the FHWA approach to free-flow speed estimation (reference 3) to state-level VHT bins. The resulting values describe aggregate conditions and cannot measure street-specific free-flow speed.

$$
a_b=\sum_{h\in L}\frac{w_{sr,\mathrm{weekend},h}}{u_{sr,\mathrm{weekend},h}}
\,p_{sr,\mathrm{weekend},h,b},\qquad
V_{sr}^{low}=Q_{0.85}\!\left(v_b;\frac{a_b}{\sum_j a_j}\right).
$$

Within a state and road class, weekdays and weekends use the same weekend low-flow denominator. Their respective effective speeds determine each operating factor.

### 2.6 Reference speed and travel time per edge

$$
\rho_{srd}=V_{srd}^{eff}/V_{sr}^{low},\qquad
v_{ed}^{ref}=\min(v_e^{limit},\rho_{srd}v_e^{limit}),\qquad
t_{ed}=3.6\,\ell_e/v_{ed}^{ref}.
$$

Store lengths in meters, speeds in km/h and times in seconds. Each state has four factors covering road4 and road5 on weekdays and weekends. Calculations use the original JSON precision. The table shows rounded values.

| State | road4 weekday | road4 weekend | road5 weekday | road5 weekend |
|---|---:|---:|---:|---:|
| AZ | 0.760860 | 0.830100 | 0.495657 | 0.566484 |
| CA | 0.709587 | 0.804930 | 0.528933 | 0.580674 |
| FL | 0.720111 | 0.774017 | 0.511761 | 0.571466 |
| IL | 0.732897 | 0.782682 | 0.537175 | 0.526697 |
| NY | 0.597402 | 0.672079 | 0.510966 | 0.533801 |
| PA | 0.731445 | 0.775049 | 0.490852 | 0.513581 |
| TX | 0.737742 | 0.816223 | 0.572755 | 0.584258 |

Roads of the same class in a state share a relative factor, while edge speed limits preserve differences in absolute speeds. This static reference profile relies on state statistics. The model pools residential, arterial and service subclasses within the corresponding group. Outputs retain the original classification, speed limit and profile identity.

### 2.7 Shared native edge mapping and outputs

Merge the delivery routing graph and purpose-specific access graphs by native directed edge (u,v,key) to form the speed inventory. Assign each edge once and record its purpose memberships. For partial edges and access paths, accumulate length and time in proportion to the actual segment of each source edge used.

Store geometric connector distance d and the time conversion factor 3.6d. A run scenario supplies the connector speed to calculate time. Outputs include original and parsed speed limits, assignment source, imputation flag, road class, profile_id, rho for both day types, reference speeds and travel times.

### 2.8 References and data sources

1. [EPA 2023 NEI technical documentation, Section 5.5.4](https://gaftp.epa.gov/Air/nei/2023/doc/TSD/onroadmobile-agencymovesinputs.html) and [EPA MOVES5 vehicle, road and activity technical report](https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P101CUN7.TXT).
2. [Registry of state profiles, source files and transformation SQL](../configs/us_nei2023_streetlight_state_profiles_v1.json).
3. [FHWA-HOP-16-082, Chapter 5, Free Flow Speed](https://ops.fhwa.dot.gov/publications/fhwahop16082/ch5.htm) and [FHWA-HOP-21-058, Chapter 3, Measures Calculation](https://ops.fhwa.dot.gov/publications/fhwahop21058/chap3.htm).
4. [Heni, Renaud and Coelho, CIRRELT-2018-14, Section 3, Equation (1), technical report](https://www.cirrelt.ca/documentstravail/cirrelt-2018-14.pdf).
5. [FHWA Sample Methodologies, appendix on free-flow speed estimation](https://www.fhwa.dot.gov/Environment/air_quality/conformity/research/sample_methodologies/emismeth07.cfm).

### 2.9 Implementation and current statistics

See the implementations for [state factors from MOVES distributions](../src/evrptw_cle/moves_speed.py), [speed limit parsing and imputation](../src/evrptw_cle/speed.py) and [shared native edge mapping](../src/evrptw_cle/common_speed_binding.py). The repository includes the state profile registry and source SQL. The server rebuilds the per-edge speed inventory from the union of native edges in the current routing and access graphs.

Each state retains 16 speed bins, two road classes, two day types and 24 hours. Edge statistics distinguish observed and imputed speed limits and report shares by count and length. Each build records actual counts for its shared graph using the [statistics guide](stage1/STATISTICS.md).


## 3. Customer locations in buildings with residential units

### 3.1 Start with buildings

The Microsoft Global index snapshot dated 2026-08-13 supplies the primary footprints. Complete OSM building outlines supply use, reliable whole-building aliases and child buildings within composite Microsoft outlines. A unique positive-area intersection on both sides with IoU ≥ 0.5 establishes a whole-building alias. If at least two OSM children have substantial support within a Microsoft outline, replace the parent with the complete child outlines and retain parent and child IDs.

The interior representative point of the canonical polygon determines service-area membership. The denominator includes residential and unknown-use buildings within scope. Exclude and report explicit nonresidential and mixed uses and unknown-use buildings with clear NSI = 0 evidence separately. Retain buildings with conflicting zero and positive counts, missing NSI records or failed imputation in the count. House, apartments and generic categories group the neighbor model only. Each building counts as one location.

### 3.2 Match NSI records and assign units

NSI 2026 provides positive-unit points from ordinary RES1/RES2/RES3 records, source footprint identifiers, BID boxes and areas. The candidate evidence combines point containment, U-shaped courtyard support, source bounding box IoU ≥ 0.25, a symmetric area ratio ≤ 4 and offsets normalized along the long and short axes. The offset threshold `0.2853432473555575` is the stratified Q99 of a fixed silver reference set. [NSI technical documentation](https://www.hec.usace.army.mil/confluence/nsi/technicalreferences/2026/technical-documentation)

Full OSM containment restricts the candidate set. Match source groups and buildings globally across eligible candidates. Prioritize direct containment, then inferred matches, then use neighbor estimates, source area and height discrepancies and stable IDs to break ties. Each NSI record, genuine footprint source group and building may be selected at most once. Use the selected record's `resunits` without summing records or allocating a complex total. Keep a ledger of unselected sources.

### 3.3 Building size, the reference pool and RMS-scaled neighbors

Use polygon area, independent Microsoft or OSM height and OSM levels to form a permissive size proxy. Take the larger of $\lceil H/3.048\rceil$ and $\lceil L\rceil$ and divide gross floor area by 10 m² for an upper bound on units. Both parameters are configurable. Retain source-supported single units. Final U > 1 requires an available and passing size check. Missing height can first receive a proxy estimate. If size remains unassessed, record `scale_unassessed_multiunit` and exclude the building from admission. The independent screen excludes NSI floors derived from the unit count itself.

Clear single-record residential NSI matches form a fixed pool without neighbor estimates. Split training, calibration and test data by 2 km spatial blocks and related source groups, using 80/10/10 by default. For each city, type and vertical information branch, use up to 2,000 training probes with their 8 nearest independent geographic references to fit RMS scales for radial distance and differences in log area and log independent height or levels.

The three available feature groups have equal mean squared contributions across the fitting pairs. Combine x and y into one spatial group. With only area and location, use two groups. Similarity is the root mean square of standardized differences. Weight the nearest 8 references by $(1+d)^{-2}$ and convert the median log unit count back to a positive integer. Prediction features exclude original counts and NSI unit brackets.

Jointly calibrate limits on similarity cost and Q90−Q10 dispersion of log unit counts on held-out calibration references. Defaults require at least 8 neighbors and target 95% reference retention. Fit limits by city/type/branch and pool groups through a fixed hierarchy for small samples. The 95% target measures support. For missing height, use the area-branch distance and the weighted P90 of independent original heights from same-type references for the size proxy. Flag estimates and exclude them from the original prediction features.

### 3.4 Eligibility and provenance

Use the original count from a valid NSI representative when available. Without one, use the neighbor estimate only if there is no native conflict, neighbor support is sufficient and the size screen allows it. If every originally assigned source failed the size check, preserve that anomaly without a neighbor override. Keep other unresolved values empty with reasons.

Output `units_source=nsi|neighbor|unresolved`, `units_method=nsi_representative|neighbor_estimated`, `selected_nsi_fd_id`, original and final counts, independent and estimated heights and support and size diagnostics for each building. Leave original records unchanged.

The fixed 11-city cohort includes 4,012,462 candidate buildings. NSI representatives cover 3,194,252 and neighbor estimates cover 728,489, for total attribute coverage of 3,922,741 (97.7639%). The remaining 89,721 lack estimates. These figures precede road access checks. See [statistics](stage1/STATISTICS.md) for the location of city-level results and unresolved counts.

Project each complete canonical polygon onto the shared road network. Count usable locations separately after road connection and retain the attributes and status of unresolved buildings. The [customer specification](stage1/CUSTOMER_METHOD.md) details equations, boundary cases and selection order.

## 4. Depot location

### 4.1 Inputs and candidates

Use facility points, polygons and original tags from the same frozen OSM PBF. Class A covers carriers or dispatch sites with supporting evidence of delivery functions. Class B includes warehouse and logistics proxies and ordinary office=logistics. Class C includes general industrial land and retail shipping counters, used only for context. A brand, operator or generic industrial use alone cannot confirm a dispatch facility.

### 4.2 Group locations

Remove native duplicates and supported facility aliases first. Then group facilities with **explicit logistics park boundaries or membership** into one depot, including different logistics companies in the same park. Avoid merging entire landuse=industrial areas or chaining neighboring facilities by a common distance. Retain complete park geometry, operators and members.

### 4.3 Road access and outputs

Compute inbound and outbound access separately for each member using the shared rules. Select an eligible representative deterministically when one exists and keep all remaining members. Facility classes and names create no exclusion zones. Native prohibitions, directions, locks and barriers remain in force.

Export candidates, canonical locations, members, evidence of parks and aliases and directed access. See [depot_candidates.py](../src/evrptw_cle/depot_candidates.py), [depot_grouping.py](../src/evrptw_cle/depot_grouping.py) and [facilities.py](../src/evrptw_cle/facilities.py). The [facility specification](stage1/DEPOT_CHARGING.md) gives details and pseudocode.

## 5. Charging station locations and equipment

### 5.1 AFDC coordinate eligibility

AFDC station records supply locations, coordinate quality, status and access conditions. Equipment responses provide native equipment, connectors and power. Accept valid native GPS/Point coordinates directly. Validate Address records against archived address responses. The maximum 250 m distance between native and auxiliary matched points is an engineering tolerance, with no claim of 250 m positional accuracy. OSM supplies road access only. It adds no stations or power estimates and leaves grouping unchanged.

### 5.2 Group colocated records

Resolve colocated records using native identity and identical coordinates with a complete normalized address. Keep different coordinates at the same address separate and isolate identity or address conflicts at identical coordinates. Retain all members, equipment, ports and access conditions. The default inventory covers public stations with operating status E and applies no mask by facility class.

### 5.3 Compatible configurations and power

Stage 1 retains the original equipment inventory and a named reference profile. The reference 2025 Rivian Delivery700 uses AC J1772 and DC CCS1 with no assumed adapters. Input limits are 11 kW AC and 100 kW DC. [Manufacturer's reference guide, page 6](https://assets.ctfassets.net/2md5qhoeajym/5FQcJgfAOa4vDYu9rWwEYO/2fa75339d6e533532ba08bf395275015/RCV-QuickRef-v17.pdf)

Link equipment by member identity, address and coordinates. Enumerate compatible AC and DC modes separately. The 1 m coordinate tolerance checks source consistency. Never sum power across colocated ports.

Keep valid reported power. In r1, fill missing power with the **national port-weighted median for the same mode**, computed from that frozen AFDC equipment inventory after eligibility filtering. Record the original value, imputation flag and vehicle input limit. Reference power is the smaller of assigned power and the vehicle cap. Store the median with its frozen inventory and parameter version.

At each location, prefer valid reported values, choose the highest vehicle-capped power within that tier and use stable IDs to break ties. Retain all other configurations. Stage 1 leaves the 0.9 derating factor and the instance charging policy to later stages.

### 5.4 Access, outputs and implementation

Calculate directed charging access on the shared network. Store static location eligibility, road accessibility and reference compatibility separately. Export location, member, configuration and access tables.

[charging_component.py](../src/evrptw_cle/charging_component.py), [charging_parameters.py](../src/evrptw_cle/charging_parameters.py) and [charging_road_access.py](../src/evrptw_cle/charging_road_access.py) use the shared road graph and external parameter profiles. See the [facility specification](stage1/DEPOT_CHARGING.md) for the algorithm, missing power calculation and function interfaces.

## CLE assembly and the Stage 2 interface

Use (city, location_id) to identify all three types of location. Keep source entity IDs, canonical geometry, geo_assignment_point, native members or NSI owner, road anchors, required entry and exit gateways and their actual paths.

For a distance or time weight $w$, the combined cost is given by the following expression.

$$
C_{ij}^{(w)}
=C_i^{conn,out}(w)+C_i^{terminal,out}(w)
+d_{G^{route}}^{(w)}(g_i^{out},g_j^{in})
+C_j^{terminal,in}(w)+C_j^{conn,in}(w).
$$

Calculate the costs of connectors, actual terminal paths and core roads separately. All road times use the shared native edge speeds. Ordinary private roads participate in core routing. Stage 2 reads the fixed CLE before selecting the depot, customers and charging stations and generating demands and instance matrices.

Assembly and the reader preserve building-level customers, nullable unit counts and field provenance, linked to shared directed edges. See the [run guide](stage1/SERVER_IMPLEMENTATION.md) for the complete interface and build sequence. Offline recalculation of building attributes covered all 11 cities. The component and assembly manifests for each build give the actual usable counts after road access checks.
