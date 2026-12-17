
import logging
import os
import operator
import time
from typing import TypedDict, Any, Annotated

from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.types import Send

from agents.supervisor_llm import get_groq_llm
from agents.venue_agent import venue_discovery_agent
from agents.catering_agent import catering_discovery_agent
from agents.decoration_agent import decoration_discovery_agent
from agents.photography_agent import photography_discovery_agent
from agents.makeup_agent import makeup_discovery_agent
from agents.transport_agent import transport_discovery_agent

from services.vendor_relevance import filter_relevant_vendors
from services.vendor_price_enrichment import enrich_catering_price
from services.vendor_shortlisting import (
    positive_number,
    shortlist_vendors,
)
from services.budget_planner import create_budget_plan

from agents.prompts import SUPERVISOR_SYSTEM_PROMPT

from security.input_guardrails import (
    validate_user_input,
    InputGuardrailError,
)

from config.settings import settings
from models.event import EventRequest


logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
# Explicit console handler for application timing logs.
if not logger.handlers:
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)

    console_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

logger.propagate = False


# ============================================================
# 1. SHARED EVENT STATE
# ============================================================

class EventState(TypedDict, total=False):
    user_input: str
    is_valid: bool
    error: str

    event_request: dict[str, Any]
    response: str

    # Each parallel agent contributes one completed service.
    # operator.add safely combines concurrent updates.
    completed_services: Annotated[list[str], operator.add]

    budget_plan: dict[str, Any]
    budget_plan_error: str | None

    # Venue
    venue_results: list[Any]
    ranked_venue_results: list[Any]
    venue_error: str | None
    venue_cache_status: str
    venue_is_stale: bool
    venue_cache_age_seconds: float | None
    venue_discovery_source: str
    venue_qualified_results: list[Any]
    venue_unpriced_results: list[Any]

    # Catering
    catering_results: list[Any]
    ranked_catering_results: list[Any]
    catering_error: str | None
    catering_cache_status: str
    catering_is_stale: bool
    catering_cache_age_seconds: float | None
    catering_discovery_source: str
    catering_qualified_results: list[Any]
    catering_unpriced_results: list[Any]

    # Decoration
    decoration_results: list[Any]
    ranked_decoration_results: list[Any]
    decoration_error: str | None
    decoration_cache_status: str
    decoration_is_stale: bool
    decoration_cache_age_seconds: float | None
    decoration_discovery_source: str
    decoration_qualified_results: list[Any]
    decoration_unpriced_results: list[Any]

    # Photography
    photography_results: list[Any]
    ranked_photography_results: list[Any]
    photography_error: str | None
    photography_cache_status: str
    photography_is_stale: bool
    photography_cache_age_seconds: float | None
    photography_discovery_source: str
    photography_qualified_results: list[Any]
    photography_unpriced_results: list[Any]

    # Makeup
    makeup_results: list[Any]
    ranked_makeup_results: list[Any]
    makeup_error: str | None
    makeup_cache_status: str
    makeup_is_stale: bool
    makeup_cache_age_seconds: float | None
    makeup_discovery_source: str
    makeup_qualified_results: list[Any]
    makeup_unpriced_results: list[Any]

    # Transport
    transport_results: list[Any]
    ranked_transport_results: list[Any]
    transport_error: str | None
    transport_cache_status: str
    transport_is_stale: bool
    transport_cache_age_seconds: float | None
    transport_discovery_source: str
    transport_qualified_results: list[Any]
    transport_unpriced_results: list[Any]


# ============================================================
# 2. AGENT REGISTRY
# ============================================================

SERVICE_AGENTS = {
    "venue": venue_discovery_agent,
    "catering": catering_discovery_agent,
    "decoration": decoration_discovery_agent,
    "photography": photography_discovery_agent,
    "makeup": makeup_discovery_agent,
    "transport": transport_discovery_agent,
}

SERVICE_ORDER = [
    "venue",
    "catering",
    "decoration",
    "photography",
    "makeup",
    "transport",
]


# ============================================================
# 3. INPUT VALIDATION
# ============================================================

def validate_input_node(state: EventState):
    try:
        validate_user_input(state["user_input"])

        return {
            "is_valid": True,
            "error": "",
        }

    except InputGuardrailError as exc:
        return {
            "is_valid": False,
            "error": str(exc),
            "response": str(exc),
        }


def route_after_validation(state: EventState):
    return "extract_event" if state.get("is_valid") else "reject"


# ============================================================
# 4. EVENT EXTRACTION AND BUDGET PLANNING
# ============================================================

