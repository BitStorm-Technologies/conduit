# Architecture Documentation

This directory contains Architecture Decision Records (ADRs) for the Conduit project.

## What is an ADR?

An Architecture Decision Record (ADR) is a document that describes a significant architectural decision made for a project. Each ADR includes:
- **Context:** The problem or situation that prompted the decision
- **Decision:** The chosen solution or approach
- **Consequences:** Positive and negative impacts of the decision
- **Status:** Whether the decision is Proposed, Accepted, Deprecated, or Superseded

## ADR Format

Conduit ADRs follow the standard format defined by Michael Nygard:
- Status and version information
- Context (why was this decision needed?)
- Decision (what did we choose?)
- Consequences (what are the impacts?)
- Alternatives considered
- Implementation status
- References and related documentation

## ADRs in Conduit

| ADR | Title | Status | Date |
|-----|-------|--------|------|
| ADR-003 | Teams SDK Selection for Conduit | Accepted (v0.3) | 2026-05-10 |

---

## Reading the ADRs

Start with the ADR for the subject you're interested in. Each ADR is self-contained but may reference related documents in the project.

For historical context, older versions of ADRs are preserved in the "History" section of each document.

---

## Adding New ADRs

When making a significant architectural decision:

1. Create a new ADR following the naming convention `ADR-XXX.md` (next sequential number)
2. Use ADR-003 as a template
3. Include version tracking (starting at v0.1)
4. Update the table above
5. Link from relevant spike docs and stories

---

**Last Updated:** 2026-05-10