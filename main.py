
import logging
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


# Logging configuration
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("eventpilot")


app = FastAPI(
    title="EventPilot AI API",
    description="AI-powered event planning and vendor discovery platform",
    version="1.0.0",
)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
        "https://ai-event-pilot.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


# API request model
class EventPlanRequest(BaseModel):
    user_input: str = Field(
        min_length=5,
        max_length=5000,
        description="Natural language event planning request",
    )


# Supported service categories
SERVICE_CATEGORIES = [
    "venue",
    "catering",
    "decoration",
    "photography",
    "makeup",
    "transport",
]


@app.get("/")
def root():
    return {
        "application": "EventPilot AI",
        "status": "healthy",
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "EventPilot AI API",
    }


@app.post("/api/events/plan")
def create_event_plan(request: EventPlanRequest):
    """
    Execute the LangGraph Supervisor and return normalized
    budget-qualified and unpriced vendor results.
    """

    try:
        from agents.supervisor import run_eventpilot

        # Execute LangGraph workflow.
        result = run_eventpilot(request.user_input)

        if not isinstance(result, dict):
            raise TypeError(
                "Supervisor returned an invalid response."
            )

        logger.info(
            "Supervisor returned keys: %s",
            list(result.keys()),
        )

        # Reject requests blocked by input guardrails.
        if not result.get("is_valid", False):
            raise HTTPException(
                status_code=400,
                detail=result.get("error")
                or "Invalid event request.",
            )

        # Extract event and budget information.
        event_request = result.get("event_request") or {}
        budget_plan = result.get("budget_plan")
        category_budgets = (
            event_request.get("category_budgets") or {}
        )

        # Initialize API response.
        response: dict[str, Any] = {
            "status": "success",
            "message": result.get("response"),
            "event_request": event_request,
            "budget_plan": budget_plan,
            "budget_plan_error": result.get(
                "budget_plan_error"
            ),
            "completed_services": result.get(
                "completed_services", []
            ),
            "services": {},
        }

        # Normalize individual service responses.
        for category in SERVICE_CATEGORIES:

            # Budget-qualified vendors from supervisor.
            qualified_vendors = result.get(
                f"{category}_qualified_results", []
            )

            # Vendors whose prices are unavailable.
            unpriced_vendors = result.get(
                f"{category}_unpriced_results", []
            )

            # Validate result types.
            if not isinstance(qualified_vendors, list):
                logger.warning(
                    "[%s] Invalid qualified vendor result type: %s",
                    category,
                    type(qualified_vendors).__name__,
                )
                qualified_vendors = []

            if not isinstance(unpriced_vendors, list):
                logger.warning(
                    "[%s] Invalid unpriced vendor result type: %s",
                    category,
                    type(unpriced_vendors).__name__,
                )
                unpriced_vendors = []

            # Category-specific metadata takes priority.
            cache_status = result.get(
                f"{category}_cache_status",
                result.get("cache_status", "unknown"),
            )

            is_stale = result.get(
                f"{category}_is_stale",
                result.get("is_stale", False),
            )

            cache_age = result.get(
                f"{category}_cache_age_seconds",
                result.get("cache_age_seconds"),
            )

            discovery_source = result.get(
                f"{category}_discovery_source",
                result.get("discovery_source", "unknown"),
            )

            service_error = result.get(
                f"{category}_error"
            )

            # Category-specific budget.
            category_budget = category_budgets.get(category)

            # Build normalized category response.
            response["services"][category] = {
                # Keep existing key for frontend compatibility.
                "results": qualified_vendors,

                # Explicit vendor lists.
                "qualified_vendors": qualified_vendors,
                "unpriced_vendors": unpriced_vendors,

                # Budget information.
                "category_budget": category_budget,

                # Discovery metadata.
                "error": service_error,
                "cache_status": cache_status,
                "is_stale": is_stale,
                "cache_age_seconds": cache_age,
                "discovery_source": discovery_source,

                # Result counts.
                "result_count": len(qualified_vendors),
                "qualified_count": len(qualified_vendors),
                "unpriced_count": len(unpriced_vendors),
            }

            # API diagnostic logging.
            logger.info(
                "[API][%s] Qualified: %d | Unpriced: %d | "
                "Budget: %s | Cache: %s | Source: %s",
                category,
                len(qualified_vendors),
                len(unpriced_vendors),
                category_budget,
                cache_status,
                discovery_source,
            )

        logger.info(
            "Event planning completed. Services executed: %s",
            response["completed_services"],
        )

        return response

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Event planning API failed"
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Event planning failed. "
                "Please check backend logs."
            ),
        )
