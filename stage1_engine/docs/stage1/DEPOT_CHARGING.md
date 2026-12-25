# Stage 1 appendix for depot and charging station locations

This appendix expands Sections 4 and 5 of the [Stage 1 specification](../STAGE1_SPEC.md). Stage 1 builds the inventory of city locations, their road connections and source attributes. Stage 2 selects the depot for each instance and determines how many charging stations (CS) to activate and which stations to visit.

The sections below cover sources, classification, location identity, equipment and shared road access. Facilities in an explicitly identified logistics park form one location. Facilities in a general industrial area retain separate identities. The shared delivery network permits travel on ordinary private roads under its modeling assumptions. Source eligibility, access restrictions and road reachability remain separate. The frozen reference workflow below uses national charging power medians. The [public city workflow](../../../docs/SOURCES.md) computes them separately for each city.

## 4. Depot location

### 4.1 Read facilities and original evidence from the shared OSM snapshot

Depots and roads use the same Geofabrik OSM PBF with replication timestamp **2026-10-25T21:21:21Z**. The source records are PBF nodes, ways, relations and tags. Extraction produces WGS84 GeoParquet with Point, Polygon or MultiPolygon geometry and native OSM identity, use, name, operator and address tags.

The extractor retains logistics facilities and objects that may provide context for grouping. Key signals include building=warehouse, industrial=warehouse/logistics/distribution, landuse=warehouse/logistics/depot/industrial, office=logistics, amenity=post_depot and explicit depot/logistics tags. Generic industrial objects provide context for classification and do not qualify as depots on that evidence alone.

Each city's extraction.json records the PBF URL and SHA digest, snapshot time, boundary hash, original object count and extractor identity. The snapshot date records the OSM state retrieved. It does not establish that all facilities received a field survey in 2026. Edit dates also differ from facility opening or observation dates.

The source records are `data/frozen_20261027/sources/depot/<city>/extraction.json` and `raw_osm_depot_evidence.parquet` in the same directory. See [depot_candidates.py](../../src/evrptw_cle/depot_candidates.py) for classification.

### 4.2 Distinguish potential facilities from context

Original attributes and geometry determine three evidence classes.

| Class | Evidence | Location eligibility |
| --- | --- | --- |
| A | Carrier or dispatch facility with a name indicating warehousing or distribution, or explicit facility tags | Potential depot |
| B | Warehouse, logistics or depot proxy, or ordinary office=logistics | Potential depot |
| C | Generic industrial context alone, a retail shipping counter or an office explicitly unrelated to ground logistics | Ineligible as a depot |

A brand name alone cannot confirm a dispatch facility. UPS or FedEx names require additional evidence of facility function. Retail shipping counters are excluded. An ordinary logistics office stays in class B as a proxy with evidence of logistics use. Actual daily dispatches from the office remain unverified.

Retain facility area as a continuous attribute without a minimum area threshold. Classes A and B describe the evidence and give neither class priority in Stage 2 sampling.

Use the service boundary to assign source geometries to cities. A polygon's interior representative point may determine location and boundary membership. This point represents the geometry and may differ from the actual loading entrance. Calculate areas and distances in the city's metric projection. Export coordinates in WGS84.

### 4.3 Deduplicate facility aliases and merge explicit logistics parks

First remove duplicate source records and supported aliases of the same facility. Then group facilities within an explicit logistics park. Each location represents a park or a standalone facility, regardless of company ownership. If a native OSM object, boundary or explicit membership relation identifies a logistics park, combine its A/B facilities into one location. A park may contain several logistics companies and warehouses. Retain its native identity, boundary, member facilities and all operators.

For example, three companies with six warehouses inside a documented park yield one Stage 1 depot location. Six warehouses sharing generic industrial land without a documented park relationship remain separate.

Apply the same nationwide rules to duplicate POIs, facility outlines and address records. These alias parameters do not define park boundaries.

