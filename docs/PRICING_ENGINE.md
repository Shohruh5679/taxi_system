# Pricing Engine

Status: proposed canonical fare contract, 2026-11-21. No production tariff has been approved.

## Upfront fixed fare

For a fixed pickup/destination in one area, the server obtains a route and issues a 120-second FareQuote. Passenger sees category, full fare, currency, route estimate, validity and cash terms. Booking consumes the quote once and freezes its rule and measurements. At completion final fare equals the accepted quote. Live GPS, detours, waiting and traffic do not silently increase the fare. No destination editing, stops, surge, paid cancellation or promotions in MVP.

The word “estimate” applies to route distance, travel time and pickup ETA; the accepted **price** is fixed under this pilot policy. Before booking, a refreshed route/rule may yield a new quote and requires explicit acceptance. If fixed fares fail legal or economic review, a metered model requires a reviewed change across API, UI, database and tests; do not implement it silently.

## Formula and units

Money uses integer minor units in storage and JSON, with UZS exponent 2: 20,000 UZS = 2,000,000 minor units. Display whole som for pilot fares. Never use binary float for money. Route length is integer meters; duration integer seconds; commission and multiplier use integer basis points. Decimal/rational arithmetic retains precision until final rounding.

`raw_minor = (base_minor + per_km_minor * distance_m / 1000 + per_minute_minor * duration_s / 60) * category_multiplier_bps / 10000`

`fare_minor = ceil_to_increment(max(minimum_minor, raw_minor), rounding_increment_minor)`

Pilot defaults: multiplier 10000; rounding increment 10000 minor units (100 UZS); wait/cancellation/additional fees/discounts 0. Rates, minimum and rounding are versioned per area/category; values are proposed, not seeded as production configuration. Base/minimum/rates ≥0, multiplier >0, rounding increment >0. Backend limits route length/time and total fare to approved business caps (D04) before issuance; outliers need a new route or support, not an unbounded quote.

Worked test fixture only: base 3,000 UZS, minimum 5,000, 1,500 UZS/km, 0 UZS/min, distance 4,200 m, multiplier 1.0. Raw = 9,300 UZS; rounded fare = 9,300 UZS = 930,000 minor. At 10% commission, commission=93,000 minor and driver net=837,000 minor. These figures are not local market evidence or approved tariffs.

## Configuration and snapshots

PricingRule has area/category, effective range, version, active/published state, all parameters and creator/reviewer. Publishing acquires an area/category lock and prevents overlapping published time ranges with a database exclusion constraint. Referenced formula parameters cannot be modified; publish a new version. Publication may atomically close a predecessor's future effective range as audited scheduling metadata, but never changes a quote or ride snapshot. The same scheduling rule applies to CommissionRule and ServiceArea versions. Disable new bookings without invalidating active ride prices. Quote records provider and measured time, distance/duration and price components; retain provider geometry only if contract permits. Passenger-supplied text may label a pin, but never supplies route length or money.

FareBreakdown is one immutable completion record per ride: accepted quote, base/distance/time components, multiplier, minimum top-up, rounding delta, discounts/fees zero, final total and currency. Keep pre-rounded component numerators/decimal values or their exact calculation inputs so recomputation reproduces total; do not independently round each component. CommissionRule is snapshotted on booking; commission = half-up(`fare_minor * rate_bps / 10000`) with driver net as remainder. Require commission between 0 and fare. Tax-inclusive/exclusive treatment and receipts require D02 approval before publication.

## Failure and cancellation rules

No route → no quote; provider timeout → 503 `routing_unavailable`; out-of-area → 422 `outside_service_area`; expired quote → 409 `quote_expired`; duplicate quote consumption → same ride for the same valid idempotent request, otherwise 409. During a healthy booked ride, provider outage has no effect on locked fare. Cancellation before start or incident abort has zero fare and no earning/commission; retain quote and state history for dispute investigation, not a completed-fare record.

Cash collected status is a separate payment workflow. A correction never mutates quote/fare/commission history: use approved Refund/FinancialAdjustment and reversal journal with evidence. Future waiting fees, discounts, tolls, cancellation charges or metered fares need their own event timestamps, approval, legal review, API/UI disclosure and test cases before activation.

## Assumptions, dependencies, unresolved decisions

D04 approves rates, caps and commission; D02 confirms fare/tax legality; D06 confirms route coverage and data rights. Dependencies: pricing publication permissions, service-area versioning, map adapter and immutable financial records. Required tests: rounding boundaries, zero/negative/huge inputs, concurrent publication, DST-independent effective times, stale quotes, tampered payloads and completion replay.
