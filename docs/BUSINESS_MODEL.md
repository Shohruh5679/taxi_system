# Business Model and Cash Accounting

Status: proposed, 2026-11-21. All financial examples are hypothetical, not tariffs or forecasts.

## Value and acquisition

Passengers buy dependable pickup and a known fare. Drivers receive verified demand and understandable records; the platform earns a disclosed commission on completed trips. The operator must fund support, verification and compliance before expecting scalable growth. Recruit supply within one area first; match customer acquisition to staffed hours and available drivers. Avoid discounts that create trips with negative contribution or unfunded driver obligations.

Proposed pilot incentives: onboarding help, transparent weekly statements and a limited commission waiver only if explicitly funded and configured as an approved commission rule. No cash referral reward or promo-code redemption in MVP. Retention hypotheses are reliability, courteous service and fair complaint handling; validate with repeat-use cohorts and interviews.

## Unit economics

Let F = fare, c = commission fraction, v = variable platform cost per completed ride, i = incentive, l = commission collection loss. Contribution per ride = `F*c - v - i - l`. Monthly break-even completed rides = `fixed operating cost / positive contribution per ride`. Driver net = `F - F*c - fuel - maintenance allocation - applicable tax - unpaid time costs`. Platform contribution is not driver income.

Illustration only: F=20,000 UZS, c=10%, v=700, i=0, l=100 gives contribution 1,200 UZS. With hypothetical fixed costs of 6,000,000 UZS/month, break-even is 5,000 completed rides/month before founder pay, tax or omitted costs. At 5% commission with the same assumptions, contribution falls to 200 and break-even becomes 30,000. This sensitivity demonstrates why actual provider, support and collection costs must be measured before adopting a rate.

Budget categories: local legal/accounting, company registration, insurance, driver checks, SMS OTP including failed attempts, map/search/routing, compute/storage/backup, observability, app-store/dev hardware including macOS access, mobile data/testing, support shifts, marketing, charge disputes and contingency. Obtain written vendor quotes; track recurring and one-time costs separately. No verified budget exists yet (D05/D07/D08).

## Cash settlement and auditable records

The local demo now records a pending cash payment, a driver earning and a balanced commission accrual in the completion transaction. It records the driver's cash report separately. New demo quotes capture a 10% commission. Quotes issued before the billing migration retain a 0% rate, and rides completed before it stay in history without retroactive financial records. Authorized settlement, finance resolution and fiscal receipts remain planned. [Local demo instructions](../README.md)

Cash paid to a driver is not money held by the platform. `DriverWallet` is a commission statement projection, not a withdrawable stored-value account. Use clear labels: gross completed fares, commission accrued, driver net before expenses, reported cash collected, disputed cash, commission paid and outstanding commission.

At ride completion, one transaction freezes FareBreakdown, creates Payment(cash,pending), DriverEarning and PlatformCommission, and posts the commission journal. Each has a unique ride/source key. This records accrual even if cash collection is disputed; a later approved correction uses a reversal rather than deleting history.

| Event | Journal debit | Journal credit | Other evidence |
|---|---|---|---|
| Complete fare 20,000, commission 2,000 | Driver commission receivable 2,000 | Platform commission revenue 2,000 | Gross earning 20,000; commission 2,000; net 18,000 |
| Driver reports cash collected | No platform cash entry | No platform cash entry | Payment changes pending → collected_reported with driver/time |
| Confirm driver commission remittance 2,000 | Settlement clearing 2,000 | Driver commission receivable 2,000 | Bank/deposit reference or signed cash receipt; finance reviewer |
| Approved full commission reversal | Platform commission revenue 2,000 | Driver commission receivable 2,000 | Reversal linked to original journal and support decision |
| Verified return of an existing driver commission credit | Driver commission receivable 2,000 | Settlement clearing 2,000 | Approved bank/cash return evidence; cannot exceed actual driver credit |

Settlement clearing is reconciled to the business bank/cash book by the accountant. Refuse a new commission settlement greater than outstanding debt at approval time. If a commission reversal follows an earlier settlement, the driver may have a credit balance: show it as commission credit, not spendable passenger money. It offsets future commissions only under approved terms, or is returned through an evidence-backed `commission_credit_return` adjustment with independent finance verification; no unverified return journal is posted. Refunds to a passenger are not implied by a commission reversal. A cash refund is a separate `Refund` record with amount, reason, payer, evidence and verification. Never show “refunded” merely because support approved a request. Original earnings stay immutable; statement totals include signed adjustments and reversals.

Payment states: pending → collected_reported or disputed; collected_reported → disputed; disputed → collected_reported or uncollected only via approved finance resolution. There is no `paid` assertion of independent cash verification. PaymentEvent records every transition. Proposed settlement weekly, with a configurable outstanding-commission limit reviewed before offers; no automatic interruption of an active ride for debt.

Finance adjustment: initiator proposes amount/reason/evidence, a different authorized finance reviewer approves, service posts an exactly-once balanced reversal/adjustment. If only one staff member is available, high-risk adjustments wait; the second reviewer can be an authorized adult accountant. Pending cash collection and open debt do not rewrite completed ride status.

## Future electronic payments

Click/Payme integrations require provider contracts, tax review, webhook authentication, deduplication, provider-side verification, refund handling and reconciliation. Provider adapters expose create/check/refund/verify-callback operations; cash uses report/resolve instead of pretending to be an electronic provider. Never store card details. No electronic charge, wallet top-up or withdrawal endpoint is enabled in MVP.

## Assumptions, dependencies, unresolved decisions

D04 selects tariff/commission after interviews; D05 approves cost ceilings; D02 settles fiscal/receipt obligations and collection authority; D12 defines debt limits and resolution evidence. Accountant approval of journal mapping and tax treatment is mandatory before launch. [PRICING_ENGINE.md](PRICING_ENGINE.md) owns fare arithmetic; [DATABASE_DESIGN.md](DATABASE_DESIGN.md) owns immutable records; [API_SPECIFICATION.md](API_SPECIFICATION.md) owns actions.
