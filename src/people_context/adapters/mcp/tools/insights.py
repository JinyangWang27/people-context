"""Read-only MCP tools for recency and date insights."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import Field

from people_context.adapters.mcp.tools.references import resolve_reference
from people_context.adapters.mcp.tools.tool_errors import flag_refusals
from people_context.app.insights import (
    DEFAULT_CONSOLIDATION_LIMIT,
    DEFAULT_STALE_LIMIT,
    DEFAULT_THRESHOLD_DAYS,
    DEFAULT_TIMELINE_LIMIT,
    DEFAULT_WINDOW_DAYS,
    ConsolidationContextError,
    PersonTimelineError,
    StaleRelationshipsError,
    UpcomingDatesError,
)

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from people_context.adapters.runtime import RuntimeUseCases

_READ_ONLY = ToolAnnotations(read_only_hint=True)


def register(mcp: MCPServer, deps: RuntimeUseCases) -> None:
    """Register the read-only insight tools."""

    @mcp.tool(annotations=_READ_ONLY, structured_output=False)
    @flag_refusals
    async def get_stale_relationships(
        category: Annotated[
            str | None,
            Field(
                description="Only people whose relationship to the user is in this category: `professional`, `family`, "
                "`social`, `uncategorized`, or a custom one."
            ),
        ] = None,
        threshold_days: int = DEFAULT_THRESHOLD_DAYS,
        limit: int = DEFAULT_STALE_LIMIT,
    ) -> dict[str, Any]:
        """Return people you have not interacted with recently, using ordinary interactions only."""
        try:
            return deps.get_stale_relationships.execute(
                category=category,
                threshold_days=threshold_days,
                limit=limit,
            ).model_dump(mode="json")
        except StaleRelationshipsError as exc:
            return {"error": "invalid_parameter", "message": str(exc)}

    @mcp.tool(annotations=_READ_ONLY, structured_output=False)
    @flag_refusals
    async def get_person_timeline(
        person_id: str | None = None,
        limit: int = DEFAULT_TIMELINE_LIMIT,
        person: str | None = None,
    ) -> dict[str, Any]:
        """Return one person's recent history, newest first, as a bounded chronology.

        Pass `person_id` from `resolve_person`, or `person` (a name or alias) to resolve inline.

        Entries project durable records — interactions, observations, facts, affiliations,
        relationships, and traits — with the stored timestamp each was placed by and which field
        that was. Sensitive and restricted records are never returned by this ordinary tool, and a
        trait names only evidence that is itself ordinary. An unknown or removed person returns
        `found: false` rather than an error.
        """
        target = resolve_reference(deps, person_id=person_id, person=person)
        if isinstance(target, dict):
            return target
        try:
            return deps.get_person_timeline.execute(
                target,
                limit=limit,
                include_sensitive=False,
            ).model_dump(mode="json")
        except PersonTimelineError as exc:
            return {"error": "invalid_parameter", "message": str(exc)}

    @mcp.tool(annotations=_READ_ONLY, structured_output=False)
    @flag_refusals
    async def get_consolidation_context(
        person_id: str | None = None,
        limit: int = DEFAULT_CONSOLIDATION_LIMIT,
        person: str | None = None,
    ) -> dict[str, Any]:
        """Return one person's stored facts, traits, observations, and affiliations and how they relate.

        Pass `person_id` from `resolve_person`, or `person` (a name or alias) to resolve inline.

        Use this before proposing maintenance. `signals` names pairs of records that share a
        predicate or category and says how they stand — `duplicate_fact`, `restated_fact`,
        `contradictory_fact`, `succeeding_fact`, `duplicate_trait`, `divergent_trait` — comparing
        normalized values and inclusive validity periods only. It decides nothing: reading the
        evidence and proposing a `correct_record`, a `supersede_fact`, or a `merge_people` for the
        user to approve is your job, and several observations supporting one trait are separate
        evidence rather than duplicates.

        `affiliations` carries the person's stored roles at organizations — employment, education,
        membership — with their ids, dates, provenance, and any import receipt, so an incoming CV
        claim can be checked against what is already recorded. It has its own page and its own
        `affiliations_truncated` flag, and no signal is computed over it: two roles at one
        organization may be a promotion, a rehire, or two concurrent posts, and only you can read
        which. A `valid_to` of null means the stored assertion set no end, not that the role is
        confirmed current, and `created_at` is when the row was written rather than when the role
        began. A page that truncates is not evidence that a role is absent.

        This read never writes. Sensitive and restricted records are never returned, and a trait
        names only evidence that is itself ordinary. Affiliations carry no disclosure level at all,
        so this collection adds no sensitivity control and is no route to a protected fact —
        background that needs one belongs in a fact. An unknown or removed person returns
        `found: false` rather than an error.
        """
        target = resolve_reference(deps, person_id=person_id, person=person)
        if isinstance(target, dict):
            return target
        try:
            return deps.get_consolidation_context.execute(
                target,
                limit=limit,
                include_sensitive=False,
            ).model_dump(mode="json")
        except ConsolidationContextError as exc:
            return {"error": "invalid_parameter", "message": str(exc)}

    @mcp.tool(annotations=_READ_ONLY, structured_output=False)
    @flag_refusals
    async def upcoming_dates(
        window_days: int = DEFAULT_WINDOW_DAYS,
        person_id: str | None = None,
        person: str | None = None,
    ) -> dict[str, Any]:
        """Return ordinary birthdays and dated active reminders inside an inclusive upcoming window.

        Optionally narrow to one person by `person_id` or by `person` (a name or alias).
        """
        # `is not None`, not truthiness: an explicitly empty name is a caller mistake, and treating
        # it as "no filter given" would answer a request scoped to one person with everyone's rows.
        if person is not None and person_id is None:
            target = resolve_reference(deps, person_id=None, person=person)
            if isinstance(target, dict):
                return target
            person_id = target
        try:
            return deps.list_upcoming_dates.execute(
                window_days=window_days,
                person_id=person_id,
            ).model_dump(mode="json")
        except UpcomingDatesError as exc:
            return {"error": "invalid_parameter", "message": str(exc)}