| Evidence | Grouping rule |
| --- | --- |
| Shared native facility identity or explicit membership | Preserve the common identity and members |
| Point inside the same facility polygon | Treat the point and polygon as representations of that facility |
| Two overlapping facility polygons | Treat them as aliases when the intersection covers at least 80% of the smaller area |
| Point coordinate aliases | Require separation of at most 1 m and check the span of the resulting group |
| Same complete street number and street | Require representative points within 100 m and limit group span to prevent chaining distant facilities |
| General industrial land | Retain the contextual association only |

The 1 m, 80% and 100 m settings are configurable engineering choices for coordinate aliases, duplicate outlines and complete addresses. They were not estimated from real park sizes. Explicit park identity, extent and membership determine park boundaries and size. Generated labels such as Unnamed warehouse provide no evidence of a shared name. Address matching retains original structured addresses.

[depot_grouping.py](../../src/evrptw_cle/depot_grouping.py) and the depot construction layer handle aliases and explicit park identity. They retain the aliases, park members and provenance.

### 4.4 Connect each facility member to the directed road network

Retain each original member and its access evidence before grouping. For each member, search for access using the source representative point and original facility geometry. Check nearby candidate roads in the shared Stage 1 network. Save the projection, connector, native directed edge, entrances, exits and connections to the shared graph. Preserve direction rules such as oneway and applicable native prohibitions.

Ordinary private roads may carry through traffic and provide shortcuts for deliveries. Shared rules enforce explicit vehicle or delivery prohibitions, one-way directions, locks and physical barriers. Facility names and classes alone create no exclusion zones. Restrictions apply to native objects and their actual geometry.

Record source eligibility and successful road connections separately. For members without a confirmed local connection or directed round trip, retain the status and reason. A 1 km threshold alone triggers no deletion. Coordinates receive no manual adjustments.

The access implementation uses build_depot_layer in [facilities.py](../../src/evrptw_cle/facilities.py), [local_road_access.py](../../src/evrptw_cle/local_road_access.py) and [terminal_access.py](../../src/evrptw_cle/terminal_access.py). All three location types share the private road, native prohibition and direction rules in the main specification.

### 4.5 Build canonical depot locations and retain the member table

Each facility_group_id defines one canonical location. Prefer members with eligible access and break ties by stable candidate_id order. Class A has no priority. The canonical record references the selected member's access information. All source members, tags, grouping reasons, operators and access records remain available.

The number of member rows can exceed the number of locations. Count distinct facility_group_id values for total locations. For usable locations, count distinct facility_group_id values among members with depot_candidate_eligible=True. The CLE registers potential origins. Instance-specific depot selection comes later.

See the depot workflow in [cli.py](../../src/evrptw_cle/cli.py), [cle_assembly.py](../../src/evrptw_cle/cle_assembly.py), `depots/depots.parquet` and `depot_component_manifest.json`.

## 5. Charging station location

### 5.1 Read the AFDC station and equipment inventories

AFDC station and equipment records supply charging locations, native coordinates, connectors and power. OSM provides only shared road access. Its charging POIs never add stations, impute power, expand grouping or replace AFDC coordinates.

| Input | Format and content | Retrieval time and scope |
| --- | --- | --- |
| AFDC station API | CSV with ID, name, Street Address/City/State/ZIP, Latitude/Longitude, Geocode Status, public access, status, connector and port summaries and opening conditions | 2026-10-26T23:28:25.956900Z, US, ELEC, public, status E |
| AFDC charging units API | CSV with station identity, equipment and connector counts, power by mode including J1772 and CCS, and access attributes | 2026-10-27T00:03:57.499877Z, local 10/26 in Los Angeles, archived separately |
| Census address check | CSV with AFDC ID, echoed input address, match status and auxiliary coordinates | 2026-10-26T23:47:41.254276Z, Public_AR_Current address ranges |