def extract_event_node(state: EventState):

    llm = get_groq_llm()
    structured_llm = llm.with_structured_output(EventRequest)

    result = structured_llm.invoke([
        SystemMessage(content=SUPERVISOR_SYSTEM_PROMPT),
        HumanMessage(content=state["user_input"]),
    ])

    event_request = result.model_dump(mode="json")

    # Select requested categories.
    requested_categories = event_request.get("categories") or []

    if not requested_categories:
        # Default: discover all six categories.
        event_request["categories"] = SERVICE_ORDER.copy()

    else:
        event_request["categories"] = [
            category
            for category in requested_categories
            if category in SERVICE_ORDER
        ]

    logger.info(
        "Selected service categories: %s",
        event_request["categories"],
    )

    budget_plan = None
    budget_plan_error = None

    total_budget = event_request.get("budget")

    if total_budget is not None:
        try:
            budget_plan = create_budget_plan(
                total_budget=float(total_budget)
            )

            event_request["category_budgets"] = (
                budget_plan["category_budgets"]
            )

        except ValueError as exc:
            budget_plan_error = str(exc)
            logger.exception("Budget planning failed")

    return {
        "event_request": event_request,
        "budget_plan": budget_plan,
        "budget_plan_error": budget_plan_error,
        "response": "I have understood your event requirements.",
    }


# ============================================================
# 5. PARALLEL DISCOVERY ROUTING
# ============================================================

def dispatch_discovery_services(state: EventState):
    """
    Dispatch all requested category agents concurrently.

    LangGraph Send allows multiple discovery nodes to execute
    in parallel instead of executing them sequentially.
    """

    event_request = state.get("event_request") or {}

    if not event_request.get("location"):
        logger.warning(
            "No event location provided. Skipping vendor discovery."
        )
        return END

    requested = event_request.get("categories", [])

    selected_services = [
        service
        for service in SERVICE_ORDER
        if service in requested
    ]

    if not selected_services:
        logger.info("No vendor categories selected.")
        return END

    logger.info(
        "Starting parallel discovery for: %s",
        selected_services,
    )

    return [
        Send(
            f"discover_{service}",
            dict(state),
        )
        for service in selected_services
    ]


# ============================================================
# BACKWARD-COMPATIBLE ROUTING HELPERS
# ============================================================

def route_after_extraction(state: EventState):
    """
    Legacy routing helper retained for existing tests
    and callers. The active graph uses parallel dispatch.
    """

    event_request = state.get("event_request") or {}

    if not event_request.get("location"):
        return "finish"

    requested = event_request.get("categories", [])

    if "venue" in requested:
        return "discover_venues"

    for service in SERVICE_ORDER:
        if service in requested:
            return f"discover_{service}"

    return "finish"


def route_after_venue(state: EventState):
    """
    Legacy sequential routing helper.
    The active graph does not use this function.
    """

    updated_state = dict(state)

    completed = list(
        updated_state.get("completed_services", [])
    )

    if "venue" not in completed:
        completed.append("venue")

    updated_state["completed_services"] = completed

    event_request = updated_state.get("event_request") or {}

    if not event_request.get("location"):
        return "finish"

    requested = event_request.get("categories", [])

    for service in SERVICE_ORDER:
        if service in requested and service not in completed:
            return (
                "discover_venues"
                if service == "venue"
                else f"discover_{service}"
            )

    return "finish"


# ============================================================
# 6. CATERING PRICE ENRICHMENT
# ============================================================

MAX_CATERING_PRICE_LOOKUPS = 3

CATERING_PRICE_FIELDS = (
    "price_per_plate",
    "total_price",
    "package_price",
    "estimated_cost",
    "estimated_price",
    "price",
    "cost",
)


