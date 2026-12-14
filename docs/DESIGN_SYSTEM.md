# Design System

Status: proposed visual and interaction tokens, 2026-11-21. No pixel-perfect mockups or implemented widgets exist.

## Identity and foundations

Use a restrained palette inspired by Khiva's tilework: deep teal primary `#0B5D5E`, warm neutral surface `#F7F5F0`, white cards `#FFFFFF`, ink `#17252A`, muted text `#526268`, amber accent `#F2B84B`, error `#B3261E`, success `#1B6B3A`. Accent amber uses dark text. Colors are proposed; test each actual foreground/background combination to WCAG AA rather than assuming a token guarantees contrast. Do not copy competitor assets, illustrations or distinctive screen compositions.

Material Design 3 is the Flutter base; Tailwind tokens expose equivalent spacing/type/color values for Next.js. Typography: system sans first, with a tested font supporting Uzbek apostrophes, Russian Cyrillic and future English. Sizes: display 28/34, title 22/28, section 18/24, body 16/24, label 14/20; money and next action remain visible at large text sizes. Use tabular digits for offers, totals and driver statements.

Spacing scale: 4, 8, 12, 16, 24, 32, 48 logical pixels. Mobile horizontal margins 16; card radius 16; button radius 12; minimum touch target 48×48; map controls at least 48 with separation from attribution. Desktop content max-width 1440 with 24-pixel gutter; dense financial tables still keep keyboard and readable row targets. Small-screen staff view stacks filters/details and preserves amounts.

## Reusable components

| Component | Behavior / states |
|---|---|
| PrimaryButton | Single main action; enabled/loading/disabled; spinner with stable label and width; no double-submit |
| PhoneField / OTPField | Explicit country prefix, paste/autofill, accessible countdown; never log value |
| LocationField | Search/manual pin/curated landmark; clear source and selected label |
| FareCard | Whole som, cash icon+text, fixed-price explanation, expiry; no hidden fees |
| DriverCard | Approved portrait/name/plate/color/category; call/support buttons with current permission |
| StatusBanner | Icon + text + severity; reconnect/stale state uses timestamp, not only color |
| OfferCard | Server-based deadline, fare, approximate pickup and accept/reject; expire disables actions |
| SafetyAction | Always reachable on active ride; clear call/support behavior and coverage limits |
| DocumentTile | Required type, upload/scanning/rejected/approved/expired, actionable rejection |
| MoneyRow | Label, UZS value, accrual/collection qualifier; no ambiguous “balance” |
| ConfirmSheet | Consequence/reason/primary action; used for cancellation and sensitive staff writes |
| AuditPanel | Actor, time, reason, immutable events; redacted personal information |

## Accessibility, language and motion

Screen-reader labels announce ride status and actionable errors without announcing every map location. Provide text equivalent for maps: pickup label, destination, driver/vehicle and last update. Contrast targets 4.5:1 normal text and 3:1 large text/UI boundaries; measure during phase 2. Test 200% text scaling, TalkBack/VoiceOver, keyboard focus, reduced motion and color-vision differences. No task depends on swiping, color or animation alone.

Use Uzbek and Russian string catalogs with pluralization and locale-aware number/date formatting. Show currency as UZS or local som label consistently; never confuse minor units with displayed units. Keep backend enums English/stable and translate in clients. Dates display Asia/Tashkent unless user context explicitly requires otherwise; logs are UTC. English localization keys exist but untranslated English is not a launch promise. Allow labels to expand by at least 40% and test real translated content.

Transitions 150–250 ms, reduced-motion alternative, no endlessly moving driver markers without real data. Keep map attribution visible. Haptic/audio offer cues respect settings and accessibility; background notification behavior must be tested, not assumed. Error messages say what happened and what can be done, without exposing internal permission codes or stack traces.

## Wireframe direction

Passenger home: top pickup/destination search, central map, lower fare/category sheet, reachable support/profile. Assigned ride: map above driver/vehicle card, ETA freshness, PIN, then contact/cancel actions. Driver home: status/earnings summary, map, prominent online toggle; offer overlays large fare and countdown. Dashboard: left navigation, area/date header, metrics with definitions, live rides table/map, side detail/audit drawer. Detailed per-screen states appear in UI_UX_GUIDELINES.

## Assumptions, dependencies, unresolved decisions

D15 approves brand/name/assets and translated wording. Design depends on accurate backend allowed_actions and privacy-safe projections. Validate wireframes with at least five passengers and five drivers, including low-cost devices and weak networks. No graphical assets or new visual tooling is necessary for this documentation phase; visual prototypes are phase 2 after review.
