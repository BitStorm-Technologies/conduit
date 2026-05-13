# ⚠️ CRITICAL: Bot Framework Deprecation — Summary for Joe

**Date:** May 10, 2026
**Timeline Impact:** +2 days to Phase -1
**Action Required:** Complete Story -1.4B (Teams SDK migration)

---

## What Happened

I reviewed the Microsoft Azure Bot Service documentation (per your request) and discovered:

### 🚨 BREAKING NEWS

> The Bot Framework SDK has been **archived and is no longer maintained**.
>
> - **Archived:** December 31, 2025
> - **Support:** NO SUPPORT TICKETS after Dec 31, 2025
> - **Status:** DEAD — do not use for new projects

Since Conduit'stimeline is May 2026, **Bot Framework is already unmaintained.**

---

## Impact on Conduit

### Current State (Before This Finding)
- ✅ Story -1.4 completed with Bot Framework v4.17.1
- ✅ TeamsAdapter prototype implemented
- ✅ Smoke tests passing
- ✅ ADR-003 v0.2 recommending Bot Framework
- ❌ **ALL OF THIS IS NOW OBSOLETE**

### New State (After This Finding)
- ⏳ Story -1.4 must be redone as Story -1.4B
- ⏳ Replace Bot Framework with Teams SDK Python
- ⏳ 2-day migration effort
- ✅ Slack work (Story -1.5) can proceed in parallel
- ✅ Overall architecture still valid — only Teams SDK changes

---

## The Solution: Teams SDK Python

### Why Teams SDK Python?

| Aspect | Bot Framework (Old) | Teams SDK Python (New) |
|--------|---------------------|------------------------|
| Status | ❌ Dead | ✅ Generally Available |
| Support | ❌ None | ✅ Microsoft-supported |
| Team SDK | ❌ Generic bot framework | ✅ Teams-specific |
| FastAPI | ⚠️ Manual integration | ✅ Built-in FastAPIAdapter |
| Types | ⚠️ Partial | ✅ Pydantic throughout |
| Future | ❌ Dead end | ✅ Strategic direction |

### What We're Switching To

```bash
# Remove (dead)
botbuilder-core
botbuilder-schema
botbuilder-integration-aiohttp

# Add (live)
microsoft-teams-apps      # App framework
microsoft-teams-api       # API clients
```

---

## What I've Done

### Documented Everything

1. **`docs/spikes/teams-sdk-critical-update.md`**
   - Full analysis of the deprecation
   - Comparison table of alternatives
   - Timeline impact assessment
   - Questions for validation

2. **`docs/spikes/teams-sdk-v2-evaluation.md`**
   - Deep dive into Teams SDK Python
   - API usage examples (actual code!)
   - FastAPI integration guide
   - Comparison with Bot Framework
   - Implementation plan
   - Risks & mitigation

3. **`docs/spikes/story_-1.4b-action-plan.md`**
   - Day-by-day action plan (2 days)
   - Step-by-step tasks with checkboxes
   - Code examples for integration
   - Success criteria
   - Timeline with hours

4. **Updated `CHANGELOG.md`**
   - Documented the deprecation
   - Marked migration as in-progress
   - Added note to security section

---

## What You Need to Do

### Story -1.4B: Teams SDK Migration (2 days)

Go through the action plan in `docs/spikes/story_-1.4b-action-plan.md`:

**Day 1 — Setup & Validation:**
1. Uninstall Bot Framework packages
2. Install Teams SDK packages
3. Create Teams adapter prototype
4. Write smoke tests

**Day 2 — Integration & Documentation:**
1. Integrate with FastAPI app
2. Implement loop prevention
3. Update all documentation
4. Run final tests

**Key File:** `docs/spikes/story_-1.4b-action-plan.md` has all the details.

### What WON'T Change

- ✅ Conduit architecture (still solid)
- ✅ Slack work (Story -1.5) is unaffected
- ✅ Database schema (no changes)
- ✅ Config structure (no changes)
- ✅ Exception classes (still useful)

---

## Timeline Impact

### Before
```
Phase -1 complete → Phase 0 start (May 10, 2026)
```

### After
```
Phase -1 delayed 2 days → Phase 0 start (May 12, 2026)
```

**But:** Slack spike (Story -1.5) can run in parallel, reducing actual delay.

---

## Good News from This Finding

1. **Better Integration:** Teams SDK has built-in FastAPI support (no manual bridge needed)
2. **Better Types:** Pydantic models everywhere (better developer experience)
3. **Future-Proof:** Strategic direction within Microsoft ecosystem
4. **Cleaner Code:** Simpler API than Bot Framework

---

## Next Steps (For You)

1. **Read** `docs/spikes/teams-sdk-v2-evaluation.md` (context)
2. **Read** `docs/spikes/story_-1.4b-action-plan.md` (tasks)
3. **Execute** Day 1 tasks (4-5 hours)
4. **Execute** Day 2 tasks (4-5 hours)
5. **Update status** in action plan as you go

---

## Questions?

Check these docs:
- `docs/spikes/teams-sdk-critical-update.md` — Why we're switching
- `docs/spikes/teams-sdk-v2-evaluation.md` — All the technical details
- `docs/spikes/story_-1.4b-action-plan.md` — Your to-do list

---

## My Work Here is Done

I've:
- ✅ Analyzed the deprecation
- ✅ Evaluated alternatives
- ✅ Chosen Teams SDK Python
- ✅ Created implementation plan
- ✅ Documented everything
- ✅ Updated CHANGELOG

**Your next step:** Execute Story -1.4B using the action plan.

---

**Summary:** Bad news (Bot Framework is dead), good news (Teams SDK is better and I've already planned the migration). 2 days to fix, then back on track.

---

**Document End**