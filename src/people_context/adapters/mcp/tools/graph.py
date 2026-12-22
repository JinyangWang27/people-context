"""Read-only MCP tools for relationship graph traversal."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import Field

from people_context.adapters.mcp.tools.references import resolve_reference
from people_context.adapters.mcp.tools.tool_errors import flag_refusals
from people_context.app.relationships.graph import GraphTraversalError

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from people_context.adapters.runtime import RuntimeUseCases

_READ_ONLY = ToolAnnotations(read_only_hint=True)

_PersonId = Annotated[str, Field(description="Person id from `resolve_person`; a name is not accepted.")]


def register(mcp: MCPServer, deps: RuntimeUseCases) -> None:
    """Register the two minimal-disclosure graph tools."""

    @mcp.tool(annotations=_READ_ONLY, structured_output=False)
    @flag_refusals
    async def get_relationship_graph(
        person_id: str | None = None,
        depth: int = 2,
        types: Annotated[
            list[str] | None,
            Field(
                description="Keep only edges of these relationship types. Synonyms match, and so does the inverse: "
                "`manages` and `reports_to` select the same edges."
            ),
        ] = None,
        person: str | None = None,
    ) -> dict[str, Any]:
        """Return active relationship structure around one person, capped for bounded disclosure.

        Pass `person_id` from `resolve_person`, or `person` (a name or alias) to resolve inline.
        """
        target = resolve_reference(deps, person_id=person_id, person=person)
        if isinstance(target, dict):
            return target
        try:
            return deps.get_relationship_graph.execute(target, depth=depth, types=types).model_dump(mode="json")
        except GraphTraversalError as exc:
            return {"error": "invalid_depth", "message": str(exc)}

    @mcp.tool(annotations=_READ_ONLY, structured_output=False)
    @flag_refusals
    async def find_connection(person_a: _PersonId, person_b: _PersonId, max_depth: int = 4) -> dict[str, Any]:
        """Return one shortest relationship path, or a structured not-connected result."""
        try:
            return deps.find_connection.execute(person_a, person_b, max_depth=max_depth).model_dump(mode="json")
        except GraphTraversalError as exc:
            return {"error": "invalid_depth", "message": str(exc)}