Station and equipment inventories are separate archived responses from rolling feeds. Retrieval times can differ. Keep each snapshot time separate from UpdatedAt, DateLastConfirmed and OpenDate. These fields cannot reliably date a physical power measurement. Store the URL, query, retrieval time and SHA digest for every raw response.

The three source manifests under `data/frozen_20261027/sources/afdc/` are `afdc_us_public_available_electric_20261026.manifest.json`, `afdc_us_public_available_charging_units.manifest.json` and `afdc_address_only_census_20261026.manifest.json`. See the [AFDC equipment API documentation](https://developer.nlr.gov/docs/transportation/alt-fuel-stations-v1/ev-charging-units/) for field definitions.

### 5.2 Check coordinate provenance and retain original AFDC points

Convert CSV coordinates to WGS84 Points and retain native points within the same city service boundary. Store the original coordinates, coordinate source tier and auxiliary validation evidence separately.

| Geocode Status | Nationwide rule |
| --- | --- |
| GPS or 200-9 Point | Accept directly if both native coordinates are finite and in range |
| 200-8 Address | Require a Census match, an echoed input matching the current original AFDC address and a great-circle distance of at most 250 m between native and auxiliary points |
| Missing, invalid or otherwise unverified source | Retain unconfirmed status and the reason. Do not substitute the auxiliary point. |

Even a validated Address record keeps its original AFDC point. The 250 m threshold checks address consistency. It neither guarantees GPS accuracy nor sets a road projection cutoff. Census interpolates address ranges and cannot establish the observed charger position or vehicle entrance. OSM objects at the same address do not replace native coordinates. The coordinate workflow uses no record-specific manual overrides.

[charger_resolution.py](../../src/evrptw_cle/charger_resolution.py) implements this rule. The component builder supplies no OSM charging POIs.

### 5.3 Resolve colocated records, access eligibility and conflicts

Location identity requires **identical native coordinates and a complete normalized street/state/ZIP5 key**. Normalize case, punctuation, street directions and suffixes. A full key requires a house number, street, state and ZIP5. Matching identifies aliases at identical coordinates without clustering by an arbitrary distance.

- Identical coordinates and complete address yield one location with every AFDC member ID retained.
- Identical complete addresses with different native coordinates remain separate locations.
- If coordinates coincide but addresses differ or any address in the collision is missing, isolate the conflicting members without choosing which coordinate is correct.
- A single record with an incomplete address and no coordinate collision keeps its own identity.

Source status E and public access are inventory requirements. Access details or free text can restrict use to employees, residents, government vehicles or a private fleet, or indicate removal or permanent closure despite structured status. Record such members as ineligible or pending verification with a standard reason. Keep the source access and validity decisions. Preserve opening hours, restrictions, network and fees as reported. Public access does not imply 24-hour availability.

One eligible member can support a colocated location. Conflicting or ineligible members cannot establish equipment eligibility there. Retain the members table and equipment configurations after grouping. Never sum ports or power across source aliases or infer location_total_ports from the number of alias rows.

See assign_charging_locations and collapse_charging_locations in [charger_locations.py](../../src/evrptw_cle/charger_locations.py).

### 5.4 Separate location eligibility, road access and vehicle compatibility

Connect original AFDC points to the same physical directed road network as customers and depots, using charging-specific access checks. Keep the local projection, connector, road direction, access paths and reasons for unconfirmed access with the location. The projection leaves the original point intact. A road distance flag at 250 m supports quality checks and never triggers automatic deletion.

Three independent eligibility flags determine a combined fourth flag.

| Field | Meaning |
| --- | --- |
| potential_location_eligible | Meets static rules for coordinates, source identity and public access |
| road_accessible | Local road access is confirmed |
| reference_vehicle_compatible | An eligible native equipment configuration at the location is compatible |
| charging_parameter_eligible | All three conditions hold |

Evaluate road access and compatibility on their respective objects independently. A reachable location may offer only incompatible connectors. A location with compatible equipment may lack confirmed access. Retain the complete potential inventory and all configurations.

The shared road model permits travel on ordinary private roads. Evaluate and store native road prohibitions separately from each station's public or restricted access conditions.

See build_charging_layers in [charging_component.py](../../src/evrptw_cle/charging_component.py) and [charging_road_access.py](../../src/evrptw_cle/charging_road_access.py).

### 5.5 Enumerate compatible configurations at each location

Stage 1 retains the original equipment inventory and defines a named reference profile. The **2025 Rivian Commercial Van Delivery700** accepts up to 11 kW on AC J1772 and 100 kW on DC CCS1/J1772COMBO. The profile assumes no adapters. See [page 6 of the manufacturer's 2025 QuickRef v17](https://assets.ctfassets.net/2md5qhoeajym/5FQcJgfAOa4vDYu9rWwEYO/2fa75339d6e533532ba08bf395275015/RCV-QuickRef-v17.pdf). The document was archived at 2026-10-27T00:02:24.249136Z. [charging_parameter_contract_v1.json](../../configs/charging_parameter_contract_v1.json) stores its SHA digest, page and vehicle attributes.

First verify source member eligibility and link equipment by station ID, address and coordinates. Then enumerate AC and DC modes by connector. The 1 m coordinate tolerance checks source consistency independently of road access distance. Unknown vehicle clearance remains uncertain. This van's GVWR is 9500 lb. A Class2/LD label alone cannot establish connector incompatibility.

Enumerate AC and DC separately. A location offering only CHAdeMO for DC can still qualify through colocated J1772 AC. Missing power provides no evidence about connector compatibility.

### 5.6 Assign power, apply vehicle limits and select one configuration

Each eligible, compatible configuration retains reported_power_kw and a power quality flag. Treat nonfinite or nonpositive power as unknown. For reported J1772 L2 power above 19.2 kW, preserve the value and QA flag but treat the rating as unknown for assignment.

For a confirmed compatible configuration c, assign power by mode m and apply the reference vehicle's input limit.

$$
P_c^{assigned}=\begin{cases}
P_c^{reported},&\text{reported power is valid},\\
m_m,&\text{compatibility is confirmed and reported power is unknown},
\end{cases}
\qquad P_c^{ref}=\min(P_c^{assigned},P_{max,m}^{ref}).
$$

In the frozen reference workflow, compute national mode medians from the specified AFDC inventory. Compute one value each for AC and DC and use the corresponding value across cities.

1. Read national station and equipment records and the archived Census address checks before clipping by city. Apply the US/ELEC/public/status E filters, coordinate eligibility, coordinate conflict and access rules in this section. Do not mask facility classes or derived buffers. Address records without supporting checks remain unconfirmed under the same rules, with no manual coordinate substitution.
2. Link equipment to eligible members by AFDC ID using the same address, coordinate and access consistency rules. For AC J1772 and DC CCS1 separately, include equipment observations with a positive count for the corresponding connector.
3. Use only valid native reported power values for calibration. Exclude nonpositive, nonfinite and flagged J1772 L2 values. The median calculation excludes missing and imputed values.
4. Weight each observation by the source connector count for that mode. Sort reported power in ascending order and take the first value where cumulative weight reaches half the total weight.

$$
m_m=\inf\left\{p:\sum_{c:P_c^{reported}\le p}n_{c,m}\ge
\tfrac12\sum_c n_{c,m}\right\}.
$$

Weights count ports of the relevant mode in source equipment observations. Never infer total location capacity across AFDC aliases or count duplicate extractions of the same equipment and connector twice. Compute statistics before applying the vehicle cap and independently of city road access. Record mode medians, valid sample counts, weight totals, eligibility and QA rules, input SHA digests and build version for all cities. [us_national_charging_power_medians_v1.json](../../configs/us_national_charging_power_medians_v1.json) records the statistics, sources and build parameters. Each run identifies the version it uses.

Apply these priorities to select a configuration at each location.

1. Prefer configurations with valid reported power.
2. Within the preferred tier, choose the highest power after applying the vehicle cap.
3. Break ties in stable order by AFDC ID and equipment source row.

Selecting the fastest compatible configuration therefore depends on source eligibility, priority for reported values and vehicle limits. For example, the reference van caps colocated DC ratings of 150 and 350 kW at 100 kW each. A stable tie-break selects one, without summing them to 500 kW. If the only choices are compatible AC with 7 kW reported and DC with unknown power, the reported value takes priority and the 7 kW configuration wins. The imputed DC alternative remains in the configuration table. Taking the maximum assigned_power unconditionally would give a different rule.

Retain reported, assigned, vehicle_cap and capped_pre_derating power along with selected_configuration_id and source flags. **Stage 1 applies no 0.9 multiplier.** It leaves the actual fleet, battery, range, visit sequence and full charging policy open. Any Stage 2 derating belongs in the scenario configuration and should be applied once.

Equipment assignment starts in select_reference_configurations in [charging_parameters.py](../../src/evrptw_cle/charging_parameters.py). The shared run configuration supplies connectors, the 11/100 kW reference limits and power QA rules. Store original equipment power separately from the reference profile.

### 5.7 Build location, member and equipment configuration tables

`chargers.parquet` contains one row per charging_location_id with the three eligibility flags, selected configuration, original point and road access. `charging_members.parquet` stores the original AFDC station members. `charging_configurations.parquet` retains traceable equipment configurations. A new reference profile can reuse the native inventory, including locations that were incompatible with the previous vehicle.

## 6. Server inputs, processing order and outputs

### 6.1 Input contract

| Input | Required content |
| --- | --- |
| City and boundary | City ID, WGS84 service boundary, local metric CRS and membership rules |
| Shared OSM source | PBF or extract from the same snapshot, complete facility and park geometry, native identities, members, tags and source SHA digest |
| Shared road network | Directed routing and purpose-specific access graphs from the main specification, reference SCC, native edges and speed identifiers |
| AFDC data | Frozen station and equipment CSVs, Census checks linked to the original input and the corresponding manifests |
| Run configuration | Facility alias settings, Address checks, equipment binding, reference connectors and limits, power QA rules |
| Recomputed mode statistics | AC and DC medians from the frozen national AFDC inventory under Section 5.6 and their source manifest |

All cities use the same rules and run configuration structure. City inputs determine the actual geography, CRS and road data. Save intermediate evidence and results in the following order.

### 6.2 Depot pseudocode

```text
objects := read_osm_logistics_evidence(common_snapshot, city, service_boundary)
objects := preserve_native_ids_geometries_tags_and_members(objects)
candidates, context := classify_A_B_C(objects)  # A and B are candidates. C provides context.

facility_groups := deduplicate_native_objects_and_facility_aliases(
    candidates,
    point_alias_m = config.point_alias_m,
    overlap_fraction = config.overlap_fraction,
    complete_address_m = config.complete_address_m,
    bounded_alias_group_span = true
)
park_membership := resolve_explicit_logistics_park_identity(objects, context)
groups := merge_facility_groups_with_explicit_park_membership(
    facility_groups, park_membership
)  # Generic industrial context alone never merges facilities.

members := anchor_each_source_member(
    groups.members, common_directed_road_context, purpose = delivery
)  # Allow ordinary private roads. Enforce native restrictions, directions and physical barriers.
canonical := choose_member_per_group(
    members, order = [available DESC, candidate_id ASC]
)
write_depot_locations_members_membership_and_access(canonical, members, groups)
```

The A/B classifier skips exclusions based on sensitive facility classes or names. Explicit access restrictions still apply according to the intended use and original geometry. Store park identities separately from source facility aliases so that membership in each location remains traceable.

### 6.3 Charging pseudocode

```text
national_members := resolve_afdc_native_coordinates(stations, census_aux)
national_members := apply_public_operating_source_and_access_qualification(
    national_members
)  # Apply no facility class mask.
national_locations, national_members := assign_same_coordinate_address_identity(
    national_members
)
national_configs := bind_equipment_and_enumerate_native_compatible_modes(
    equipment, national_members, reference_profile
)
mode_medians := port_weighted_reported_power_medians(
    national_configs, power_QA = config.power_QA
)  # Compute statistics before imputation and vehicle caps.

members := native_points_assigned_to_city(national_members, service_boundary)
locations := collapse_members_preserving_all_sources_and_access(members)
configs := compatible_configurations_for_city(national_configs, members)
configs.assigned := reported_if_valid_else_mode_median(configs, mode_medians)
configs.capped_pre_derating := min(configs.assigned, reference_mode_cap)
selected := choose_one_configuration_per_location(
    configs,
    order = [reported DESC, capped_pre_derating DESC, AFDC_ID ASC, unit_row ASC]
)

locations := anchor_afdc_native_points(
    locations, common_directed_road_context, purpose = charging
)
locations.charging_parameter_eligible := (
    locations.potential_location_eligible
    AND locations.road_accessible
    AND locations.reference_vehicle_compatible
)
write_charging_locations_members_configurations_and_access(
    locations, members, configs, selected
)  # Stage 1 applies no 0.9 multiplier.
```

During calibration, national_configs retains both valid and missing power states. Only valid reported values enter the medians. Assign missing values later at the city level to avoid circularity. Equipment configurations come from eligible members. Road eligibility changes neither the original equipment attributes nor the national sample.

### 6.4 Output contract

| Output layer | Main fields and interpretation |
| --- | --- |
| Canonical depots | Location and group IDs, interior representative point for membership, explicit park identity, selected member, location and road eligibility |
| Depot members | Native OSM IDs, tags, full geometry, A/B evidence, facility aliases, park membership, grouping reasons and individual access |
| Charging locations | charging_location_id, original AFDC point, membership, static eligibility, road access, reference compatibility, selected configuration and connection |
| Charging members | AFDC ID, original coordinates, Geocode Status, address checks, location identity and conflicts, access, hours and network |
| Charging configurations | Original equipment row, member ID, mode, connector, ports, reported power, QA, assigned power, cap, capped power before derating and selection flag |
| Access | Anchor, connector, native directed edge, entry and exit gateways, required terminal paths and costs on the same road network |
| Manifest and configuration | Input SHA digests, source, rule and implementation versions, metric CRS, parameters, national mode median sources and output identity |

Count member rows, locations, compatible configurations and port weights separately. Keep location eligibility, road eligibility and reference compatibility distinct. Subsequent server measurements populate the corresponding tables.

## 7. Implementation and output provenance

| Responsibility | Code |
|---|---|
| Native depot candidates and evidence of use | `depot_candidates.py` |
| Facility aliases and explicit park identity | `depot_grouping.py` |
| Depot member access and location representatives | `facilities.py`, `cle_assembly.py` |
| Native AFDC coordinates and auxiliary checks | `charger_resolution.py` |
| Colocated charging records, members and conflicts | `charger_locations.py` |
| Native compatible equipment, power provenance and reference configurations | `charging_parameters.py` |
| Charging locations and shared road access | `charging_component.py`, `charging_road_access.py` |
| Shared routing and purpose-specific access | `local_road_access.py`, `delivery_access.py`, `terminal_access.py` |

Files live in `src/evrptw_cle/`. Run `evrptw-cle stage1 components ... --component all` to build and assemble the layers with the shared configuration. Each manifest records input SHA digests, rules, native edges and selected equipment. Report facility members, canonical locations and road-accessible locations separately.
