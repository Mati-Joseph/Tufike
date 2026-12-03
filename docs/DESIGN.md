# Tufike Design System & Low-Fi Wireframes (Phase 2)

## 1. Brand & Visual Tokens
- **Logo Text:** `TUFIKE`
- **Fonts (2):**
  - Headings: `Plus Jakarta Sans`
  - Body / UI: `Inter`
- **Color Palette:**
  - Primary: `#1B5E3A` (Forest Green)
  - Accent: `#C85A17` (Terracotta)
  - Background: `#F8F9F6`
  - Surface: `#FFFFFF`
  - Text Primary: `#141A17`
  - Text Secondary: `#526059`
  - Border: `#DCE3DF`
  - Verified: `#1E7E48` | Unverified: `#A16207` | Error: `#B91C1C`
- **Approach:** Mobile-first (`390px` primary viewport), thumb-friendly tap targets, no guessed prices (always show `Unverified` when unconfirmed).

## 2. User Stories
1. **Visitor:** Filter destinations by price, category, and county; view fees, activities, guides, and pitstops on mobile.
2. **Trip Member:** View shared trip dates, activities, and per-person cost; join via invite link.
3. **Trip Owner:** Choose dates, select/skip activities with live per-person cost updates, and invite members.
4. **Guide:** Apply to be a guide and share profile, ratings, and WhatsApp contact.
5. **Admin:** Approve or reject pending guide applications.

## 3. User Flow
`browse` → `destination` → `trip` → `invite` → `plan`

## 4. Wireframes & Screen States
- **Home + Filters (`price`, `category`, `county`):** Loading skeletons; empty state with filter reset; error state with retry.
- **Destination Page (fees table by visitor category, activities, guides, pitstops):** Loading skeleton; empty/unverified fallbacks per section; error state with retry.
- **Trip Builder (dates, select/skip activities, live cost per person):** Loading state; empty activity selection notice; validation/save error state.
- **Group Invite + Members List:** Loading state; solo/empty invite prompt; error state with retry.
- **Guide Profile + Ratings + WhatsApp Button:** Loading state; no-ratings fallback; not-found/error state.
- **Guide Application + Admin Approval Screen:** Submitting/loading states; empty pending queue; field/action error states.

## 5. PRD MVP Scope Alignment
Includes only MVP browse, destination details, trip builder, group invite/members, guide profile + WhatsApp CTA, and guide application + admin approval. Non-MVP items remain out of scope for v1.
