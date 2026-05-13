# Action Plan: Story -1.4B — Teams SDK Python Migration

**Created:** May 10, 2026
**Owner:** Joe Harkins
**Estimate:** 2 working days
**Priority:** **CRITICAL** — Blocks all Teams development

---

## Summary

**CRITICAL COURSE CORRECTION:** After discovering that Bot Framework SDK v4 was deprecated by Microsoft on December 31, 2025, we must migrate Conduit's Teams integration from Bot Framework to the Microsoft Teams SDK Python (`microsoft-teams-apps`).

**Impact:**
- Story -1.4 is incomplete and must be redone
- All Bot Framework code must be replaced
- Adds 2 days to Phase -1 timeline
- **No impact on Slack work** (Story -1.5 can proceed in parallel)

---

## What Changed

The Azure Bot Service documentation reveals:
> "The Bot Framework SDK and Bot Framework Emulator have been archived on GitHub. The project is no longer updated or maintained. Support tickets for the Bot Framework SDK will no longer be serviced as of December 31, 2025."

**Key point:** Our project timeline is May 2026 — Bot Framework is **already unmaintained**.

---

## New Stack

| Component | Old (Deprecated) | New (Recommended) |
|-----------|------------------|-------------------|
| SDK | `botbuilder-core` (4.17.1) | `microsoft-teams-apps` |
| API | `botbuilder-schema` | `microsoft-teams-api` |
| HTTP Integration | Manual aiohttp → FastAPI bridge | Built-in `FastAPIAdapter` |
| JWT Verification | Manual CloudAdapter setup | Automatic via app framework |
| Status | ❌ Archived | ✅ Generally Available |

---

## Deliverables

### Day 1: Setup & Validation

**Morning (4 hours)**
1. ✅ Document findings (DONE — `docs/spikes/teams-sdk-critical-update.md`)
2. ✅ Evaluate Teams SDK Python (DONE — `docs/spikes/teams-sdk-v2-evaluation.md`)
3. ✅ Uninstall Bot Framework packages:
   ```bash
   uv remove botbuilder-core botbuilder-schema botbuilder-integration-aiohttp
   ```

4. ✅ Install Teams SDK packages:
   ```bash
   uv add microsoft-teams-apps
   uv add microsoft-teams-api
   ```

**Afternoon (4 hours)**
5. ✅ Create prototype Teams adapter using Teams SDK:
   - New file: `src/bridge/teams_adapter_v2.py`
   - Use `App` and `FastAPIAdapter` classes
   - Implement `@app.on_message` handler
   - Implement message posting with `ctx.send()` / `ctx.reply()`

6. ✅ Smoke tests — create parallel to Bot Framework tests:
   - Tests: `tests/smoke/teams_sdk_hello_world.py`
   - Validate: App creation, message handling, message posting (9 tests passing)

**End of Day 1:**
- Teams SDK prototype running
- Basic smoke tests passing
- Update status in project board

---

### Day 2: Integration & Documentation

**Morning (4 hours)**
1. ✅ Integrate with Conduit's FastAPI app:
   - Update `src/bridge/main.py` to use FastAPIAdapter
   - Share FastAPI app instance between Conduit routes and Teams app
   - Test webhook routing (`/api/webhooks/teams` still works)

2. ✅ Implement loop prevention:
   - Use `ctx.activity.from_.id` to detect own messages
   - Store bot ID in config for easy comparison
   - Test: bot posts message → webhook receives → filter should block

3. ✅ Update data structures:
   - `TeamsMessage` dataclass (parse from Teams SDK Activity)
   - `RenderedTeamsMessage` dataclass (for outbound)
   - Update `parse_teams_message()` function

**Afternoon (4 hours)**
4. ✅ Update docs:
   - `docs/spikes/teams-sdk-comparison.md` — Mark Bot Framework as deprecated
   - `docs/spikes/story_-1.4-summary.md` — Update with Teams SDK decision
   - `docs/architecture/ADR-003.md` — Update to v0.3 with Teams SDK recommendation

5. ✅ Code cleanup:
   - Remove `src/bridge/teams_adapter.py` (Bot Framework version)
   - Rename `teams_adapter_v2.py` → `teams_adapter.py`
   - Archive `tests/smoke/teams_hello_world.py` to `docs/spikes/deprecated/`

6. ✅ Final validation:
   - Run smoke tests → must all pass (9/9 passing)
   - Run `ruff check` → no new issues (all issues fixed)
   - Run `mypy` → note any type issues (Teams SDK has better types)
   - Update `CHANGELOG.md` with migration notes (complete)

**End of Day 2:**
- Story -1.4B complete
- All tests passing
- Documentation updated
- Ready to proceed to Story -1.5 (Slack SDK)

---

## File Changes

### Files to Create
- `src/bridge/teams_adapter_v2.py` → `teams_adapter.py` (Teams SDK version)
- `tests/smoke/teams_sdk_hello_world.py` (new tests)

### Files to Update
- `pyproject.toml` — remove botbuilder, add microsoft-teams-* packages
- `src/bridge/main.py` — integrate FastAPIAdapter
- `docs/spikes/teams-sdk-comparison.md` — mark Bot Framework deprecated
- `docs/spikes/story_-1.4-summary.md` — update with Teams SDK
- `docs/architecture/ADR-003.md` — update to v0.3
- `CHANGELOG.md` — document migration
- `README.md` — update stack information

### Files to Remove
- `src/bridge/teams_adapter.py` (old Bot Framework version)
- `tests/smoke/teams_hello_world.py` (old Bot Framework tests)
  *(Archive these if you want: move to `docs/spikes/deprecated/`)*

