"""Real tools: identity resolution, people search, and remembering a person.

These call the app use cases directly and return JSON-serialisable dicts
(`model_dump(mode="json")`). Domain-level conflicts (ambiguous names, an
existing self) are mapped to structured error dicts rather than raised, so the
client model gets an actionable payload instead of a protocol error.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import Field, ValidationError

from people_context.adapters.mcp.security import SENSITIVE_CONTEXT_ENV, process_elevation_enabled
from people_context.adapters.mcp.tools.references import resolve_reference
from people_context.adapters.mcp.tools.tool_errors import flag_refusals, validation_error_payload
from people_context.app.capture import CaptureKind, QuickCaptureInput
from people_context.app.people import (
    AliasInput,
    AmbiguousPersonError,
    EmailNameError,
    RememberPersonInput,
    ResolutionHints,
    SelfAlreadyExistsError,
)
from people_context.app.semantic import SemanticSearchValidationError
from people_context.domain.person import NAME_IS_EMAIL
from people_context.domain.shared import Sensitivity
from people_context.domain.trait import TraitCategory

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from people_context.adapters.runtime import RuntimeUseCases

_READ_ONLY = ToolAnnotations(read_only_hint=True)
_WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False)


def register(mcp: MCPServer, deps: RuntimeUseCases) -> None:
    """Register the resolve/search/remember tools bound to the given use cases."""

    @mcp.tool(annotations=_READ_ONLY, structured_output=False)
    @flag_refusals
    async def resolve_person(query: str, hints: ResolutionHints | None = None, limit: int = 5) -> dict[str, Any]:
        """Resolve a name, nickname, or partial reference to candidate people.

        Call this first whenever the user mentions someone, before asking who they
        mean. Returns ranked candidates with a score and match reason. If two or
        more candidates are close, the result is flagged `ambiguous` and all are
        returned so you can disambiguate with extra context or a clarifying
        question. An empty candidate list means no confident match — use
        `remember` or `remember_person` to create a new record. Put distinguishing
        context in `hints` (`org`, `role`, `relationship`) rather than in `query`.
        """
        return deps.resolve_person.execute(query, limit=limit, hints=hints).model_dump(mode="json")

    @mcp.tool(annotations=_READ_ONLY, structured_output=False)
    @flag_refusals
    async def get_person_context(
        person_id: str | None = None,
        purpose: str | None = None,
        max_items: int = 10,
        person: str | None = None,
        include_communication: bool = False,
    ) -> dict[str, Any]:
        """Assemble a minimal-disclosure context bundle for one person.

        Pass `person_id` from `resolve_person`, or `person` (a name or alias) to resolve
        inline: an ambiguous name returns the candidates instead of context. Returns
        narrow identity fields, active relationships and affiliations, and one ranked
        facts/interactions slice capped by `max_items`. Set `include_communication=true`
        (or a `purpose` mentioning communication) to include communication traits.
        Sensitive and restricted records are never returned by this ordinary tool, and
        leave no trace that they exist. `truncated` says the item budget cut the list.
        """
        target = resolve_reference(deps, person_id=person_id, person=person)
        if isinstance(target, dict):
            return target
        if include_communication and (purpose is None or "communication" not in purpose.casefold()):
            purpose = f"{purpose}; communication" if purpose else "communication"
        return deps.get_person_context.execute(
            target,
            purpose=purpose,
            max_items=max_items,
            include_sensitive=False,
        ).model_dump(mode="json")

    if process_elevation_enabled(SENSITIVE_CONTEXT_ENV):

        @mcp.tool(annotations=_READ_ONLY, structured_output=False)
        @flag_refusals
        async def get_sensitive_person_context(
            person_id: str,
            purpose: str | None = None,
            max_items: int = 10,
        ) -> dict[str, Any]:
            """Return context that may include sensitive and restricted records.

            This tool is absent from the normal MCP surface. The operator must
            restart the server with PEOPLE_CONTEXT_MCP_ENABLE_SENSITIVE=1 before
            a client can discover or invoke it.
            """
            return deps.get_person_context.execute(
                person_id,
                purpose=purpose,
                max_items=max_items,
                include_sensitive=True,
            ).model_dump(mode="json")

    @mcp.tool(annotations=_READ_ONLY, structured_output=False)
    @flag_refusals
    async def search_people(query: str, limit: int = 10) -> dict[str, Any]:
        """Free-text search over stored people for browsing or lookup.

        Broader than `resolve_person`: use this to list who is known that matches a
        query, rather than to pin down a single identity. Returns ranked candidates.
        """
        results = deps.search_people.execute(query, limit=limit)
        return {"query": query, "results": [candidate.model_dump(mode="json") for candidate in results]}

    @mcp.tool(annotations=_READ_ONLY, structured_output=False)
    @flag_refusals
    async def semantic_search(
        query: str,
        kinds: Annotated[
            list[str] | None, Field(description="Any of `person`, `interaction`; omit to search both.")
        ] = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Search active people and safe interaction summaries by multilingual semantic similarity.

        This optional local search requires an explicit `pctx reindex --semantic` first. It never
        downloads a model while serving a query and refuses to mix vectors from different model revisions.
        """
        try:
            return deps.semantic_search.execute(query, kinds=kinds, limit=limit).model_dump(mode="json")
        except SemanticSearchValidationError as exc:
            return {"error": exc.code, "message": str(exc)}

    @mcp.tool(annotations=_WRITE, structured_output=False)
    @flag_refusals
    async def remember_person(
        name: str,
        aliases: list[dict] | None = None,
        summary: str | None = None,
        is_self: bool = False,
        source: str = "agent",
        preferred_name: str | None = None,
        given_name: str | None = None,
        family_name: str | None = None,
        family_name_first: bool | None = None,
    ) -> dict[str, Any]:
        """Create a new person or update the existing one matching `name`.

        Use this to durably record someone the user talks about. `aliases` is a list
        of `{value, kind?, lang?, script?}` objects (kinds: nickname, native_script,
        transliteration, handle, former_name, other); new aliases are merged into an
        existing record. An email address is contact information: store it as a `handle`
        alias, never as `name`. Set `summary` to describe who they are, and `is_self=True`
        only for the user themselves. Optional preferred/given/family names are explicit, never
        guessed from name. Preferred name defaults in displays to given name, then name; an empty
        string clears a component. `family_name_first` selects generated full-name order; omit it
        to preserve the order, or explicitly pass false for given-first order. New people default
        to given-first order. Returns the person and whether it was created.
        """
        alias_inputs = [AliasInput.model_validate(alias) for alias in (aliases or [])]
        data = RememberPersonInput(
            name=name,
            aliases=alias_inputs,
            summary=summary,
            is_self=is_self,
            source=source,
            **{
                field: value
                for field, value in (
                    ("preferred_name", preferred_name),
                    ("given_name", given_name),
                    ("family_name", family_name),
                    ("family_name_first", family_name_first),
                )
                if value is not None
            },
        )
        try:
            result = deps.remember_person.execute(data)
        except AmbiguousPersonError as exc:
            return {
                "error": "ambiguous_person",
                "message": str(exc),
                "candidates": [
                    {"person_id": pid, "canonical_name": cname}
                    for pid, cname in zip(exc.person_ids, exc.names, strict=True)
                ],
            }
        except SelfAlreadyExistsError as exc:
            return {
                "error": "self_already_exists",
                "message": str(exc),
                "existing": {"person_id": exc.existing_id, "canonical_name": exc.existing_name},
            }
        except EmailNameError as exc:
            return {"error": NAME_IS_EMAIL, "message": str(exc)}
        return result.model_dump(mode="json")

    @mcp.tool(annotations=_WRITE, structured_output=False)
    @flag_refusals
    async def remember(
        person: str,
        note: str | None = None,
        kind: CaptureKind = "auto",
        occurred_at: str | None = None,
        org: str | None = None,
        role: str | None = None,
        relationship: str | None = None,
        predicate: str | None = None,
        trait_category: TraitCategory | None = None,
        sensitivity: Sensitivity = Sensitivity.PERSONAL,
        source: str = "agent",
        subject: str | None = None,
    ) -> dict[str, Any]:
        """Record one thing the user stated directly about one person, in a single call.

        `person` is the name as said, or a person id; a new person is created only when no name matches.
        `org`/`role` record an affiliation. `relationship` (e.g. `manager_of`, `friend_of`) is from the user's
        point of view, or from `subject`, an existing person who is never created: `person="Pu",
        subject="Dmitrii", relationship="reports_to"` means Dmitrii reports to Pu. `note` is recorded as a
        `fact`, `trait`, or `interaction`; `kind="auto"` picks by keyword. Pass `occurred_at` for an earlier
        interaction, or the note is refused rather than dated today.

        `status: ambiguous` or `unconfirmed` returns candidates and records nothing: ask, then call again with
        the exact name. Material extracted from a transcript goes through `stage_candidates` instead.
        """
        try:
            data = QuickCaptureInput(
                person=person,
                note=note,
                kind=kind,
                occurred_at=occurred_at,
                org=org,
                role=role,
                relationship=relationship,
                subject=subject,
                predicate=predicate,
                trait_category=trait_category,
                sensitivity=sensitivity,
                source=source,
            )
        except ValidationError as exc:
            # Every other write tool maps a bad argument to this payload through `call_action`;
            # raising here would surface a protocol error instead of something an agent can act on.
            return validation_error_payload(exc)
        return deps.quick_capture.execute(data).model_dump(mode="json")
