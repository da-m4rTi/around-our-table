# Architecture

One installation contains one household. The Vue 3 client and Django ASGI server share an origin. PostgreSQL holds accounts, server-side sessions, OAuth clients, photo ownership and the household document. Uploaded photos live in a separate volume. UI assets, icons and fonts are bundled.

The household document is one versioned JSON aggregate. One row lock serializes changes. Browser commands submit the version and the currently selected profile. The server verifies both plus the authenticated permissions and CSRF token before accepting a write. Agents also use versioned writes, except for atomic queue claims and correlated results. The intentionally coarse revision may require a reload after an unrelated edit. This design targets a family-sized dataset.

## Planning

A week starts on Monday in the configured time zone. Published meals and the working draft are separate. A draft starts as a copy. Recipe edits create a new recipe ID when older publications refer to the original. Multiple dishes can occupy a slot for disjoint groups. Manual entries are locked to agents until the planner unlocks them. Availability exceptions override recurring absences. A specific meal exception takes precedence over a day exception.

The voting score is the sum of each participant's latest vote from −1 to +2. Abstentions are absent. A tie favors the dish or sponsor least recently represented. Recommendations remain advisory. Draft validation checks explicit review, recorded exclusions, dietary categories, participants and reserved leftovers. External agents perform menu selection.

Shopping totals are computed from the published servings, using decimal arithmetic for compatible units. Only explicitly compatible units converge. Checked quantities survive recalculation, with larger requirements reopened. A cart approval references an offer, a fingerprint of a recent reported cart and the current list. One claim consumes it. The external agent must implement its own final preflight and never replay an uncertain write.

## Data boundaries

Browser access uses session cookies. OAuth clients have independent grants. Agent tools share the same planning rules. There are no embedded model calls, retailer connectors or external calendar clients. The network boundary is a trusted HTTPS proxy. Test mode is restricted to development and CI.

## Assets

Generated food photographs are local. Fraunces and DM Sans are distributed under their respective font licenses. Lucide icons are used under the bundled Lucide license.
