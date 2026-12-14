# Market Research and Provider Evaluation

Status: desk research plus research plan, not a completed market validation. Sources accessed 2026-11-21. Dynamic pages may lag actual service; recheck before contracting or pricing.

## Evidence and hypotheses

| Question | Evidence / uncertainty | Product implication |
|---|---|---|
| Established app competitors | Yandex publishes Khiva and Urgench tariff pages; this supports competitor presence, not live driver supply or market share | Compete on verified reliability and local support; conduct real booking observations |
| Competitor fares | Khiva page displayed a 2,500 UZS entry fare but also an end date of 2026-10-20, before this research date | Do not use that amount as today's price or set our tariff from it |
| Informal / telephone dispatch | Likely alternatives, not measured in this work | Interview residents and operators; list actual business names only after verification |
| Visitor/hotel demand | Hypothesis, not measured demand | Test landmark pickup and bilingual instructions; defer airport/cross-city launch |
| Road/address quality | No Khiva/Urgench field benchmark performed | Map-provider choice remains conditional |

Competitor sources: [Yandex Khiva tariff](https://taxi.yandex.uz/khiva/tariff/), [Yandex Urgench tariff](https://taxi.yandex.uz/ru_uz/urgench/tariff/). Website presence does not establish current booking coverage at a given address/time. No market-size or revenue forecast is asserted.

## Research to complete before pilot

Proposed sample: 20 residents across neighborhoods and age groups, 15 drivers, 5 hotel/business contacts, and 30 observed quotes/trips at different staffed hours. Obtain consent; record anonymized notes. Ask about last actual trip, pickup failure, cost, cash change, smartphone/network constraints, trust and support experience. For drivers, measure deadhead time, fuel/maintenance costs, current fees and acceptable settlement frequency. Do not rely only on hypothetical willingness to pay.

Create a scored competitor sheet: date/time, legal pickup, visible quote, actual final fare, ETA versus actual arrival, cancellation, support response and language. Use truthful accounts and normal service use. Decide service area and unit economics only after this evidence. Expansion requires a separate Urgench supply and routing study.

## Map provider comparison

| Dimension | Google Maps Platform | Mapbox | Managed OpenStreetMap-based stack |
|---|---|---|---|
| Khiva / Urgench roads and search | Country coverage documentation exists; local landmark accuracy untested | Search/maps/routing available as products; local quality untested | Depends on OSM data and chosen geocoder/router; local quality untested |
| Geocoding / addresses | Places and geocoding products; test Uzbek Latin, Cyrillic, Russian and landmarks | Search/geocoding products with storage modes; benchmark local names | Contracted geocoder required; validate transliteration and POIs |
| Route / ETA / navigation | Separate Routes and navigation capabilities and coverage; verify chosen SKU | Directions/matrix/navigation products; SDK integration and trip billing need evaluation | Hosted OSRM/Valhalla or equivalent provider; traffic/ETA often needs separate source |
| Mobile map UI | Mature native SDK integration; verify Flutter wrapper support | Custom styling and Flutter SDK assessment required | MapLibre-compatible rendering with licensed tile supplier |
| Cost model | Per SKU/event with tiers; maps, search, routes and matrices are separate | MAU, requests or navigation trips depending on product | Vendor subscription/usage plus operations; self-hosting has labor and infrastructure costs |
| Restrictions | Review display, attribution, caching and mixed-provider terms | Temporary versus permanent geocoding and attribution terms must match retained data | ODbL attribution/data obligations plus tile/geocoder provider terms |
| Solo developer burden | Managed services reduce operations | Managed services reduce operations | Managed option acceptable; full tile/search/routing hosting adds substantial work |

Primary references: [Google coverage](https://developers.google.com/maps/coverage), [Google SKU pricing](https://developers.google.com/maps/billing-and-pricing/pricing), [Google service terms](https://cloud.google.com/maps-platform/terms), [Mapbox pricing](https://www.mapbox.com/pricing), [Mapbox geocoding API and storage modes](https://docs.mapbox.com/api/search/geocoding/). Product existence is not proof that all features work well in these cities.

Public OSM tiles have limited donated capacity and no SLA; attribution/caching and usage restrictions apply. Public Nominatim has an application-wide maximum of one request/second and forbids client autocomplete. Neither public service is the proposed production backend. Use a contracted provider with sufficient rights, or budget a separately operated stack. [OSMF tile policy](https://operations.osmfoundation.org/policies/tiles/), [Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/).

## Selection experiment and recommendation

Shortlist Google and a managed OSM-based vendor; include Mapbox in the same test. Provision no paid accounts until an authorized account owner and budget are agreed. Score 50 lawful origin/destination pairs across Khiva and Urgench, including narrow streets, outskirts, landmarks and prohibited access. Conduct 10 supervised routes. Weight route safety/accuracy 35%, address/landmark retrieval 25%, ETA quality 15%, total cost 15%, integration/terms 10%. Any unsafe routing or incompatible retention rights is a veto regardless of score.

Proposed acceptance: at least 95% of test pairs route legally, at least 90% of known places appear within the top five search results, p95 quote dependency latency under two seconds on the tested network. These are evaluation targets, not results. Retain operator-maintained lawful pickup points for confusing landmarks.

Recommendation: buy managed maps/search/routing for the pilot, use external navigation links, and implement a narrow backend adapter (`search`, `reverse`, `route`, optional `matrix`). Keep vendor identity, measurement time, attribution and permitted retention attached to results. Rendering SDKs still require client work to change; an abstraction cannot erase licensing restrictions or make SDKs interchangeable.

Cost worksheet: `map MAU/loads + search sessions/requests + route requests + matrix elements + navigation trips + support/tax/FX`. For 3,000 hypothetical monthly rides, estimate 2 quotes per booking and up to 5 shortlisted driver ETA calculations per search round; include unsuccessful bookings and abuse. Price each SKU with current vendor quotes and quotas. Set alerts at 50/80/100% of approved spend, with graceful booking shutdown before uncontrolled costs. No “free forever” assumption.

## Assumptions, dependencies, unresolved decisions

D04: willingness to pay and driver economics; D06: map provider and retention rights; D09: exact area/hours. No interviews or device/map measurements have been conducted. Sources supply desk evidence only. Legal sources and required professional checks are in BUSINESS_REQUIREMENTS and PRIVACY_POLICY_REQUIREMENTS.