def enrich_catering_vendors(
    vendors: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Enrich a limited number of catering vendors with public
    price evidence.

    Existing usable prices are preserved.
    Discovered prices remain unverified until confirmed.
    """

    enriched_vendors = []
    lookup_count = 0

    for original_vendor in vendors:
        vendor = dict(original_vendor)

        has_existing_price = any(
            positive_number(vendor.get(field)) is not None
            for field in CATERING_PRICE_FIELDS
        )

        if has_existing_price:
            enriched_vendors.append(vendor)
            continue

        if lookup_count >= MAX_CATERING_PRICE_LOOKUPS:
            enriched_vendors.append(vendor)
            continue

        lookup_count += 1

        try:
            price_data = enrich_catering_price(vendor)

            if price_data.get("price_status") == "price_found":
                vendor.update(price_data)

                logger.info(
                    "[catering] Price discovered for %s "
                    "(verification=%s)",
                    vendor.get("name") or vendor.get("business_name"),
                    price_data.get("price_verification"),
                )

            elif price_data.get("price_search_error"):
                logger.warning(
                    "[catering] Price lookup failed for %s: %s",
                    vendor.get("name"),
                    price_data["price_search_error"],
                )

        except Exception:
            logger.exception(
                "[catering] Price enrichment failed for %s",
                vendor.get("name"),
            )

        enriched_vendors.append(vendor)

    return enriched_vendors


# ============================================================
# 7. REUSABLE DISCOVERY NODE
# ============================================================

def create_discovery_node(service: str):

    agent = SERVICE_AGENTS[service]

    def discovery_node(state: EventState):
        node_started = time.perf_counter()
        print(f"\n[DEBUG] {service} discovery node STARTED", flush=True)

        results = []
        ranked_results = []
        qualified_results = []
        unpriced_results = []
        rejected_vendors = []

        error = None
        cache_status = "unknown"
        is_stale = False
        cache_age = None
        discovery_source = "unknown"

        try:
            # Run the category-specific agent.
            agent_started = time.perf_counter()
            result = agent(state["event_request"])

            logger.info(
                "[TIMING] %s agent execution: %.2f seconds",
                service,
                time.perf_counter() - agent_started,
            )

            if not isinstance(result, dict):
                raise TypeError(
                    f"{service} agent returned "
                    f"{type(result).__name__}, expected dict."
                )

            logger.info(
                "[%s] Agent returned keys: %s",
                service,
                list(result.keys()),
            )

            response_summary = {}

            for key, value in result.items():
                if isinstance(value, (list, tuple, set)):
                    response_summary[key] = {
                        "type": type(value).__name__,
                        "count": len(value),
                    }
                else:
                    response_summary[key] = {
                        "type": type(value).__name__,
                    }

            logger.info(
                "[%s] Agent response summary: %s",
                service,
                response_summary,
            )

            # Extract raw and ranked results.
            results = result.get(
                f"{service}_results",
                [],
            )

            ranked_results = result.get(
                f"ranked_{service}_results",
                [],
            )

            if not isinstance(results, list):
                logger.warning(
                    "[%s] Invalid raw results type: %s",
                    service,
                    type(results).__name__,
                )
                results = []

            if not isinstance(ranked_results, list):
                logger.warning(
                    "[%s] Invalid ranked results type: %s",
                    service,
                    type(ranked_results).__name__,
                )
                ranked_results = []

            # Prefer ranked results.
            shortlist_candidates = (
                ranked_results
                if ranked_results
                else results
            )

            # STEP 1: Relevance validation.
            relevance_started = time.perf_counter()

            relevance = filter_relevant_vendors(
                shortlist_candidates,
                service=service,
            )

            logger.info(
                "[TIMING] %s relevance filtering: %.2f seconds",
                service,
                time.perf_counter() - relevance_started,
            )

            relevant_vendors = relevance["valid_vendors"]
            rejected_vendors = relevance["rejected_vendors"]

            

            logger.info(
                "[%s] Relevance validation: %d valid, %d rejected",
                service,
                len(relevant_vendors),
                len(rejected_vendors),
            )

            # STEP 2: Budget shortlisting.
            shortlist_started = time.perf_counter()

            shortlist = shortlist_vendors(
                service=service,
                vendors=relevant_vendors,
                event_request=state.get("event_request") or {},
            )

            logger.info(
                "[TIMING] %s budget shortlisting: %.2f seconds",
                service,
                time.perf_counter() - shortlist_started,
            )

            qualified_results = shortlist["budget_qualified"]
            unpriced_results = shortlist["price_unavailable"]

            logger.info(
                "[%s] Shortlisting completed: "
                "%d budget-qualified, %d unpriced",
                service,
                len(qualified_results),
                len(unpriced_results),
            )

            # Extract service metadata.
            error = result.get(
                f"{service}_error"
            )

            cache_status = result.get(
                f"{service}_cache_status",
                result.get("cache_status", "unknown"),
            )

            is_stale = result.get(
                f"{service}_is_stale",
                result.get("is_stale", False),
            )

            cache_age = result.get(
                f"{service}_cache_age_seconds",
                result.get("cache_age_seconds"),
            )

            discovery_source = result.get(
                f"{service}_discovery_source",
                result.get("discovery_source", "unknown"),
            )

            logger.info(
                "[%s] Extracted: raw=%d, ranked=%d, "
                "relevant=%d, rejected=%d, qualified=%d, "
                "unpriced=%d, error=%s, source=%s",
                service,
                len(results),
                len(ranked_results),
                len(relevant_vendors),
                len(rejected_vendors),
                len(qualified_results),
                len(unpriced_results),
                error,
                discovery_source,
            )

        except Exception as exc:

            logger.exception(
                "[%s] Discovery failed",
                service,
            )

            results = []
            ranked_results = []
            qualified_results = []
            unpriced_results = []
            rejected_vendors = []

            error = (
                f"{service.title()} discovery failed: {exc}"
            )

            cache_status = "unavailable"
            is_stale = False
            cache_age = None
            discovery_source = "none"

        logger.info(
            "[TIMING] %s TOTAL NODE TIME: %.2f seconds",
            service,
            time.perf_counter() - node_started,
        )

        logger.info(
            "[%s] Discovery execution completed",
            service,
        )

        # IMPORTANT:
        # Every parallel node updates only its own category fields.
        # completed_services uses the operator.add reducer.
        return {
            f"{service}_results": results,
            f"ranked_{service}_results": ranked_results,

            f"{service}_rejected_results": rejected_vendors,

            f"{service}_qualified_results": qualified_results,
            f"{service}_unpriced_results": unpriced_results,

            f"{service}_error": error,
            f"{service}_cache_status": cache_status,
            f"{service}_is_stale": is_stale,
            f"{service}_cache_age_seconds": cache_age,
            f"{service}_discovery_source": discovery_source,

            "completed_services": [service],
        }

    return discovery_node


# ============================================================
# 8. BUILD LANGGRAPH WORKFLOW
# ============================================================

def build_eventpilot_graph():

    workflow = StateGraph(EventState)

    workflow.add_node(
        "validate_input",
        validate_input_node,
    )

    workflow.add_node(
        "extract_event",
        extract_event_node,
    )

    # Register all category discovery nodes.
    for service in SERVICE_ORDER:
        workflow.add_node(
            f"discover_{service}",
            create_discovery_node(service),
        )

    workflow.add_edge(
        START,
        "validate_input",
    )

    workflow.add_conditional_edges(
        "validate_input",
        route_after_validation,
        {
            "extract_event": "extract_event",
            "reject": END,
        },
    )

    # Dispatch all selected services concurrently.
    workflow.add_conditional_edges(
        "extract_event",
        dispatch_discovery_services,
    )

    # Each parallel discovery branch finishes independently.
    # LangGraph waits for the parallel branches before END.
    for service in SERVICE_ORDER:
        workflow.add_edge(
            f"discover_{service}",
            END,
        )

    return workflow.compile()


eventpilot_graph = build_eventpilot_graph()


# ============================================================
# 9. OPTIONAL LANGFUSE INTEGRATION
# ============================================================

def create_langfuse_handler():

    public_key = settings.langfuse_public_key
    secret_key = settings.langfuse_secret_key

    if not public_key or not secret_key:
        logger.info(
            "Langfuse disabled: credentials not configured."
        )
        return None

    try:
        from langfuse import get_client
        from langfuse.langchain import CallbackHandler

        os.environ["LANGFUSE_PUBLIC_KEY"] = public_key

        os.environ["LANGFUSE_SECRET_KEY"] = (
            secret_key.get_secret_value()
        )

        os.environ["LANGFUSE_BASE_URL"] = settings.langfuse_host

        return CallbackHandler()

    except Exception as exc:
        logger.warning(
            "Langfuse initialization failed: %s",
            exc,
        )
        return None


# ============================================================
# 10. PUBLIC APPLICATION FUNCTION
# ============================================================

def run_eventpilot(user_input: str):

    initial_state = {
        "user_input": user_input,
        "is_valid": False,
        "error": "",
        "event_request": {},
        "response": "",
        "completed_services": [],
    }

    for service in SERVICE_ORDER:

        initial_state[f"{service}_results"] = []
        initial_state[f"ranked_{service}_results"] = []

        initial_state[f"{service}_qualified_results"] = []
        initial_state[f"{service}_unpriced_results"] = []

        initial_state[f"{service}_error"] = None

        initial_state[f"{service}_cache_status"] = (
            "not_requested"
        )

        initial_state[f"{service}_is_stale"] = False

        initial_state[f"{service}_cache_age_seconds"] = None

        initial_state[f"{service}_discovery_source"] = (
            "not_requested"
        )

    handler = create_langfuse_handler()

    config = {}

    if handler:
        config = {
            "callbacks": [handler]
        }

    try:
        return eventpilot_graph.invoke(
            initial_state,
            config=config,
        )

    finally:
        if handler:
            try:
                from langfuse import get_client
                get_client().flush()

            except Exception as exc:
                logger.warning(
                    "Langfuse flush failed: %s",
                    exc,
                )
