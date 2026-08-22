from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import JSONResponse
from src.llm.client import LLMTriageClient
from src.llm.schema import TriageRequest, TriageResponse

router = APIRouter(prefix="/triage", tags=["LLM Triage"])
llm_client = LLMTriageClient()


@router.post(
    "",
    response_model=TriageResponse,
    status_code=status.HTTP_200_OK,
    summary="Triage Support Message",
    description="Classifies an incoming customer support inquiry into a structured routing record using LLM with Pydantic validation.",
    responses={
        200: {"description": "Message triaged and validated successfully", "model": TriageResponse},
        400: {"description": "Input validation error (missing or invalid 'text' field)"},
        422: {"description": "Model output failed schema validation after repair attempt"},
        504: {"description": "LLM provider call timed out"},
    },
)
async def triage_message_endpoint(request: Request):
    # 1. Parse JSON body
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Invalid JSON request body"},
        )

    if not isinstance(body, dict):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Request body must be a JSON object containing 'text'"},
        )

    text = body.get("text")
    if text is None:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Field 'text' is required"},
        )

    if not isinstance(text, str) or not text.strip():
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Field 'text' cannot be empty or whitespace only"},
        )

    if len(text.strip()) > 2000:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Field 'text' exceeds maximum limit of 2000 characters"},
        )

    # 2. Execute LLM Pipeline
    try:
        result, metadata = llm_client.triage_message(text=text.strip())
        return result
    except TimeoutError:
        return JSONResponse(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            content={"error": "LLM provider call timed out after 30 seconds"},
        )
    except ValueError as ve:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"error": f"Model output rejected: {str(ve)}"},
        )
    except Exception as e:
        error_str = str(e).lower()
        if "timeout" in error_str:
            return JSONResponse(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                content={"error": "LLM provider request timed out"},
            )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"error": f"LLM service unavailable: {str(e)}"},
        )
