
import logging
import os
from typing import TypedDict, Any

from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

from agents.supervisor_llm import get_groq_llm
from agents.venue_agent import venue_discovery_agent
from agents.catering_agent import catering_discovery_agent
from agents.decoration_agent import decoration_discovery_agent
from agents.photography_agent import photography_discovery_agent
from agents.makeup_agent import makeup_discovery_agent
from agents.transport_agent import transport_discovery_agent
from services.vendor_relevance import filter_relevant_vendors
from services.vendor_price_enrichment import enrich_catering_price
from services.vendor_shortlisting import positive_number

from services.budget_planner import create_budget_plan
from services.vendor_shortlisting import shortlist_vendors
from agents.prompts import SUPERVISOR_SYSTEM_PROMPT

from security.input_guardrails import (
    validate_user_input,
    InputGuardrailError,
)

from config.settings import settings
from models.event import EventRequest


# Logging configuration
logger = logging.getLogger(__name__)



class EventState(TypedDict, total=False):
    user_input: str
    is_valid: bool
    error: str
    event_request: dict[str, Any]
    response: str
    completed_services: list[str]
    budget_plan: dict[str, Any]
    budget_plan_error: str | None

    # Venue results
    venue_results: list[Any]
    ranked_venue_results: list[Any]
    venue_error: str | None
    venue_cache_status: str
    venue_is_stale: bool
    venue_cache_age_seconds: float | None
    venue_discovery_source: str

    # Catering results
    catering_results: list[Any]
    ranked_catering_results: list[Any]
    catering_error: str | None
    catering_cache_status: str
    catering_is_stale: bool
    catering_cache_age_seconds: float | None
    catering_discovery_source: str

    # Decoration results
    decoration_results: list[Any]
    ranked_decoration_results: list[Any]
    decoration_error: str | None
    decoration_cache_status: str
    decoration_is_stale: bool
    decoration_cache_age_seconds: float | None
    decoration_discovery_source: str

    # Photography results
    photography_results: list[Any]
    ranked_photography_results: list[Any]
    photography_error: str | None
    photography_cache_status: str
    photography_is_stale: bool
    photography_cache_age_seconds: float | None
    photography_discovery_source: str

    # Makeup results
    makeup_results: list[Any]
    ranked_makeup_results: list[Any]
    makeup_error: str | None
    makeup_cache_status: str
    makeup_is_stale: bool
    makeup_cache_age_seconds: float | None
    makeup_discovery_source: str

    # Transport results
    transport_results: list[Any]
    ranked_transport_results: list[Any]
    transport_error: str | None
    transport_cache_status: str
    transport_is_stale: bool
    transport_cache_age_seconds: float | None
    transport_discovery_source: str

    # Budget-qualified and unpriced vendor results
    venue_qualified_results: list[Any]
    venue_unpriced_results: list[Any]

    catering_qualified_results: list[Any]
    catering_unpriced_results: list[Any]

    decoration_qualified_results: list[Any]
    decoration_unpriced_results: list[Any]

    photography_qualified_results: list[Any]
    photography_unpriced_results: list[Any]

    makeup_qualified_results: list[Any]
    makeup_unpriced_results: list[Any]

    transport_qualified_results: list[Any]
    transport_unpriced_results: list[Any]



# 1. Agent registry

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


# 2. Input validation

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


# 3. Event extraction

def extract_event_node(state: EventState):

    llm = get_groq_llm()
    structured_llm = llm.with_structured_output(EventRequest)

    result = structured_llm.invoke([
        SystemMessage(content=SUPERVISOR_SYSTEM_PROMPT),
        HumanMessage(content=state["user_input"]),
    ])

    event_request = result.model_dump(mode="json")

    # Select services for discovery.
    requested_categories = event_request.get("categories") or []

    if not requested_categories:
        # No specific services requested:
        # Discover all six services automatically.
        event_request["categories"] = SERVICE_ORDER.copy()

    else:
        # Discover only explicitly requested supported services.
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

    # Create budget plan when the user provides a total budget.
    total_budget = event_request.get("budget")

    if total_budget is not None:
        try:
            budget_plan = create_budget_plan(
                total_budget=float(total_budget)
            )

            # Pass category budgets to all service agents.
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
        "completed_services": [],
        "response": "I have understood your event requirements.",
    }


# 4. Dynamic routing

def route_next_service(state: EventState):

    event_request = state.get("event_request") or {}

    if not event_request.get("location"):
        return "finish"

    requested = event_request.get("categories", [])
    completed = state.get("completed_services", [])

    for service in SERVICE_ORDER:
        if service in requested and service not in completed:
            return f"discover_{service}"

    return "finish"


def route_after_extraction(state: EventState):
    """Legacy-compatible initial routing."""

    event_request = state.get("event_request") or {}

    if not event_request.get("location"):
        return "finish"

    requested = event_request.get("categories", [])

    if "venue" in requested:
        return "discover_venues"

    return route_next_service(state)


