# Family Tree PRD

## Summary
Build a free, open-source family tree website for all age groups, with simple Hindi/English UI, password login in Phase 1, verified family graph management, readable tree exploration, strict privacy controls, and admin-backed trust workflows. Phase 1 focuses on profiles, tree viewing, family-code search, self-join requests, relationship approvals, duplicate reporting, FAQ/help guidance, and a separate admin workspace. Face search is postponed to Phase 2.

## Core Product Model
- Use a **hybrid tree model**: users start easily, but verified relationships become part of a shared family graph.
- Store relationships as **Person nodes** plus **Family/Couple units**, so children connect from the middle line between father and mother instead of attaching only to one parent.
- Account signup creates a verified living person node.
- Every user has exactly one primary family membership and may have zero or more secondary family memberships. Example: a husband can primarily belong to his own family and appear as a secondary member in his spouse's family tree.
- Secondary members must be visually identified in that family tree and their profile must show their primary family code.
- New users can search by Family Code, preview that family tree, and request to add themselves to the family as a primary member if they do not yet have a primary family, or as a secondary member if they already do.
- User self-join requests must go through approval by an upper/same hierarchy trusted member or admin.
- Regular users cannot directly add arbitrary relatives in Phase 1. For adding any other member, the FAQ directs users to contact admin with family code and member details.
- Admin can create name-only nodes for elderly, historical, deceased, or non-phone relatives.
- Admin is not part of any family tree. Admin has a separate workspace for approvals, node creation/deletion, family creation/deletion, and moderation.

## Phase 1 Scope
- Password-only login using mobile number and password.
- Signup with mobile uniqueness validation.
- Required profile fields: name, father name, date of birth, gender, living/deceased status.
- Optional fields: profile image, mother name, city/current location, permanent address, education, occupation, social links, other link.
- Mobile number required only for living account users; deceased relatives do not require mobile numbers.
- Profile page, dashboard tree page, people search page, family-code search/view page, public profile page, approval workflow, duplicate reporting, FAQ, and admin workspace.
- Search by name and exact phone number. Face/image search is Phase 2.
- Family invite link or Unique Family Code helps relatives preview the existing tree and request to add themselves instead of creating duplicates.
- Family tree preview tiles include a plus action for the logged-in user to request joining the family at a selected anchor member.
- Join requests capture requested membership type, anchor member, and a requester note.
- Admin approval/denial requires an admin comment and must show the requesting user's profile details before action.

## Privacy And Visibility
- **Tier 1: Connected family inside the same tree**  
  Full visibility of profile fields including DOB, exact address, social links, parent names, city, and phone number where available.
- **Tier 2: Public/logged-in users outside the tree**  
  Restricted visibility only: profile image, name, city, and father’s name.
- Hidden from Tier 2: DOB, exact address, social links, phone number, full family details, and sensitive relationship metadata.
- Password is never visible anywhere, including profile and admin views.
- Face match search is Phase 2 and must respect abuse controls, rate limits, and admin reporting when introduced.

## Search Requirements
- Name search is the primary search path.
- Phone search must be **exact match only**: user must enter the full 10-digit phone number; no partial matching or suggestion results.
- Exact phone search should return at most one matching profile.
- Image/face search is Phase 2.
- Search result tiles show profile image, name, city, and father’s name, with additional fields shown only after Tier 1 access applies.

## Tree Rendering And UI
- Use an **infinite pan/zoom canvas** like Google Maps; node sizes remain fixed and readable instead of shrinking to fit.
- Default view centers the logged-in user, shows 1 level up and up to 5 levels down where available.
- Clicking any relative smoothly recenters that node as the focal point.
- Use expand/collapse controls for upper and lower hierarchy, plus a global “Collapse all” reset to the default view.
- Use **lazy loading and smart collapsing**: distant branches auto-collapse into summary buttons such as `+14 relatives` to avoid clutter.
- Use subtle **generational swimlanes**: horizontal background bands for each generation to help non-technical users stay oriented.
- Deceased profiles display a distinct but gentle visual indicator, such as a grey ring around the profile photo.
- Nodes use circular photo/initials plus compact name label; long names truncate cleanly without changing node size.
- MVP tree rows may be rendered as horizontal generation tiles. Each level tile must contain its profile cards fully within the tile, and large sibling rows must scroll horizontally inside that level.
- In family preview mode, each visible member tile has a plus action to request adding the current user at that position.

## Duplicate Prevention And Resolution
- Family Code/invite links drop new users into the correct existing tree context and reduce duplicate tree creation.
- Family-code search is the preferred path for joining an existing tree.
- Users can request to join multiple family trees, but only one approved membership can be primary.
- Secondary family membership must not overwrite the user's primary family.
- During node creation, run contextual same-level similarity checks. Example: adding sibling “Amit” checks existing siblings and prompts: “We found an Amit linked here. Link to existing instead?”
- Duplicate checks should consider name, father name, mother name, DOB, gender, city, phone, face match, and same-level family context.
- Phase 1 includes “Report Duplicate” on profile menus; admin reviews and merges flagged nodes.
- Phase 2 adds a user-facing merge tool for approved upper-hierarchy members.

## Phase 2 Scope
- OTP login and WhatsApp integration.
- Friend requests, notifications, messenger page, request sent/received views, and chats between friends.
- User-facing duplicate merge resolution for trusted upper-hierarchy members.
- Field-level privacy controls if needed after real usage.
- GEDCOM import/export for open genealogy portability.
- Relationship path finder, birthdays/anniversaries, memories/photos, and richer moderation tools.

## Test And Acceptance Criteria
- A user can sign up with password, complete required fields, and view their tree without technical guidance.
- Deceased relatives can be created without phone numbers and show the deceased visual indicator.
- Public users outside a tree only see image, name, city, and father’s name.
- Connected family members see full profile details.
- Exact phone search returns no result for partial numbers and at most one result for a full 10-digit match.
- Tree remains readable on mobile and desktop with fixed node sizes, pan/zoom, focal recentering, smart collapse, and generation bands.
- A new user can search a Family Code, preview the tree, request primary/secondary membership at a selected anchor, and see the request move to admin approval.
- Admin can see pending join request profile details, approve or deny with a comment, create/delete families, and delete nodes.
- Admin users do not see the normal family dashboard and are not part of family trees.
- Secondary members are visually distinct in a family tree and expose their primary family code on profile.
- Adding a child to approved parents automatically places the child under the couple/family connector and reveals siblings correctly when relationship editing is available.
- Duplicate reporting works in Phase 1 and merge resolution is admin-only.

## Assumptions
- Phase 1 has no OTP and no WhatsApp integration.
- Phase 1 does not include image/face match search.
- Hindi and English are required from Phase 1.
- Admin contact details and help email are clearly visible across login, profile, tree, search, and approval flows.
- The project avoids paid external dependencies by default and remains open-source friendly.