---

## Implementation Notes

### Critical Integration Piece: FastAPIAdapter

The Teams SDK provides `FastAPIAdapter` which wraps our existing FastAPI app:

```python
from fastapi import FastAPI
from microsoft_teams.apps import App, FastAPIAdapter

# Conduit's existing app
app = FastAPI()

# Create Teams app with FastAPI adapter
teams_app = App(
    client_id=os.getenv("TEAMS_APP_ID"),
    client_secret=os.getenv("TEAMS_APP_SECRET"),
    tenant_id=os.getenv("TEAMS_TENANT_ID"),
    http_server_adapter=FastAPIAdapter(app),
    messaging_endpoint="/api/webhooks/teams"
)

# Register Teams message handlers
@teams_app.on_message
async def handle_teams_message(ctx):
    # Process message
    await ctx.reply("Received!")

# Start via Teams SDK
if __name__ == "__main__":
    asyncio.run(teams_app.start(port=8000))
```

**Key insight:** The Teams SDK handles server startup. We just share the FastAPI app instance.

### Message Handling Flow

```
Teams Webhook → FastAPIApp → FastAPIAdapter → TeamsApp → @on_message handler
                                                    ↓
                                                    ctx.send() / ctx.reply()
                                                    ↓
                                              Teams API (authenticated)
```

### Loop Prevention

```python
@teams_app.on_message
async def handle_message(ctx):
    # Check if message is from our own bot
    if ctx.activity.from_.id == bot_id:
        return  # Skip our own messages

    # Process message
    ...
```

---

## Code Quality Checks

After migration, run:

```bash
# Ruff (should pass unchanged)
ruff check src/bridge/

# Black (optional, project uses it)
ruff format src/bridge/

# MyPy (may have better results with Teams SDK)
mypy src/bridge/

# Smoke tests
pytest tests/smoke/teams_sdk_hello_world.py -v

# Integration test (if webhook route configured)
curl -X POST http://localhost:8000/api/webhooks/teams ...
```

---

## Success Criteria

### Must Have
- ✅ Teams SDK packages installed (`microsoft-teams-apps`, `microsoft-teams-api`)
- ✅ Bot Framework packages removed
- ✅ Teams adapter implemented with Teams SDK
- ✅ FastAPIAdapter integration working
- ✅ Smoke tests pass (9 tests - exceeded minimum of 6)
- ✅ Loop prevention implemented and tested
- ✅ All docs updated
- ✅ Code cleanup complete (old files archived)
- ✅ CHANGELOG updated

### Nice to Have
- ✅ Type annotation coverage ≥ 80%
- ⚠️ MyPy has some pre-existing issues (Teams SDK has better types than Bot Framework)
- ✅ Example message flow documented (cheat sheet)

---

## Parallel Work

While Story -1.4B is in progress, **Joe can work on Story -1.5 (Slack SDK spike)** in parallel:

- Slack work is completely separate from Teams
- No shared code yet (work happens after both spikes complete)
- Reduces overall project delay

---

## Open Questions

### To Answer During Implementation

1. **Activity ID Durability:**
   - Question: Do `activity.id` values change over time?
   - Test: Create messages, retrieve same messages, compare IDs
   - Expected: Stable (same as Bot Framework)

2. **Service URL Rotation:**
   - Question: Does `serviceUrl` change across sessions?
   - Test: Monitor serviceUrl across multiple webhook calls
   - Expected: May require caching per conversation

3. **RSC Support:**
   - Question: Does Teams SDK support Resource-Specific Consent?
   - Test: Check docs or GitHub repo for examples
   - Expected: Should work (same tokens as Bot Framework)

4. **Additional Event Types:**
   - Question: Are message edit/delete events available?
   - Test: Look for `@app.on_message_edit` or similar decorators
   - Expected: May need Graph API for edit/delete (defer to v1.1)

---

## Escalation Path

If stuck, check:
1. **Official docs:** https://microsoft.github.io/teams-sdk/python/
2. **GitHub examples:** https://github.com/microsoft/teams.py/tree/main/examples
3. **GitHub discussions:** https://github.com/microsoft/teams-sdk/discussions
4. **Create issue:** https://github.com/microsoft/teams.py/issues/new

---

## Timeline

```
Day 1:
  [09:00] Uninstall Bot Framework, install Teams SDK
  [10:30] Create Teams adapter prototype
  [13:00] Lunch
  [14:30] Smoke tests
  [17:00] End of day — prototype running

Day 2:
  [09:00] Integrate with FastAPI app
  [10:30] Loop prevention implementation
  [13:00] Lunch
  [14:30] Update docs and cleanup
  [17:00] End of day — Story -1.4B complete
```

---

## After This Story

1. ✅ Story -1.5: Slack SDK spike (parallel)
2. ⏳ Story -1.6: Document permissions matrix
3. ⏳ Story -1.7: Document API capability matrix
4. ⏳ Story -1.8: Phase -1 exit demo (requires both SDKs validated)

---

## References

- **Critical finding:** `docs/spikes/teams-sdk-critical-update.md`
- **Evaluation doc:** `docs/spikes/teams-sdk-v2-evaluation.md`
- **Teams SDK repo:** https://github.com/microsoft/teams.py
- **Teams SDK docs:** https://microsoft.github.io/teams-sdk/python/
- **Example apps:** https://github.com/microsoft/teams.py/tree/main/examples

---

**Ready to start?** Begin with Step 1 (uninstall Bot Framework) in Day 1 morning.

**Questions?** See docs above or check GitHub discussions.

**Status tracking:** Update this file as tasks complete (change ⏳ to ✅).

---

**Document End**