def route_after_venue(state: EventState):
    """Legacy-compatible routing after venue discovery."""

    updated_state = dict(state)

    completed = list(
        updated_state.get("completed_services", [])
    )

    if "venue" not in completed:
        completed.append("venue")

    updated_state["completed_services"] = completed

    next_service = route_next_service(updated_state)

    if next_service == "discover_venue":
        return "discover_venues"

    return next_service
# Catering price enrichment configuration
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
    """Enrich a limited number of catering vendors with public price evidence.

    Existing usable prices are preserved. Publicly discovered prices
    remain unverified until confirmed directly with the vendor.
    """

    enriched_vendors = []
    lookup_count = 0

    for original_vendor in vendors:
        vendor = dict(original_vendor)

        # Preserve existing usable pricing.
        has_existing_price = any(
            positive_number(vendor.get(field)) is not None
            for field in CATERING_PRICE_FIELDS
        )

        if has_existing_price:
            enriched_vendors.append(vendor)
            continue

        # Bound external search calls to control latency.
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

# 5. Reusable discovery node


def create_discovery_node(service: str):

    agent = SERVICE_AGENTS[service]

    def discovery_node(state: EventState):

        # Initialize defaults so the return dictionary is always safe.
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
            # Execute the service agent.
            result = agent(state["event_request"])

            # Validate agent response.
            if not isinstance(result, dict):
                raise TypeError(
                    f"{service} agent returned "
                    f"{type(result).__name__}, expected dict."
                )

            # Diagnostic logging: inspect response structure.
            logger.info(
                "[%s] Agent returned keys: %s",
                service,
                list(result.keys()),
            )

            # Log response field types and collection sizes
            # without exposing vendor contact details.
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

            # Extract vendor results.
            results = result.get(
                f"{service}_results", []
            )

            ranked_results = result.get(
                f"ranked_{service}_results", []
            )

            # Validate result types.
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

            # Prefer ranked results, falling back to raw results.
            shortlist_candidates = (
                ranked_results
                if ranked_results
                else results
            )

            # STEP 1: Vendor relevance validation.
            relevance = filter_relevant_vendors(
                shortlist_candidates,
                service=service,
            )

            relevant_vendors = relevance["valid_vendors"]
            rejected_vendors = relevance["rejected_vendors"]
            # STEP 1.5: Catering price enrichment.
            if service == "catering" and relevant_vendors:
                relevant_vendors = enrich_catering_vendors(
                    relevant_vendors
                )

                logger.info(
                    "[catering] Price enrichment completed for %d vendors",
                    len(relevant_vendors),
                )

            logger.info(
                "[%s] Relevance validation: "
                "%d valid, %d rejected",
                service,
                len(relevant_vendors),
                len(rejected_vendors),
            )

            # STEP 2: Centralized budget-based shortlisting.
            shortlist = shortlist_vendors(
                service=service,
                vendors=relevant_vendors,
                event_request=state.get("event_request") or {},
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

            # Extract service error.
            error = result.get(
                f"{service}_error"
            )

            # Support old and new agent response formats.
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

            # Log extracted result information.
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

        # Mark the agent as executed.
        completed = list(
            state.get("completed_services", [])
        )

        if service not in completed:
            completed.append(service)

        logger.info(
            "[%s] Discovery execution completed",
            service,
        )

        return {
            # Original agent results.
            f"{service}_results": results,
            f"ranked_{service}_results": ranked_results,

            # Relevance validation results.
            f"{service}_rejected_results": rejected_vendors,

            # Budget shortlisting results.
            f"{service}_qualified_results": qualified_results,
            f"{service}_unpriced_results": unpriced_results,

            # Service metadata.
            f"{service}_error": error,
            f"{service}_cache_status": cache_status,
            f"{service}_is_stale": is_stale,
            f"{service}_cache_age_seconds": cache_age,
            f"{service}_discovery_source": discovery_source,

            "completed_services": completed,
        }

    return discovery_node


# 6. Build LangGraph workflow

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

    routing_map = {
        f"discover_{service}": f"discover_{service}"
        for service in SERVICE_ORDER
    }

    routing_map["finish"] = END

    workflow.add_conditional_edges(
        "extract_event",
        route_next_service,
        routing_map,
    )

    for service in SERVICE_ORDER:
        workflow.add_conditional_edges(
            f"discover_{service}",
            route_next_service,
            routing_map,
        )

    return workflow.compile()


eventpilot_graph = build_eventpilot_graph()


# 7. Optional Langfuse integration

def create_langfuse_handler():

    public_key = settings.langfuse_public_key
    secret_key = settings.langfuse_secret_key

    if not public_key or not secret_key:
        print(
            "[INFO] Langfuse disabled: credentials not configured."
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
        print(
            f"[WARNING] Langfuse initialization failed: {exc}"
        )
        return None


# 8. Public application function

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
                print(
                    f"[WARNING] Langfuse flush failed: {exc}"
                )
