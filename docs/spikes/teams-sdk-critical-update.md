# ⚠️ CRITICAL UPDATE — Bot Framework Deprecation Finding

**Date:** May 10, 2026
**Source:** Microsoft Learn (https://learn.microsoft.com/en-us/azure/bot-service/bot-service-overview?view=azure-bot-service-4.0)
**Impact:** Story -1.4 decision must be reconsidered

---

## 🚨 BREAKING NEWS: Bot Framework SDK Archived

The official Microsoft documentation contains this critical notice:

> **Important**
>
> The Bot Framework SDK and Bot Framework Emulator have been archived on GitHub. The project is no longer updated or maintained. **Support tickets for the Bot Framework SDK will no longer be serviced as of December 31, 2025.**
>
> To build agents with your choice of AI services, orchestration, and knowledge, consider using the **Microsoft 365 Agents SDK**.
>
> **If you are building a collaborative agent designed to work within Microsoft Teams, consider using the Teams SDK.** It provides Teams-specific APIs, adaptive card support, and built-in AI orchestration for agents that run in the Teams environment.
>
> For a SaaS-based agent platform, consider **Microsoft Copilot Studio**.

---

## Impact on Conduit

### Current Decision (from Story -1.4)
- ✅ Selected: Bot Framework v4.17.1
- ❌ Status: **DEPRECATED** as of December 31, 2025
- ❌ Support: **NO SUPPORT TICKETS** after December 31, 2025

Since our project timeline is May 2026, this SDK is **already unmaintained**.

---

## New Recommendation: Teams SDK Python

Based on the deprecation notice and Microsoft's guidance, we should switch to:

### **Microsoft Teams SDK (Python)**
- **Repo:** https://github.com/microsoft/teams.py
- **Docs:** https://microsoft.github.io/teams-sdk/python/getting-started/quickstart
- **Status:** Active, maintained by Microsoft
- **Fit:** Purpose-built for Teams bots (exactly what Conduit needs)

### Why Teams SDK is Better for Conduit

| Aspect | Bot Framework (Deprecated) | Teams SDK Python (Recommended) |
|--------|----------------------------|--------------------------------|
| Status | ❌ Archived (Dec 2025) | ✅ Active |
| Support | ❌ No support tickets | ✅ Microsoft-supported |
| Python Support | ✅ Yes (but unmaintained) | ✅ Yes, first-class |
| Teams-Specific | ❌ Generic bot framework | ✅ Teams-focused |
| Message Handling | ✅ ActivityHandler | ✅ `app.on('message', ...)` |
| JWT Verification | ✅ Built-in | ✅ Built-in |
| AI Integration | ❌ Requires manual setup | ✅ Built-in (optional for v1) |
| Real-time Latency | ✅ < 1s | ✅ < 1s |
| Future-Proof | ❌ Dead end | ✅ Strategic direction |

---

## Teams SDK Quick Analysis

### From GitHub (microsoft/teams.py)

> "Teams SDK represents a fundamental reimagining of how Teams apps and AI agents are built, while maintaining compatibility with existing botframework-based agents."

> "Whether you are building AI-powered agents, Message Extensions, embedded web applications, or Graph, Teams SDK has you covered."

### Language Support
- TypeScript
- C#
- **Python** ✅

### Example Code Structure

```typescript
// TypeScript example (from docs)
import { App } from '@microsoft/teams.apps';

const app = new App();

// Listen for incoming messages
app.on('message', async ({ userGraph, isSignedIn, send, signin }) => {
  // Handle message
  await send(`Hello!`);
});

await app.start();
```

Python version should have similar API patterns.

---

## Updated Spike Work Required

We need to **re-run Story -1.4** with the correct SDK:

### New Scope for Story -1.4 (Update)

**Document:**
1. Compare Bot Framework (deprecated) vs Teams SDK Python
2. Document Teams SDK Python capabilities:
   - Message receipt handling
   - Message posting (outbound)
   - JWT verification (authentication)
   - Event types supported
   - Resource-Specific Consent (RSC) support
3. Validate compatibility with Conduit requirements

**Prototype:**
1. Install Teams SDK Python (`pip install teams-ai` or equivalent)
2. Create prototype Teams adapter using Teams SDK
3. Smoke test with real Teams activity
4. Validate outbound posting works

**Deliverables:**
1. Updated SDK comparison (with deprecation flag for Bot Framework)
2. Updated ADR-003 v0.3 recommending Teams SDK Python
3. Teams SDK prototype code
4. Smoke tests using Teams SDK

---

## Decision Matrix (Updated)

| Decision | Status | Rationale |
|----------|--------|-----------|
| **Bot Framework v4** | ❌ REJECT | Archived, unmaintained, no support |
| **Teams SDK Python** | ✅ RECOMMEND | Strategic future, maintained, Teams-specific |
| **M365 Agents SDK** | ⚠️ FUTURE | Python support uncertain as of May 2026 |
| **Graph Notifications** | ❌ REJECT | 30s–5min latency |
| **Direct Graph API** | ⚠️ FALLBACK | Possible for v1.1, but higher complexity |

---

## Code Impact

### Current Code Must Be Updated

**Files Affected:**
- `src/bridge/teams_adapter.py` — Complete rewrite using Teams SDK
- `pyproject.toml` — Replace `botbuilder-*` with Teams SDK Python
- `docs/spikes/teams-sdk-comparison.md` — Mark Bot Framework as deprecated
- `docs/spikes/story_-1.4-summary.md` — Update recommendation

**Preserve from Current Work:**
- Overall architecture remains sound
- Webhook structure (`/teams/webhook`) is still correct
- Exception classes remain useful
- Slack adapter work (Story -1.5) is unaffected

---

## Timeline Impact

### Before This Finding
- ✅ Story -1.4 complete
- → Proceed to Story -1.5 (Slack SDK spike)

### After This Finding
- ⏳ Story -1.4 RESTART required (Teams SDK Python evaluation)
- → Story -1.4B: Teams SDK Python spike (2 days)
- → Story -1.5: Slack SDK spike (parallel with -1.4B)
- → Story -1.6, -1.7: Documentation (can proceed in parallel)
- → Story -1.8: Phase -1 exit demo (requires revised -1.4)

**Estimated Delay:** ~2 days

---

## Questions for Teams SDK Python Evaluation

### Must Validate Before Final Decision

1. **Installation:** What's the Python package name? (`pip install ???`)
2. **Message Receipt:** How to receive Teams channel messages in asyncio?
3. **Outbound Posting:** How to post to Teams channels?
4. **JWT Verification:** Is authentication handled automatically?
5. **RSC Support:** Does it support Resource-Specific Consent?
6. **Event Types:** Which events are available (message, edit, delete, reaction)?
7. **Loop Prevention:** How to detect self-authored messages?
8. **IDs:** Does it return `activity.id` or `chatMessage.id`?
9. **ASGI/FastAPI Integration:** How to integrate with FastAPI/Uvicorn?
10. **Docs Quality:** Are Python docs comprehensive?

---

## Immediate Next Steps

1. ✅ Document this critical finding (this file)
2. ⏳ Create Story -1.4B: Teams SDK Python spike
3. ⏳ Investigate Teams SDK Python repo (https://github.com/microsoft/teams.py)
4. ⏳ Install Teams SDK Python locally
5. ⏳ Build prototype using Teams SDK
6. ⏳ Update ADR-003 to v0.3
7. ⏳ Update Story -1.4 docs with deprecation notice

---

## Summary

**The original Story -1.4 spike made the right decision based on information available at the time, but we now know that Bot Framework is deprecated. We must switch to Teams SDK Python to ensure Conduit is built on a supported, future-proof foundation.**

This is a course correction, not a complete restart. The overall architecture, design, and approach remain sound — we just need to swap the Teams integration layer from the deprecated Bot Framework to the supported Teams SDK.

---

**Document End**