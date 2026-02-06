# CLAUDE.md

This file is the **authoritative coding contract** for Claude Code (claude.ai/code) when working in this repository.

If there is ambiguity, Claude must follow this file strictly.  
If there is conflict, **this file wins**.

---

# 🚨 CODING CONTRACT (NON-NEGOTIABLE)

Claude: you MUST implement code changes according to the rules below.  
Do not invent alternative architectures, shortcuts, or partial implementations.

This repository MUST conform to the **GOAT FastAPI Production API Template** with full observability, agent tracing, and async correctness.

Failure modes you must avoid:
- Half-wired observability
- Sync I/O in request paths
- High-cardinality Prometheus labels
- Missing token tracking
- Import-time side effects

---

## Target Architecture: GOAT FastAPI Template

The system MUST include:

### Core Platform
- **FastAPI** + uvicorn/uvloop
- **Async-first** Python (`asyncio` everywhere)
- **PostgreSQL** via **SQLAlchemy async** + Alembic
- **Pydantic v2**

### Observability (Required)
- **Structured logging** (JSON via structlog)
- **Sentry**
  - Error tracking
  - Performance tracing (sampling via env)
- **Prometheus**
  - Request count
  - Request latency histogram
  - Low-cardinality labels only
- **Health & readiness endpoints**

### Resilience (Required)
- **Circuit breaking mechanism** around external calls and non-DB dependencies
  - LLM providers (OpenAI/Anthropic/GenAI)
  - HTTP calls (SERP, Apify, Naruto, etc.)
  - Redis/Mongo/Elasticsearch where appropriate (optional per criticality)
- **Timeouts + retries** must be explicit and compatible with Temporal retry policies

#### Circuit Breaker Implementation

**Library: [aiobreaker](https://github.com/arlyon/aiobreaker)** - Production-grade async circuit breaker

The circuit breaker is implemented in `utils/circuit_breaker.py` using the `aiobreaker` library with Prometheus metrics integration.

**States:**
- `CLOSED` - Normal operation, requests pass through
- `OPEN` - Service failing, requests fail fast (no external calls)
- `HALF_OPEN` - Testing if service has recovered

**Configuration:**
- `fail_max` - Number of consecutive failures before opening (default: 5)
- `reset_timeout` - Seconds before testing recovery (default: 30)
- `exclude` - List of exception types that should NOT count as failures

**Usage Patterns:**

```python
# =============================================================================
# PATTERN 1: Decorator (recommended for dedicated service functions)
# =============================================================================
from utils.circuit_breaker import circuit_breaker

@circuit_breaker("openai", fail_max=3, reset_timeout=60)
async def call_openai(prompt: str) -> str:
    return await client.chat.completions.create(...)

# Access the breaker for inspection
print(call_openai.circuit_breaker.state)

# =============================================================================
# PATTERN 2: Get breaker and use directly
# =============================================================================
from utils.circuit_breaker import get_circuit_breaker

breaker = get_circuit_breaker("anthropic", fail_max=5, reset_timeout=30)

# Option A: call_async method
result = await breaker.call_async(anthropic_client.messages.create, model="...", messages=[...])

# Option B: Context manager (aiobreaker supports this)
async with breaker:
    response = await some_external_call()

# =============================================================================
# PATTERN 3: Exclude business exceptions
# =============================================================================
from utils.circuit_breaker import circuit_breaker

class NotFoundError(Exception):
    pass

@circuit_breaker("my_api", exclude=[NotFoundError])  # NotFoundError won't trip the breaker
async def fetch_item(item_id: str):
    ...
```

**Prometheus Integration:**

Circuit breaker state is exported via custom listener:
- `circuit_breaker_state{service="openai"}` - 0=closed, 1=open, 2=half_open

State changes and failures are automatically logged via structlog.

**Best Practices:**
1. Use circuit breakers for ALL external HTTP calls (LLM providers, SERP, Apify, etc.)
2. Use conservative thresholds in production (start with fail_max=5)
3. Configure reset_timeout compatible with Temporal retry policies
4. Monitor circuit breaker state in dashboards
5. Use `exclude` for expected business exceptions that shouldn't trip the breaker

**Handling CircuitBreakerError:**

```python
from utils.circuit_breaker import circuit_breaker, CircuitBreakerError

@circuit_breaker("external_api")
async def call_external_api():
    ...

try:
    result = await call_external_api()
except CircuitBreakerError:
    # Circuit is open - fail fast, use fallback or return cached data
    return get_cached_result()
```

#### Current Circuit Breaker Implementations

The following external services are protected by circuit breakers:

| Service | Breaker Name | File | fail_max | reset_timeout | Rationale |
|---------|--------------|------|----------|---------------|-----------|
| OpenAI Embeddings | `openai_embeddings` | `utils/vector_db/embeddings.py` | 5 | 30s | Stable API, more tolerance |
| Elasticsearch | `elasticsearch` | `utils/vector_db/elastic_adapter.py` | 5 | 30s | Internal service, quick recovery |
| SERP API (Google Trends) | `serp_api` | `utils/google_trends.py` | 5 | 60s | Third-party, longer recovery |
| Apify (Pinterest) | `apify` | `utils/pinterest_images.py` | 3 | 60s | Third-party, fail faster |
| Google GenAI/Vertex AI | `google_genai` | `utils/nano_banana.py` | 3 | 60s | Can be flaky, fail faster |
| Naruto API | `naruto_api` | `design_generation/http_client.py` | 3 | 60s | External service |

#### Adding Circuit Breaker to New Services

When adding a new external service call, follow this pattern:

```python
# =============================================================================
# Step 1: Import and create breaker at module level
# =============================================================================
from utils.circuit_breaker import get_circuit_breaker

# Create breaker with appropriate config
_my_service_breaker = get_circuit_breaker(
    "my_service_name",  # Unique name for metrics
    fail_max=5,          # 3-5 for third-party, 5+ for stable services
    reset_timeout=60     # 30s for internal, 60s for external services
)

# =============================================================================
# Step 2: Wrap external calls with circuit breaker
# =============================================================================

# Option A: For simple async function calls
async def call_external_service(data):
    result = await _my_service_breaker.call_async(
        external_client.some_method,
        arg1=data,
        arg2="value"
    )
    return result

# Option B: For complex calls that need a wrapper function
async def call_external_service(data):
    async def _make_request():
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=data) as response:
                return await response.json()

    return await _my_service_breaker.call_async(_make_request)

# Option C: For class methods, use in the method body
class MyServiceClient:
    async def fetch_data(self, query: str):
        return await _my_service_breaker.call_async(
            self._http_client.get,
            "/api/data",
            params={"q": query}
        )
```

#### Configuration Guidelines

| Service Type | fail_max | reset_timeout | Rationale |
|--------------|----------|---------------|-----------|
| Internal services (Redis, ES) | 5-10 | 15-30s | Fast recovery expected |
| Stable cloud APIs (OpenAI, GCP) | 5 | 30-60s | Generally reliable |
| Third-party APIs (Apify, SERP) | 3-5 | 60s | Less reliable, fail faster |
| Critical path services | 10+ | 15s | High tolerance, quick recovery |
| Non-critical services | 3 | 120s | Fail fast, slow recovery ok |

### AI / Agent Stack
- **LangGraph** for agent orchestration
- **LangSmith** tracing (via env vars)
- **Langfuse** LLM observability (callbacks)
- **Token tracking**
  - Per agent run
  - Persisted in DB
  - Exported as Prometheus counters

---

## Non-Negotiable Technical Rules

### Async Discipline
- No sync DB drivers
- No blocking I/O in request paths
- All database access is async

### Database Rules
- PostgreSQL is the source of truth
- SQLAlchemy async ORM
- Alembic for migrations
- No raw SQL in views or services

### Model Conventions (MANDATORY)
All SQLAlchemy models MUST include:
- `id`: **UUIDv7** primary key  
  - Use `uuid6.uuid7()` (or equivalent)
- `created_at`: `int` (epoch seconds UTC)
- `updated_at`: `int` (epoch seconds UTC)

No `datetime` objects in DB models.

### DAO Pattern
- All DB access via DAO classes
- Views → Services → DAO → Models
- Never query the DB directly in views or services

### Database Session Management (CRITICAL)

**NEVER hold a database session throughout long-running operations.** Sessions MUST be short-lived.

#### The Problem

Long-lived sessions cause:
- Connection pool exhaustion under load
- Stale data issues
- Transaction timeout failures
- Memory leaks from accumulated objects

#### Required Pattern: `get_connection_handler_for_app`

Use `get_connection_handler_for_app` from `utils/connection_handler.py` for all database access outside of request-scoped handlers.

```python
# =============================================================================
# CORRECT: Short-lived session for discrete operations
# =============================================================================
from utils.connection_handler import get_connection_handler_for_app
from my_module.dao import MyDAO

async def create_record(data: dict) -> UUID:
    """Create a record using a short-lived session."""
    async with get_connection_handler_for_app() as connection_handler:
        dao = MyDAO(connection_handler.session)
        record = await dao.create(data)
        await connection_handler.session_commit()
        return record.id  # Return ID, not the ORM object

async def update_record(record_id: UUID, updates: dict) -> None:
    """Update a record using a separate short-lived session."""
    async with get_connection_handler_for_app() as connection_handler:
        dao = MyDAO(connection_handler.session)
        await dao.update(record_id, updates)
        await connection_handler.session_commit()

# =============================================================================
# WRONG: Holding session across async operations
# =============================================================================

# DON'T DO THIS - session held across potentially long LLM call
async with get_connection_handler_for_app() as connection_handler:
    dao = MyDAO(connection_handler.session)
    record = await dao.create(data)
    await connection_handler.session_commit()

    # BAD: LLM call while session is open
    result = await call_llm(prompt)  # This could take 30+ seconds!

    await dao.update(record.id, {"result": result})
    await connection_handler.session_commit()
```

#### Pattern for Long-Running Operations (e.g., Agent Tracking)

When tracking operations that span async work (like LLM calls), store IDs not sessions:

```python
from utils.connection_handler import get_connection_handler_for_app
from uuid import UUID
from typing import Optional

class LongRunningOperationTracker:
    """
    Track long-running operations WITHOUT holding DB session.

    Sessions are created only when needed (create, update) and closed immediately.
    """

    def __init__(self, operation_name: str):
        self.operation_name = operation_name
        # Store ID, not session or ORM object
        self.record_id: Optional[UUID] = None

    async def _create_record(self) -> Optional[UUID]:
        """Create record using a short-lived session."""
        try:
            async with get_connection_handler_for_app() as connection_handler:
                dao = OperationDAO(connection_handler.session)
                record = await dao.create(
                    name=self.operation_name,
                    status="started",
                )
                await connection_handler.session_commit()
                return record.id  # Return just the ID
        except Exception as e:
            logger.warning("failed_to_create_record", error=str(e))
            return None

    async def _update_record(self, status: str, result: Optional[dict] = None) -> None:
        """Update record using a separate short-lived session."""
        if not self.record_id:
            return

        try:
            async with get_connection_handler_for_app() as connection_handler:
                dao = OperationDAO(connection_handler.session)
                await dao.update(
                    record_id=self.record_id,
                    status=status,
                    result=result,
                )
                await connection_handler.session_commit()
        except Exception as e:
            logger.warning("failed_to_update_record", error=str(e))

    async def __aenter__(self):
        # Create record with short-lived session
        self.record_id = await self._create_record()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        # Update record with separate short-lived session
        status = "failed" if exc_type else "succeeded"
        await self._update_record(status)
        return False  # Don't suppress exceptions
```

#### Reference Implementation

See `utils/agent_tracking/token_tracker.py` for the canonical implementation of this pattern:
- `AgentRunTracker` class demonstrates proper session management
- Sessions created only for `_create_agent_run()` and `_update_agent_run()`
- IDs stored as instance attributes, not ORM objects
- Graceful error handling that doesn't fail the parent operation

#### Session Management Rules

1. **DO** use `get_connection_handler_for_app` as an async context manager
2. **DO** commit explicitly with `await connection_handler.session_commit()`
3. **DO** store IDs (UUID), not ORM objects, for later use
4. **DO** create separate sessions for separate logical operations
5. **DON'T** hold sessions across `await` calls to external services (LLM, HTTP, etc.)
6. **DON'T** store SQLAlchemy model instances for use outside their session scope
7. **DON'T** use a session factory directly - use the connection handler

---

## Required Observability Components

Claude MUST ensure these are fully wired, not just implemented.

### Logging (Production-Grade Implementation)

**CRITICAL: Always use structlog via `config/logging.py`. NEVER use stdlib `logging` directly.**

The logging system is implemented in `config/logging.py` and provides production-grade structured logging.

#### Core Requirement: Use structlog ALWAYS

```python
# CORRECT - Always use this pattern
from config.logging import get_logger
logger = get_logger(__name__)

# WRONG - Never do this
import logging
logger = logging.getLogger(__name__)  # FORBIDDEN
```

#### Core Components

- **`structlog`** - Structured logging library (MANDATORY)
- **JSON output** - For non-local environments (GCP/K8s compatible)
- **Console output** - Colored console for local development
- **Request context** - Automatic propagation of request_id, user_id, org_id

#### Required Log Fields

Every log entry MUST include:
- `timestamp` - ISO format timestamp
- `level` - Log level (info, warning, error, etc.)
- `event` - Event name (e.g., "request_completed")
- `service` - Service name ("night_eye")
- `environment` - Environment (local, staging, prod)

Request-scoped logs MUST also include:
- `request_id` - Unique identifier for distributed tracing
- `method` - HTTP method
- `path` - Request path
- `status_code` - Response status
- `latency_ms` - Request duration in milliseconds

#### Usage Patterns

```python
# =============================================================================
# PATTERN 1: Module-level logger (ALWAYS use this)
# =============================================================================
from config.logging import get_logger

logger = get_logger(__name__)

# Basic structured logging - use keyword arguments for context
logger.info("processing_started", item_id=123, batch_size=50)
logger.warning("rate_limit_approaching", current=95, limit=100)
logger.error("processing_failed", error=str(e), error_type=type(e).__name__)

# With exception info (automatically captured)
try:
    risky_operation()
except Exception as e:
    logger.exception("operation_failed", operation="risky_operation")

# =============================================================================
# PATTERN 2: Request context (in middleware/handlers)
# =============================================================================
from config.logging import bind_request_context, clear_request_context

# Bind at request start - all subsequent logs include these fields
bind_request_context(request_id="abc-123", user_id="user-456", org_id="org-789")

# ... handle request - all logger calls automatically include request_id, user_id, org_id ...

# Clear at request end
clear_request_context()

# =============================================================================
# PATTERN 3: Access log context manager (for standardized request logging)
# =============================================================================
from config.logging import AccessLogContext

with AccessLogContext(method="GET", path="/api/v1/items", request_id="abc-123") as ctx:
    response = handle_request()
    ctx.set_response(response.status_code)
# Automatically logs: request_completed with method, path, status_code, latency_ms

# =============================================================================
# PATTERN 4: Streaming response logging
# =============================================================================
from config.logging import StreamingAPICallLogger

with StreamingAPICallLogger(endpoint="/stream", method="GET") as stream_ctx:
    # ... setup streaming response ...
    pass
# Call stream_ctx.log_stream_completion(chunk_count=N) when stream ends
```

#### Configuration

Logging is configured via environment variables:
- `LOG_LEVEL` - Log level (DEBUG, INFO, WARNING, ERROR). Default: INFO
- `ENV` - Environment name. When != "local", outputs JSON

#### Sensitive Data Filtering

The logger automatically redacts sensitive keys:
- password, secret, token, api_key, auth, credential
- access_token, refresh_token, jwt, bearer
- prompt, raw_prompt (to protect PII in LLM inputs)

#### External Library Logging

Configure external library log levels in `configure_external_library_logging()`:
- HTTP clients (httpx, urllib3): WARNING
- LLM providers (openai, anthropic): WARNING
- Database drivers (asyncpg, sqlalchemy): WARNING
- LangChain: INFO (but langchain_core: WARNING)

#### Initialization (CRITICAL)

Logging MUST be initialized during application startup:

```python
# In utils/load_config.py or app lifespan
from config.logging import configure_logging, configure_external_library_logging

async def run_on_startup():
    configure_logging()
    configure_external_library_logging()
```

DO NOT configure logging at import time (no module-level side effects).

#### Structlog Best Practices

1. **Event names should be snake_case verbs**: `"request_started"`, `"user_created"`, `"payment_failed"`
2. **Use keyword arguments for context**: `logger.info("event", key=value)` not `logger.info(f"event {value}")`
3. **Don't interpolate strings**: Let structlog handle formatting for proper JSON output
4. **Log at appropriate levels**:
   - `debug`: Detailed diagnostic info (disabled in prod)
   - `info`: Normal operations, milestones
   - `warning`: Unexpected but handled situations
   - `error`: Errors that need attention
   - `exception`: Errors with stack traces

```python
# GOOD - structured, searchable, parseable
logger.info("order_processed", order_id=order.id, total=order.total, items=len(order.items))

# BAD - unstructured, hard to parse
logger.info(f"Processed order {order.id} with total ${order.total}")
```

#### Log Output Examples

**Local (Console):**
```
2026-02-03T10:30:45.123Z [info     ] request_completed    method=GET path=/api/v1/items status_code=200 latency_ms=45.2
```

**Production (JSON):**
```json
{"timestamp":"2026-02-03T10:30:45.123456+00:00","level":"info","event":"request_completed","service":"night_eye","environment":"prod","request_id":"abc-123","method":"GET","path":"/api/v1/items","status_code":200,"latency_ms":45.2,"caller_module":"views.py","caller_function":"get_items","caller_line":42}
```

### Sentry
- Initialized centrally (startup/lifespan)
- Enabled in staging and prod
- Captures:
  - Unhandled exceptions
  - Performance traces
- Config via env:
  - `SENTRY_DSN`
  - `SENTRY_TRACES_SAMPLE_RATE`
  - `ENV`

### Prometheus
- `/metrics` endpoint
- Metrics MUST include:
  - HTTP request count
  - HTTP request latency histogram
- Labels MUST include:
  - HTTP method
  - **Route template** (not raw paths)
  - Status or status class
- Labels MUST NOT include:
  - request_id
  - user_id
  - UUIDs
  - free-form strings

---

## Agent Observability & Token Tracking (HARD REQUIREMENT)

Claude MUST implement **real token tracking**, not placeholders.

### Token Tracking Rules
- Extract token usage from provider metadata when available
- Track:
  - prompt_tokens
  - completion_tokens
  - total_tokens
- Accumulate across all LLM calls in an agent run
- Persist token usage in DB

### AgentRun Persistence
A table/model MUST exist with at least:
- `id` (UUIDv7)
- `created_at`, `updated_at`
- `request_id`
- `graph_name`
- `status` (`started|succeeded|failed`)
- `latency_ms`
- `model`
- `prompt_tokens`
- `completion_tokens`
- `total_tokens`
- `metadata` (JSONB, safe structured data only)

### Prometheus LLM Metrics
Export counters:
- `llm_tokens_total{model, type="prompt|completion|total", graph_name}`

No high-cardinality labels allowed.

---

## LangGraph, LangSmith, Langfuse Rules

### LangGraph
- Graphs MUST be constructed in a function (`build_graph`)
- No import-time graph execution
- Agent endpoints pass:
  - request_id
  - tracing metadata
  - graph_name

### LangSmith
- Enabled via env vars only
- Claude MUST NOT hardcode API keys
- Required env vars:
  - `LANGCHAIN_TRACING_V2=true`
  - `LANGCHAIN_API_KEY`
  - `LANGCHAIN_PROJECT`

### Langfuse
- Integrated via LangChain callbacks
- Automatically traces LLM calls
- Callback MUST coexist with token tracking

---

## Agent Module Structure (MANDATORY)

When adding agents to a module, follow this standard folder structure using **Deep Agents** (`deepagents` package) with LangGraph and LangChain.

### Required Package

```bash
pip install deepagents
# or
uv add deepagents
```

The `deepagents` package provides:
- `create_deep_agent()` - Main entry point for creating agents
- `TodoListMiddleware` - Planning and task tracking
- `SummarizationMiddleware` - Context window management for long conversations
- `FilesystemMiddleware` - File operations
- `SubAgentMiddleware` - Sub-agent spawning

**References:**
- [deepagents PyPI](https://pypi.org/project/deepagents/)
- [deepagents GitHub](https://github.com/langchain-ai/deepagents)
- [LangChain Middleware Docs](https://docs.langchain.com/oss/python/deepagents/middleware)

### Folder Structure

```
module_name/
├── models.py
├── dao.py
├── schemas.py
├── services.py
├── views.py
├── routes.py
├── constants.py
├── agents/                      # Agent module folder
│   ├── __init__.py
│   ├── orchestrator.py          # Main orchestrator agent
│   ├── sub_agents.py            # Sub-agent definitions
│   ├── tools.py                 # Tool definitions (if few tools)
│   └── tools/                   # Tool folder (if many tools)
│       ├── __init__.py
│       ├── executor_tools.py    # Execution-related tools
│       ├── knowledge_base_tools.py  # KB/search tools
│       ├── analysis_tools.py    # Analysis/processing tools
│       └── mcp_tools.py         # MCP integration tools
└── temporal/
    ├── workflow.py
    ├── activities/
    └── workers/
```

### orchestrator.py - Main Orchestrator Agent

The orchestrator is the primary entry point that coordinates sub-agents and tools.

```python
# =============================================================================
# module_name/agents/orchestrator.py
# =============================================================================
"""
Main orchestrator agent for [module_name].

Uses deepagents with TodoListMiddleware and SummarizationMiddleware
for planning and context management.
"""
from typing import Dict, Any, Optional
from uuid import UUID
import uuid

from deepagents import create_deep_agent
from deepagents.middleware import (
    TodoListMiddleware,
    SummarizationMiddleware,
)
from langchain_openai import ChatOpenAI
from langchain_community.tools import TavilySearchResults

from config.logging import get_logger
from utils.agent_tracking.token_tracker import track_agent_run

from .sub_agents import research_agent, analysis_agent
from .tools import get_all_tools

logger = get_logger(__name__)

# =============================================================================
# Default Tools - ALL agents should have web search
# =============================================================================

def get_web_search_tool():
    """
    Get web search tool - REQUIRED for all agents by default.
    Uses Tavily for reliable web search.
    """
    return TavilySearchResults(
        max_results=5,
        search_depth="advanced",
        include_answer=True,
    )


# =============================================================================
# Orchestrator Agent
# =============================================================================

def build_orchestrator_agent(
    model: str = "gpt-4o",
    include_web_search: bool = True,  # Default True - all agents get web search
    additional_tools: Optional[list] = None,
):
    """
    Build the main orchestrator agent with middleware.

    Args:
        model: LLM model to use
        include_web_search: Whether to include web search (default: True)
        additional_tools: Additional tools to include

    Returns:
        Compiled LangGraph agent
    """
    tools = []

    # Web search is included by default for all agents
    if include_web_search:
        tools.append(get_web_search_tool())

    # Add module-specific tools
    tools.extend(get_all_tools())

    # Add any additional tools
    if additional_tools:
        tools.extend(additional_tools)

    # Create the deep agent with middleware
    agent = create_deep_agent(
        model=ChatOpenAI(model=model, temperature=0),
        system_prompt=ORCHESTRATOR_SYSTEM_PROMPT,
        tools=tools,
        middleware=[
            # TodoListMiddleware for planning and task tracking
            TodoListMiddleware(),
            # SummarizationMiddleware for long conversations (>170K tokens)
            SummarizationMiddleware(
                model=ChatOpenAI(model="gpt-4o-mini", temperature=0),
                trigger={"tokens": 100000},  # Trigger summarization at 100K tokens
                keep={"messages": 20},        # Keep last 20 messages intact
            ),
        ],
    )

    return agent


ORCHESTRATOR_SYSTEM_PROMPT = """You are the orchestrator agent for [module_name].

Your responsibilities:
1. Understand the user's request
2. Break down complex tasks using the todo list
3. Delegate to specialized sub-agents when appropriate
4. Use web search for current information
5. Synthesize results into a coherent response

Always:
- Use the write_todos tool to track progress on multi-step tasks
- Use web search to verify current information
- Delegate specialized tasks to appropriate sub-agents
- Provide clear, structured responses
"""


# =============================================================================
# Agent Runner with Token Tracking
# =============================================================================

async def run_orchestrator(
    input_text: str,
    state: Dict[str, Any],
    model: str = "gpt-4o",
) -> Dict[str, Any]:
    """
    Run the orchestrator agent with token tracking.

    Args:
        input_text: User input text
        state: Workflow state containing request_id
        model: Model to use

    Returns:
        Agent response with results
    """
    agent = build_orchestrator_agent(model=model)
    request_id = state.get("request_id", str(uuid.uuid4()))

    async with track_agent_run(
        agent_name="module_name.orchestrator",
        request_id=request_id,
        model=model,
    ) as tracker:
        # Use ainvoke for async execution
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": input_text}]},
            config={"configurable": {"thread_id": request_id}},
        )

        # Record token usage from result
        tracker.record_result(result)

    return {
        "output": result["messages"][-1].content,
        "messages": result["messages"],
    }
```

### sub_agents.py - Sub-Agent Definitions

```python
# =============================================================================
# module_name/agents/sub_agents.py
# =============================================================================
"""
Sub-agent definitions for specialized tasks.

Each sub-agent focuses on a specific capability and can be
invoked by the orchestrator or used independently.
"""
from deepagents import create_deep_agent
from deepagents.middleware import SummarizationMiddleware
from langchain_openai import ChatOpenAI
from langchain_community.tools import TavilySearchResults

from config.logging import get_logger

logger = get_logger(__name__)


# =============================================================================
# Research Sub-Agent
# =============================================================================

def build_research_agent(model: str = "gpt-4o"):
    """
    Build a research-focused sub-agent.

    Specializes in web research, information gathering,
    and source verification.
    """
    return create_deep_agent(
        model=ChatOpenAI(model=model, temperature=0),
        system_prompt=RESEARCH_AGENT_PROMPT,
        tools=[
            TavilySearchResults(max_results=10, search_depth="advanced"),
        ],
        middleware=[
            SummarizationMiddleware(
                model=ChatOpenAI(model="gpt-4o-mini", temperature=0),
                trigger={"tokens": 50000},
                keep={"messages": 10},
            ),
        ],
    )


RESEARCH_AGENT_PROMPT = """You are a research specialist agent.

Your job is to:
1. Conduct thorough web research on the given topic
2. Find authoritative and recent sources
3. Verify information across multiple sources
4. Compile findings with proper citations

Always cite your sources and note the publication date of information.
"""


# =============================================================================
# Analysis Sub-Agent
# =============================================================================

def build_analysis_agent(model: str = "gpt-4o"):
    """
    Build an analysis-focused sub-agent.

    Specializes in data analysis, pattern recognition,
    and insight generation.
    """
    return create_deep_agent(
        model=ChatOpenAI(model=model, temperature=0),
        system_prompt=ANALYSIS_AGENT_PROMPT,
        tools=[
            TavilySearchResults(max_results=5),  # Still has web search
        ],
        middleware=[
            SummarizationMiddleware(
                model=ChatOpenAI(model="gpt-4o-mini", temperature=0),
                trigger={"tokens": 50000},
                keep={"messages": 10},
            ),
        ],
    )


ANALYSIS_AGENT_PROMPT = """You are an analysis specialist agent.

Your job is to:
1. Analyze provided data and information
2. Identify patterns and trends
3. Generate actionable insights
4. Present findings in a structured format

Always support your analysis with evidence and reasoning.
"""


# =============================================================================
# Factory function for getting sub-agents
# =============================================================================

def get_sub_agent(agent_type: str, model: str = "gpt-4o"):
    """
    Factory function to get sub-agents by type.

    Args:
        agent_type: Type of agent ('research', 'analysis', etc.)
        model: LLM model to use

    Returns:
        Compiled LangGraph agent
    """
    agents = {
        "research": build_research_agent,
        "analysis": build_analysis_agent,
    }

    if agent_type not in agents:
        raise ValueError(f"Unknown agent type: {agent_type}. Available: {list(agents.keys())}")

    return agents[agent_type](model=model)
```

### tools.py - Simple Tools File

For modules with few tools, use a single `tools.py` file:

```python
# =============================================================================
# module_name/agents/tools.py
# =============================================================================
"""
Tool definitions for [module_name] agents.

All tools should be LangChain-compatible tools that can be
used by the orchestrator and sub-agents.
"""
from typing import List, Optional
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from config.logging import get_logger

logger = get_logger(__name__)


# =============================================================================
# Tool Schemas (Pydantic models for structured input)
# =============================================================================

class SearchKnowledgeBaseInput(BaseModel):
    """Input schema for knowledge base search."""
    query: str = Field(description="Search query for the knowledge base")
    limit: int = Field(default=10, description="Maximum results to return")


class SaveResultInput(BaseModel):
    """Input schema for saving results."""
    result_type: str = Field(description="Type of result to save")
    data: dict = Field(description="Result data to save")


# =============================================================================
# Tool Definitions
# =============================================================================

@tool(args_schema=SearchKnowledgeBaseInput)
async def search_knowledge_base(query: str, limit: int = 10) -> List[dict]:
    """
    Search the internal knowledge base for relevant information.

    Use this tool to find existing data, documents, or records
    in the system's knowledge base.
    """
    logger.info("knowledge_base_search", query=query, limit=limit)

    # Implementation here - connect to your vector DB, ES, etc.
    # Example:
    # results = await vector_db.search(query, limit=limit)
    # return results

    return []  # Placeholder


@tool(args_schema=SaveResultInput)
async def save_result(result_type: str, data: dict) -> dict:
    """
    Save a result to the database.

    Use this tool to persist analysis results, reports,
    or other generated data.
    """
    logger.info("saving_result", result_type=result_type)

    # Implementation here - save to your database
    # Example:
    # async with get_connection_handler_for_app() as conn:
    #     dao = ResultDAO(conn.session)
    #     record = await dao.create(result_type=result_type, data=data)
    #     await conn.session_commit()
    #     return {"id": str(record.id), "status": "saved"}

    return {"status": "saved"}  # Placeholder


# =============================================================================
# Tool Registry
# =============================================================================

def get_all_tools() -> list:
    """
    Get all tools for this module.

    Returns:
        List of all available tools
    """
    return [
        search_knowledge_base,
        save_result,
    ]
```

### tools/ Folder - For Many Tools

When you have many tools, organize them into a folder with category files:

```
agents/tools/
├── __init__.py              # Exports get_all_tools()
├── executor_tools.py        # Execution/action tools
├── knowledge_base_tools.py  # Search/retrieval tools
├── analysis_tools.py        # Analysis/processing tools
└── mcp_tools.py             # MCP integration tools
```

```python
# =============================================================================
# module_name/agents/tools/__init__.py
# =============================================================================
"""
Tool registry for [module_name] agents.

Aggregates all tools from category-specific modules.
"""
from .executor_tools import get_executor_tools
from .knowledge_base_tools import get_knowledge_base_tools
from .analysis_tools import get_analysis_tools
from .mcp_tools import get_mcp_tools


def get_all_tools() -> list:
    """
    Get all tools from all categories.

    Returns:
        Combined list of all available tools
    """
    tools = []
    tools.extend(get_executor_tools())
    tools.extend(get_knowledge_base_tools())
    tools.extend(get_analysis_tools())
    tools.extend(get_mcp_tools())
    return tools


__all__ = [
    "get_all_tools",
    "get_executor_tools",
    "get_knowledge_base_tools",
    "get_analysis_tools",
    "get_mcp_tools",
]
```

### Key Patterns Summary

| Component | Purpose | Key Features |
|-----------|---------|--------------|
| `orchestrator.py` | Main entry point | Coordinates sub-agents, uses TodoListMiddleware, SummarizationMiddleware |
| `sub_agents.py` | Specialized agents | Focused capabilities, can be invoked independently |
| `tools.py` | Tool definitions | LangChain-compatible tools with Pydantic schemas |
| `tools/` folder | Organized tools | Category-based organization for large tool sets |

### Agent Best Practices

1. **Web Search by Default**: All agents MUST include web search tool unless explicitly disabled
2. **Token Tracking**: Always wrap agent runs with `track_agent_run` context manager
3. **Middleware Usage**:
   - `TodoListMiddleware` for multi-step tasks and planning
   - `SummarizationMiddleware` for long conversations (trigger at ~100K tokens)
4. **Model Selection**:
   - Use `gpt-4o` for complex reasoning
   - Use `gpt-4o-mini` for summarization middleware to reduce costs
5. **Structured Output**: Use Pydantic models for tool input schemas
6. **Error Handling**: Tools should log errors and return structured error responses
7. **No Import-Time Execution**: Build agents in functions, not at module level

---

## Health & Readiness

Claude MUST ensure these endpoints exist:

```

GET /_healthz   -> returns 200 if process is alive
GET /_readyz    -> returns 200 only if DB is reachable

```

These endpoints must not leak configuration or secrets.

---

## Existing NightEye Repository Context

### Technology Stack
- FastAPI + uvicorn/uvloop
- Async Python
- Temporal for workflows
- PostgreSQL (asyncpg)
- MongoDB (Beanie)
- Redis
- Elasticsearch
- SQLAlchemy async + Alembic
- Pydantic v2
- FastMCP (Claude MCP server)
- OpenAI, Google GenAI, Anthropic Claude
- **deepagents** (LangGraph/LangChain Deep Agents with middleware)
- LangGraph for agent orchestration
- LangChain for tools and LLM integration

### Module Structure Pattern
Each feature module follows:

```
module_name/
├── models.py
├── dao.py
├── schemas.py
├── services.py
├── views.py
├── routes.py
├── constants.py
├── agents/                      # Agent module (if module has AI agents)
│   ├── __init__.py
│   ├── orchestrator.py          # Main orchestrator agent
│   ├── sub_agents.py            # Sub-agent definitions
│   ├── tools.py                 # Tools (or tools/ folder if many)
│   └── tools/                   # Alternative: organized tools folder
│       ├── __init__.py
│       ├── executor_tools.py
│       ├── knowledge_base_tools.py
│       └── mcp_tools.py
└── temporal/
    ├── workflow.py
    ├── activities/
    ├── workers/
    └── constants.py
```

Claude MUST follow this pattern.

**Agent Module Notes:**
- Use `deepagents` package with `create_deep_agent()` for agent creation
- Include `TodoListMiddleware` and `SummarizationMiddleware` by default
- All agents MUST have web search tool unless explicitly disabled
- See "Agent Module Structure" section above for detailed implementation patterns

---

## Routes Pattern (MANDATORY)

Routes are defined in `routes.py` using FastAPI's `APIRouter` and the `add_api_route` method.

**CRITICAL: NEVER use `@router` decorators. ALWAYS use `router.add_api_route()` in routes.py.**

Views (`views.py`) contain ONLY plain async handler functions - no decorators, no route definitions.

### Route File Structure

```python
# =============================================================================
# module_name/routes.py
# =============================================================================
from fastapi import APIRouter

from module_name.schemas import (
    ResponseModel,
    DetailResponseModel,
)
from module_name.views import (
    list_items,
    get_item_detail,
    create_item,
    trigger_workflow,
)

# Create router with module prefix
router = APIRouter(prefix="/module-name")

# =============================================================================
# CRUD Endpoints
# =============================================================================

router.add_api_route(
    path="",
    endpoint=list_items,
    methods=["GET"],
    response_model=ResponseModel,  # Optional: Pydantic response model
    description="Get list of items with filters",
    tags=["Module Name"]  # Optional: OpenAPI tags
)

router.add_api_route(
    path="/{item_id}",
    endpoint=get_item_detail,
    methods=["GET"],
    response_model=DetailResponseModel,
    description="Get detailed item data",
    tags=["Module Name"]
)

router.add_api_route(
    path="",
    endpoint=create_item,
    methods=["POST"],
    description="Create a new item"
)

# =============================================================================
# Workflow Endpoints
# =============================================================================

router.add_api_route(
    path="/workflows/process",
    endpoint=trigger_workflow,
    methods=["POST"],
    description="Trigger processing workflow"
)

# =============================================================================
# Multiple Routers (for versioning or grouping)
# =============================================================================

router_v2 = APIRouter(prefix="/v2/module-name")
router_v2.add_api_route(
    path="",
    endpoint=create_item_v2,
    methods=["POST"],
    description="Create item (v2 API)"
)
```

### Route Registration (in main app)

```python
# In application.py or main.py
from fastapi import FastAPI
from module_name.routes import router, router_v2

app = FastAPI()
app.include_router(router)
app.include_router(router_v2)
```

### Route Patterns Summary

| Pattern | Example | Description |
|---------|---------|-------------|
| List endpoint | `GET /items` | Paginated list with filters |
| Detail endpoint | `GET /items/{id}` | Single item by ID |
| Create endpoint | `POST /items` | Create new item |
| Update endpoint | `PUT /items/{id}` | Update existing item |
| Delete endpoint | `DELETE /items/{id}` | Delete item |
| Workflow trigger | `POST /items/workflows/action` | Trigger async workflow |
| Filter endpoint | `GET /items/filters` | Get filter options for UI |
| Bulk operations | `POST /items/bulk` | Create/update multiple items |

### Route Best Practices

1. **Use `add_api_route`** instead of decorators for explicit route registration
2. **Include `response_model`** for type safety and OpenAPI documentation
3. **Add `description`** for every route for clear API documentation
4. **Use `tags`** to group related endpoints in OpenAPI docs
5. **Use kebab-case** for URL paths (e.g., `/trend-signals`, not `/trend_signals`)
6. **Path parameters** use snake_case in Python (e.g., `item_id`) but appear as-is in URL
7. **Prefix routers** with the module name for namespace isolation

---

## Views Pattern (MANDATORY)

Views are async functions that handle HTTP requests. They delegate to services/DAOs for business logic.

### View File Structure

```python
# =============================================================================
# module_name/views.py
# =============================================================================
"""
Views/handlers for module_name API endpoints.
"""
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, Query

from config.logging import get_logger
from module_name.dao import ItemDAO
from module_name.schemas import (
    CreateItemRequest,
    ItemResponse,
    ItemListResponse,
    WorkflowStatusResponse,
)
from module_name.services.item_service import ItemService
from module_name.temporal.temporal_client import ModuleTemporalClient
from utils.connection_handler import get_connection_handler_for_app

logger = get_logger(__name__)


# =============================================================================
# List Endpoint (with query params)
# =============================================================================

async def list_items(
    category: Optional[str] = Query(default=None, description="Filter by category"),
    status: Optional[str] = Query(default=None, description="Filter by status"),
    search: Optional[str] = Query(default=None, description="Search by name"),
    limit: int = Query(default=20, ge=1, le=100, description="Max results"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
):
    """
    Get list of items with filters.
    """
    try:
        async with get_connection_handler_for_app() as connection_handler:
            service = ItemService(connection_handler)
            items = await service.list_items(
                category=category,
                status=status,
                search=search,
                limit=limit,
                offset=offset,
            )
            return ItemListResponse(
                success=True,
                data=items,
                message=f"Found {len(items)} items"
            )
    except Exception as e:
        logger.error("list_items_failed", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# Detail Endpoint (with path param)
# =============================================================================

async def get_item_detail(
    item_id: UUID,
    include_metadata: bool = Query(default=True, description="Include metadata"),
):
    """
    Get detailed item data by ID.
    """
    try:
        async with get_connection_handler_for_app() as connection_handler:
            service = ItemService(connection_handler)
            item = await service.get_item_detail(item_id, include_metadata)

            if not item:
                raise HTTPException(status_code=404, detail="Item not found")

            return ItemResponse(
                success=True,
                data=item,
                message="Item retrieved successfully"
            )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("get_item_detail_failed", item_id=str(item_id), error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# Create Endpoint (with request body)
# =============================================================================

async def create_item(request: CreateItemRequest):
    """
    Create a new item.
    """
    try:
        async with get_connection_handler_for_app() as connection_handler:
            service = ItemService(connection_handler)
            item = await service.create_item(
                name=request.name,
                category=request.category,
                data=request.data,
            )
            await connection_handler.session.commit()

            return ItemResponse(
                success=True,
                data={"id": str(item.id)},
                message="Item created successfully"
            )
    except Exception as e:
        logger.error("create_item_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# Workflow Trigger Endpoint
# =============================================================================

async def trigger_workflow(request: WorkflowRequest):
    """
    Trigger async workflow via Temporal.
    """
    try:
        client = ModuleTemporalClient()
        workflow_id = await client.start_workflow(
            item_id=request.item_id,
            options=request.options,
        )

        logger.info("workflow_triggered", workflow_id=workflow_id)

        return WorkflowStatusResponse(
            workflow_id=workflow_id,
            status="started",
            message="Workflow triggered successfully"
        )
    except Exception as e:
        logger.error("trigger_workflow_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# Direct DAO Access (for simple cases)
# =============================================================================

async def get_regions():
    """
    Get list of all active regions.
    Simple case - direct DAO access without service layer.
    """
    try:
        async with get_connection_handler_for_app() as connection_handler:
            dao = RegionDAO(connection_handler.session)
            regions = await dao.get_all_active()

            return [
                RegionResponse(
                    id=str(r.id),
                    code=r.code,
                    name=r.name,
                )
                for r in regions
            ]
    except Exception as e:
        logger.error("get_regions_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
```

### View Patterns Summary

| Pattern | Use Case | Example |
|---------|----------|---------|
| Query params | Filtering, pagination | `category: Optional[str] = Query(...)` |
| Path params | Resource identification | `item_id: UUID` (in function signature) |
| Request body | Create/Update payloads | `request: CreateItemRequest` |
| Service layer | Complex business logic | `service = ItemService(connection_handler)` |
| Direct DAO | Simple CRUD | `dao = ItemDAO(connection_handler.session)` |

### View Best Practices

1. **Always use `async def`** for view functions
2. **Use `get_connection_handler_for_app`** for database access
3. **Delegate to services** for complex business logic
4. **Use DAOs directly** for simple CRUD operations
5. **Return Pydantic models** or dictionaries (never ORM objects)
6. **Handle errors** with try/except and HTTPException
7. **Log errors** with structured logging before raising
8. **Use Query()** for optional query parameters with descriptions
9. **Commit explicitly** after create/update operations
10. **Re-raise HTTPException** to preserve status codes

---

## Services Pattern (MANDATORY)

Services contain business logic and coordinate between multiple DAOs.

### Service File Structure

```python
# =============================================================================
# module_name/services.py (or module_name/services/item_service.py)
# =============================================================================
"""
Service layer for module_name business logic.
"""
from typing import List, Optional, Tuple
from uuid import UUID

import uuid6

from config.logging import get_logger
from module_name.dao import ItemDAO, CategoryDAO
from module_name.models import Item
from utils.connection_handler import ConnectionHandler, get_connection_handler_for_app

logger = get_logger(__name__)


# =============================================================================
# Service with Connection Handler (injected)
# =============================================================================

class ItemService:
    """
    Service for managing items.

    Connection handler is injected, allowing the caller to control
    the session lifecycle.
    """

    def __init__(self, connection_handler: ConnectionHandler):
        """Initialize service with connection handler."""
        self.connection_handler = connection_handler
        self.item_dao = ItemDAO(connection_handler.session)
        self.category_dao = CategoryDAO(connection_handler.session)

    async def list_items(
        self,
        category: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> List[dict]:
        """
        Get paginated list of items with filters.
        """
        items = await self.item_dao.get_with_filters(
            category=category,
            status=status,
            search=search,
            limit=limit,
            offset=offset,
        )

        return [self._format_item(item) for item in items]

    async def get_item_detail(
        self,
        item_id: UUID,
        include_metadata: bool = True,
    ) -> Optional[dict]:
        """
        Get detailed item data.
        """
        item = await self.item_dao.get_by_id(item_id)
        if not item:
            return None

        result = self._format_item(item)

        if include_metadata:
            result["metadata"] = await self._get_metadata(item_id)

        return result

    async def create_item(
        self,
        name: str,
        category: str,
        data: Optional[dict] = None,
    ) -> Item:
        """
        Create a new item with validation.
        """
        # Validate category exists
        category_obj = await self.category_dao.get_by_name(category)
        if not category_obj:
            raise ValueError(f"Category '{category}' not found")

        # Create item
        item = await self.item_dao.create(
            name=name,
            category_id=category_obj.id,
            data=data or {},
        )

        logger.info("item_created", item_id=str(item.id), name=name)
        return item

    def _format_item(self, item: Item) -> dict:
        """Format item for API response."""
        return {
            "id": str(item.id),
            "name": item.name,
            "category": item.category,
            "status": item.status,
            "created_at": item.created_at,
        }

    async def _get_metadata(self, item_id: UUID) -> dict:
        """Get additional metadata for item."""
        # Implementation...
        return {}


# =============================================================================
# Service with Static Methods (standalone operations)
# =============================================================================

class ItemCrudService:
    """
    Service with static methods for standalone operations.

    Each method creates its own connection handler for isolated
    database operations.
    """

    def __init__(self):
        """Empty init - all methods are static."""
        pass

    @staticmethod
    async def create_empty_record(user_input: str) -> Tuple[UUID, str]:
        """
        Create an empty record and return its ID.

        Uses short-lived session for the operation.
        """
        new_id = uuid6.uuid7()

        async with get_connection_handler_for_app() as connection_handler:
            dao = ItemDAO(connection_handler.session)
            await dao.create(
                id=new_id,
                user_input=user_input,
                status="processing",
            )
            await connection_handler.session.commit()

            logger.info("empty_record_created", record_id=str(new_id))

        return new_id, user_input

    @staticmethod
    async def get_by_id(item_id: UUID) -> Optional[dict]:
        """
        Get item by ID.
        """
        async with get_connection_handler_for_app() as connection_handler:
            dao = ItemDAO(connection_handler.session)
            item = await dao.get_by_id(item_id)

        return item

    @staticmethod
    async def get_with_filters(
        status: Optional[str] = None,
        limit: int = 10,
        offset: int = 0,
    ) -> Tuple[List[dict], int]:
        """
        Get items with filters and total count.
        """
        async with get_connection_handler_for_app() as connection_handler:
            dao = ItemDAO(connection_handler.session)
            items = await dao.get_with_filters(
                status=status,
                limit=limit,
                offset=offset,
            )
            total = await dao.count_with_filters(status=status)

        return items, total
```

### Service Patterns Summary

| Pattern | Use Case | Example |
|---------|----------|---------|
| Injected connection | View-controlled session | `ItemService(connection_handler)` |
| Static methods | Standalone operations | `@staticmethod async def create(...)` |
| Multiple DAOs | Cross-entity operations | `self.item_dao`, `self.category_dao` |
| Validation | Business rules | `if not category: raise ValueError(...)` |

### Service Best Practices

1. **Inject ConnectionHandler** for view-controlled sessions
2. **Use static methods** for standalone operations with own sessions
3. **Never hold sessions** across async external calls
4. **Validate inputs** before DAO operations
5. **Log important operations** with structured logging
6. **Return dictionaries** or simple types (not ORM objects)
7. **Keep services focused** on single responsibility
8. **Use multiple DAOs** for cross-entity operations

---

## DAO Pattern (MANDATORY)

DAOs (Data Access Objects) handle all database operations and extend `BaseDAO`.

### BaseDAO Reference

```python
# =============================================================================
# utils/dao.py - BaseDAO (DO NOT MODIFY)
# =============================================================================
from sqlalchemy import inspect, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified, flag_dirty
from sqlalchemy.exc import IntegrityError


class BaseDAO:
    """Base DAO with common database operations."""

    def __init__(self, session: AsyncSession, db_model):
        self.session = session
        self.db_model = db_model

    async def _flush(self):
        await self.session.flush()

    async def _commit(self):
        await self.session.commit()

    async def _execute_query(self, query):
        return await self.session.execute(query)

    def get_orm_object(self, **kwargs):
        return self.db_model(**kwargs)

    def add_object(self, create_object_dict=None, **create_kwargs):
        kwargs = create_object_dict or create_kwargs
        orm_object = self.get_orm_object(**kwargs)
        self.session.add(orm_object)
        return orm_object

    @staticmethod
    def flag_modified(orm_obj, key: str):
        flag_modified(orm_obj, key=key)

    async def create(self, create_object_dict=None, **create_kwargs):
        orm_object = self.add_object(create_object_dict, **create_kwargs)
        await self._commit()
        return orm_object

    async def update_by_pk(self, pk_values, update_values_dict=None, **update_kwargs):
        if not isinstance(pk_values, list):
            pk_values = [pk_values]
        pk_field_name = inspect(self.db_model).primary_key[0].name
        pk_field = getattr(self.db_model, pk_field_name)
        kwargs = update_values_dict or update_kwargs
        update_query = update(self.db_model).where(pk_field.in_(pk_values)).values(**kwargs)
        return await self._execute_query(update_query)

    async def get_by_pk(self, pk_value):
        return await self.session.get(self.db_model, pk_value)

    async def bulk_insert(self, mappings):
        try:
            await self.session.run_sync(
                lambda ses: ses.bulk_insert_mappings(self.db_model, mappings)
            )
            await self.session.commit()
        except IntegrityError as e:
            await self.session.rollback()
            raise e
```

### DAO File Structure

```python
# =============================================================================
# module_name/dao.py
# =============================================================================
from typing import Optional, List, Dict, Tuple
from uuid import UUID

from sqlalchemy import select, func, desc, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from module_name.models import Item, Category
from utils.dao import BaseDAO


class ItemDAO(BaseDAO):
    """DAO for managing Item model."""

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, db_model=Item)

    # =========================================================================
    # Query Methods
    # =========================================================================

    async def get_by_id(self, item_id: UUID) -> Optional[Item]:
        """Get item by ID."""
        query = select(Item).where(Item.id == item_id)
        result = await self._execute_query(query)
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Optional[Item]:
        """Get item by unique name."""
        query = select(Item).where(Item.name == name)
        result = await self._execute_query(query)
        return result.scalar_one_or_none()

    async def get_all_active(self) -> List[Item]:
        """Get all active items ordered by created_at."""
        query = (
            select(Item)
            .where(Item.is_active == True)
            .order_by(desc(Item.created_at))
        )
        result = await self._execute_query(query)
        return list(result.scalars().all())

    async def get_with_filters(
        self,
        category: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> List[Item]:
        """Get items with dynamic filters."""
        query = select(Item)

        # Apply filters dynamically
        if category:
            query = query.where(Item.category == category)
        if status:
            query = query.where(Item.status == status)
        if search:
            query = query.where(Item.name.ilike(f"%{search}%"))

        # Apply ordering and pagination
        query = (
            query
            .order_by(desc(Item.created_at))
            .limit(limit)
            .offset(offset)
        )

        result = await self._execute_query(query)
        return list(result.scalars().all())

    async def count_with_filters(
        self,
        category: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
    ) -> int:
        """Count items matching filters."""
        query = select(func.count()).select_from(Item)

        if category:
            query = query.where(Item.category == category)
        if status:
            query = query.where(Item.status == status)
        if search:
            query = query.where(Item.name.ilike(f"%{search}%"))

        result = await self._execute_query(query)
        return result.scalar() or 0

    # =========================================================================
    # Create Methods
    # =========================================================================

    async def create_item(
        self,
        name: str,
        category_id: UUID,
        data: Optional[dict] = None,
        status: str = "active",
    ) -> Item:
        """Create a new item."""
        return await self.create(
            name=name,
            category_id=category_id,
            data=data or {},
            status=status,
        )

    async def bulk_create_items(
        self,
        items_data: List[dict],
    ) -> Tuple[List[Item], List[str]]:
        """
        Bulk create items with error handling.

        Returns:
            Tuple of (created items, error messages)
        """
        created = []
        errors = []

        for item_data in items_data:
            try:
                existing = await self.get_by_name(item_data.get("name"))
                if existing:
                    errors.append(f"Item '{item_data.get('name')}' already exists")
                    continue

                item = await self.create_item(**item_data)
                created.append(item)
            except Exception as e:
                errors.append(f"Error creating '{item_data.get('name')}': {str(e)}")

        return created, errors

    # =========================================================================
    # Update Methods
    # =========================================================================

    async def update_item(
        self,
        item_id: UUID,
        name: Optional[str] = None,
        status: Optional[str] = None,
        data: Optional[dict] = None,
    ) -> Optional[Item]:
        """Update an existing item."""
        query = select(Item).where(Item.id == item_id)
        result = await self._execute_query(query)
        item = result.scalar_one_or_none()

        if not item:
            return None

        if name is not None:
            item.name = name
        if status is not None:
            item.status = status
        if data is not None:
            item.data = data
            self.flag_modified(item, "data")  # Required for JSONB

        await self._flush()
        return item

    async def update_status(self, item_id: UUID, status: str) -> bool:
        """Update item status."""
        query = select(Item).where(Item.id == item_id)
        result = await self._execute_query(query)
        item = result.scalar_one_or_none()

        if not item:
            return False

        item.status = status
        await self._commit()
        return True

    # =========================================================================
    # Delete Methods
    # =========================================================================

    async def delete_item(self, item_id: UUID) -> bool:
        """Delete an item by ID."""
        query = select(Item).where(Item.id == item_id)
        result = await self._execute_query(query)
        item = result.scalar_one_or_none()

        if item:
            await self.session.delete(item)
            await self._flush()
            return True
        return False

    # =========================================================================
    # Aggregation Methods
    # =========================================================================

    async def get_count_by_status(self, status: str) -> int:
        """Get count of items by status."""
        query = (
            select(func.count())
            .select_from(Item)
            .where(Item.status == status)
        )
        result = await self._execute_query(query)
        return result.scalar() or 0

    async def get_filter_counts(
        self,
        column,
        base_filters: Optional[List] = None,
    ) -> List[Tuple[str, int]]:
        """Get counts grouped by column for filter UI."""
        query = (
            select(column, func.count().label("count"))
            .where(column.isnot(None))
        )

        if base_filters:
            query = query.where(and_(*base_filters))

        query = query.group_by(column).order_by(desc("count"))
        result = await self.session.execute(query)
        return result.all()


# =============================================================================
# Complex Query DAO (joins, aggregations)
# =============================================================================

class ItemDetailDAO:
    """DAO for complex queries with joins."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_with_category(
        self,
        item_id: UUID,
    ) -> Optional[Tuple[Item, Category]]:
        """Get item with its category (join)."""
        query = (
            select(Item, Category)
            .join(Category, Item.category_id == Category.id)
            .where(Item.id == item_id)
        )
        result = await self.session.execute(query)
        return result.first()

    async def get_items_with_stats(
        self,
        filters: Dict,
        limit: int,
        offset: int,
    ) -> List[Tuple]:
        """Get items with aggregated stats."""
        query = self._build_query(filters)
        query = query.limit(limit).offset(offset)
        result = await self.session.execute(query)
        return result.all()

    def _build_query(self, filters: Dict):
        """Build base query with filters."""
        query = (
            select(Item, Category.name.label("category_name"))
            .join(Category, Item.category_id == Category.id)
        )

        if filters.get("category"):
            query = query.where(Category.name == filters["category"])
        if filters.get("status"):
            query = query.where(Item.status == filters["status"])

        return query
```

### DAO Patterns Summary

| Pattern | Use Case | Example |
|---------|----------|---------|
| Extend BaseDAO | Standard CRUD | `class ItemDAO(BaseDAO)` |
| Custom init | Set db_model | `super().__init__(session, db_model=Item)` |
| Query methods | Read operations | `get_by_id`, `get_with_filters` |
| Create methods | Insert operations | `create_item`, `bulk_create_items` |
| Update methods | Modify operations | `update_item`, `update_status` |
| JSONB updates | Nested data | `self.flag_modified(item, "data")` |
| Complex DAO | Joins, aggregations | `ItemDetailDAO` (no BaseDAO) |

### DAO Best Practices

1. **Extend BaseDAO** for standard CRUD operations
2. **Use `_execute_query`** for all SELECT operations
3. **Use `flag_modified`** when updating JSONB fields
4. **Return `List[Model]`** from query methods (not Result objects)
5. **Use `list(result.scalars().all())`** to convert results
6. **Use `result.scalar_one_or_none()`** for single results
7. **Handle None gracefully** in update/delete methods
8. **Use `_flush()`** in transactions, `_commit()` for final
9. **Create separate DAO classes** for complex join queries

---

## Models Pattern (MANDATORY)

SQLAlchemy models define database tables and extend `Base` with `EpochTimestampMixin`.

### Model File Structure

```python
# =============================================================================
# module_name/models.py
# =============================================================================
import uuid6
from typing import Literal

from sqlalchemy import Column, String, ForeignKey, Float, Integer, Boolean, Index, text
from sqlalchemy.dialects.postgresql import UUID, JSONB

from utils.sqlalchemy import Base, EpochTimestampMixin


# =============================================================================
# Type Literals (for documentation and type hints)
# =============================================================================

ItemStatus = Literal["active", "inactive", "processing", "completed", "failed"]
ItemType = Literal["type_a", "type_b", "type_c"]


# =============================================================================
# Standard Model
# =============================================================================

class Item(Base, EpochTimestampMixin):
    """
    Model for storing items.

    Attributes:
        id: UUIDv7 primary key
        name: Item name (unique, indexed)
        category_id: Foreign key to categories
        status: Current status
        data: JSONB for flexible metadata
    """
    __tablename__ = "items"

    # Primary key - ALWAYS use uuid6.uuid7 or uuid.uuid4
    id = Column(UUID(as_uuid=True), primary_key=True, nullable=False, default=uuid6.uuid7)

    # String fields
    name = Column(String, nullable=False, unique=True, index=True)
    status = Column(String, nullable=False, default="active")
    description = Column(String, nullable=True)

    # Foreign keys
    category_id = Column(
        UUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Numeric fields
    score = Column(Float, nullable=True)
    priority = Column(Integer, nullable=False, default=0)

    # Boolean fields
    is_active = Column(Boolean, nullable=False, default=True)

    # JSONB for flexible data
    data = Column(JSONB, nullable=True)
    meta_data = Column(JSONB, nullable=True)

    def __repr__(self):
        return f"<Item(id={self.id}, name={self.name})>"


# =============================================================================
# Model with Custom Indexes
# =============================================================================

class ItemWithIndexes(Base, EpochTimestampMixin):
    """
    Model with advanced indexing strategies.
    """
    __tablename__ = "items_with_indexes"

    id = Column(UUID(as_uuid=True), primary_key=True, nullable=False, default=uuid6.uuid7)
    name = Column(String, nullable=False)
    category = Column(String, nullable=True, index=True)
    status = Column(String, nullable=True)

    # Table-level index definitions
    __table_args__ = (
        # Composite covering index for optimized queries
        Index(
            'ix_items_category_status_covering',
            'category', 'status', 'created_at',
            postgresql_include=['id', 'name']  # Include for index-only scans
        ),
        # GIN trigram index for text search (requires pg_trgm extension)
        Index(
            "ix_items_name_trgm",
            text("lower(name) gin_trgm_ops"),
            postgresql_using="gin",
        ),
    )

    def __repr__(self):
        return f"<ItemWithIndexes(id={self.id})>"


# =============================================================================
# Model with Different Primary Key
# =============================================================================

class ItemWithCustomPK(Base, EpochTimestampMixin):
    """
    Model using a named primary key instead of 'id'.

    Some tables use domain-specific primary keys like 'theme_id'.
    """
    __tablename__ = "items_custom_pk"

    # Custom primary key name
    item_key = Column(UUID(as_uuid=True), primary_key=True, nullable=False)

    name = Column(String, nullable=False)
    data = Column(JSONB, nullable=False, default=dict)

    def __repr__(self):
        return f"<ItemWithCustomPK(item_key={self.item_key})>"


# =============================================================================
# Junction/Association Table
# =============================================================================

class ItemTag(Base, EpochTimestampMixin):
    """
    Many-to-many junction table between items and tags.
    """
    __tablename__ = "item_tags"

    id = Column(UUID(as_uuid=True), primary_key=True, nullable=False, default=uuid6.uuid7)
    item_id = Column(
        UUID(as_uuid=True),
        ForeignKey("items.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    tag_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tags.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    __table_args__ = (
        # Unique constraint on the pair
        Index('ix_item_tags_unique', 'item_id', 'tag_id', unique=True),
    )
```

### EpochTimestampMixin Reference

```python
# =============================================================================
# utils/sqlalchemy.py - EpochTimestampMixin (DO NOT MODIFY)
# =============================================================================
import time
from sqlalchemy import Column, BigInteger
from sqlalchemy.orm import declarative_mixin, Mapped, declarative_base

@declarative_mixin
class EpochTimestampMixin:
    """
    Mixin to store timestamps as Unix epoch integers.

    MANDATORY for all models - no datetime objects in DB.
    """
    created_at: Mapped[int] = Column(
        BigInteger, default=lambda: int(time.time()), nullable=False
    )
    updated_at: Mapped[int] = Column(
        BigInteger,
        default=lambda: int(time.time()),
        onupdate=lambda: int(time.time()),
        nullable=False
    )

Base = declarative_base()
```

### Model Patterns Summary

| Pattern | Use Case | Example |
|---------|----------|---------|
| Standard model | Most tables | `class Item(Base, EpochTimestampMixin)` |
| UUID PK | All primary keys | `id = Column(UUID, default=uuid6.uuid7)` |
| JSONB | Flexible metadata | `data = Column(JSONB, nullable=True)` |
| Foreign key | Relationships | `ForeignKey("table.id", ondelete="CASCADE")` |
| Covering index | Query optimization | `postgresql_include=['col1', 'col2']` |
| GIN index | Text search | `postgresql_using="gin"` |
| Type literals | Documentation | `ItemStatus = Literal["active", ...]` |

### Model Best Practices

1. **Always extend** `Base` and `EpochTimestampMixin`
2. **Use `uuid6.uuid7`** for primary keys (NOT `uuid.uuid4`)
3. **Use epoch integers** for timestamps (NOT datetime)
4. **Use JSONB** for flexible/nested data
5. **Add indexes** on frequently queried columns
6. **Use `ondelete="CASCADE"`** on foreign keys
7. **Define `__repr__`** for debugging
8. **Use Type Literals** for documenting allowed values
9. **Use `__table_args__`** for composite indexes

---

## Schemas Pattern (MANDATORY)

Pydantic schemas define request/response models for API validation.

### Schema File Structure

```python
# =============================================================================
# module_name/schemas.py
# =============================================================================
from enum import Enum
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field, ConfigDict


# =============================================================================
# Enums (for type-safe options)
# =============================================================================

class StatusEnum(str, Enum):
    """Item status options."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class SortByEnum(str, Enum):
    """Sort field options."""
    CREATED_AT = "created_at"
    NAME = "name"
    SCORE = "score"


class SortOrderEnum(str, Enum):
    """Sort order options."""
    ASC = "asc"
    DESC = "desc"


# =============================================================================
# Request Schemas
# =============================================================================

class CreateItemRequest(BaseModel):
    """Request schema for creating an item."""
    name: str = Field(description="Item name")
    category: str = Field(description="Category name")
    description: Optional[str] = Field(default=None, description="Optional description")
    data: Optional[Dict[str, Any]] = Field(default=None, description="Additional data")


class UpdateItemRequest(BaseModel):
    """Request schema for updating an item."""
    name: Optional[str] = Field(default=None, description="Updated name")
    status: Optional[StatusEnum] = Field(default=None, description="Updated status")
    data: Optional[Dict[str, Any]] = Field(default=None, description="Updated data")


class WorkflowRequest(BaseModel):
    """Request schema for triggering a workflow."""
    item_ids: List[str] = Field(description="List of item IDs to process")
    options: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Workflow options"
    )
    batch_size: int = Field(
        default=10,
        ge=1,
        le=100,
        description="Items per batch"
    )


class BulkCreateRequest(BaseModel):
    """Request schema for bulk item creation."""
    items: List[CreateItemRequest] = Field(description="List of items to create")


# =============================================================================
# Query Parameter Schemas
# =============================================================================

class ItemQueryParams(BaseModel):
    """Query parameters for listing items."""
    category: Optional[str] = Field(
        default=None,
        description="Filter by category"
    )
    status: Optional[StatusEnum] = Field(
        default=None,
        description="Filter by status"
    )
    search: Optional[str] = Field(
        default=None,
        description="Search by name"
    )
    sort_by: Optional[SortByEnum] = Field(
        default=SortByEnum.CREATED_AT,
        description="Sort field"
    )
    sort_order: Optional[SortOrderEnum] = Field(
        default=SortOrderEnum.DESC,
        description="Sort order"
    )
    limit: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Max results (1-100)"
    )
    offset: int = Field(
        default=0,
        ge=0,
        description="Pagination offset"
    )


# =============================================================================
# Response Data Schemas
# =============================================================================

class ItemData(BaseModel):
    """Single item in response."""
    id: str = Field(description="Item ID")
    name: str = Field(description="Item name")
    category: Optional[str] = Field(default=None, description="Category")
    status: str = Field(description="Status")
    score: Optional[float] = Field(default=None, description="Score")
    data: Optional[Dict[str, Any]] = Field(default=None, description="Additional data")
    created_at: int = Field(description="Creation timestamp (epoch)")

    # Enable ORM mode for SQLAlchemy compatibility
    model_config = ConfigDict(from_attributes=True)


class ItemDetailData(BaseModel):
    """Detailed item data."""
    item: ItemData = Field(description="Basic item info")
    metrics: Optional[Dict[str, Any]] = Field(default=None, description="Metrics")
    related_items: Optional[List[ItemData]] = Field(default=None, description="Related")


class PaginationInfo(BaseModel):
    """Pagination metadata."""
    total: int = Field(description="Total matching items")
    limit: int = Field(description="Items per page")
    offset: int = Field(description="Current offset")
    has_more: bool = Field(description="More items available")


class ItemListData(BaseModel):
    """List response data."""
    items: List[ItemData] = Field(description="List of items")
    pagination: PaginationInfo = Field(description="Pagination info")


# =============================================================================
# Wrapper Response Schemas (standard API response format)
# =============================================================================

class ItemResponse(BaseModel):
    """Standard response for single item."""
    success: bool = Field(description="Request success status")
    data: ItemData = Field(description="Item data")
    message: str = Field(description="Status message")


class ItemListResponse(BaseModel):
    """Standard response for item list."""
    success: bool = Field(description="Request success status")
    data: ItemListData = Field(description="List data with pagination")
    message: str = Field(description="Status message")


class ItemDetailResponse(BaseModel):
    """Standard response for item detail."""
    success: bool = Field(description="Request success status")
    data: ItemDetailData = Field(description="Detailed item data")
    message: str = Field(description="Status message")


class BulkCreateResponse(BaseModel):
    """Response for bulk creation."""
    success: bool = Field(description="Overall success")
    message: str = Field(description="Status message")
    created_items: List[ItemData] = Field(default=[], description="Created items")
    errors: List[str] = Field(default=[], description="Error messages")


class WorkflowStatusResponse(BaseModel):
    """Response for workflow trigger."""
    workflow_id: str = Field(description="Workflow ID")
    status: str = Field(description="Workflow status")
    message: str = Field(description="Status message")


# =============================================================================
# Filter Options Schema (for UI)
# =============================================================================

class FilterOption(BaseModel):
    """Single filter option with count."""
    value: str = Field(description="Filter value")
    label: str = Field(description="Display label")
    count: int = Field(description="Matching item count")


class FiltersData(BaseModel):
    """Available filter options."""
    categories: List[FilterOption] = Field(default=[], description="Category options")
    statuses: List[FilterOption] = Field(default=[], description="Status options")


class FiltersResponse(BaseModel):
    """Response for filter options."""
    success: bool = Field(description="Request success")
    data: FiltersData = Field(description="Filter options")
    message: str = Field(description="Status message")


# =============================================================================
# Flexible Input Schema (allows extra fields)
# =============================================================================

class FlexibleInputSchema(BaseModel):
    """
    Schema that accepts additional fields beyond defined ones.
    Extra fields are captured in meta_data.
    """
    model_config = ConfigDict(extra="allow")

    name: str
    category: str
    # Additional fields from request will be available via model_dump()
```

### Schema Patterns Summary

| Pattern | Use Case | Example |
|---------|----------|---------|
| Enums | Type-safe options | `class StatusEnum(str, Enum)` |
| Request schema | POST/PUT body | `CreateItemRequest` |
| Query params | GET filters | `ItemQueryParams` with `Field(ge=1, le=100)` |
| Data schema | Response payload | `ItemData` with `from_attributes=True` |
| Wrapper response | API format | `ItemResponse(success, data, message)` |
| Pagination | List responses | `PaginationInfo` |
| Flexible input | Dynamic fields | `ConfigDict(extra="allow")` |

### Schema Best Practices

1. **Use Field()** for descriptions and validation
2. **Use Enums** for constrained string values
3. **Use `from_attributes=True`** for ORM compatibility
4. **Wrap data** in standard response format (`success`, `data`, `message`)
5. **Include pagination** for all list endpoints
6. **Use Optional** with `default=None` for optional fields
7. **Add validation** with `ge`, `le`, `min_length`, `max_length`
8. **Separate request/response** schemas (don't reuse)
9. **Use nested schemas** for complex structures

---

## Application Bootstrap Pattern (MANDATORY)

The application follows a structured bootstrap pattern with clear separation between entrypoint, application factory, and routing.

### Entrypoint Pattern (`entrypoint.py`)

The entrypoint is the main entry point that handles both server and Temporal worker modes.

```python
# =============================================================================
# entrypoint.py
# =============================================================================
import sys

# CRITICAL: Import all Temporal worker modules at startup
# This registers workers with the worker registry
# noqa: F401 suppresses "imported but unused" warnings
import brand_identity.temporal.workers  # noqa: F401
import deck_generation.temporal.workers  # noqa: F401
import canonical_attribute.temporal.workers  # noqa: F401
import trend_signals.temporal.workers  # noqa: F401
import file_upload.temporal.workers  # noqa: F401

from config.settings import loaded_config
from utils.temporal.worker_registry import list_worker_names

# =============================================================================
# Server Mode
# =============================================================================
if loaded_config.mode == "server":
    from app.server import main as start_server

    if __name__ == "__main__":
        start_server()

# =============================================================================
# Temporal Worker Mode
# =============================================================================
elif loaded_config.mode in list_worker_names():
    try:
        import asyncio
        from utils.temporal.health import run_worker

        print("Starting Temporal Worker")
        asyncio.run(run_worker(loaded_config.mode))
    except Exception as e:
        print(f"ENTRYPOINT: Error message: {e}", file=sys.stderr, flush=True)
        print("ENTRYPOINT: Full traceback:", file=sys.stderr, flush=True)

# =============================================================================
# Unknown Mode
# =============================================================================
else:
    print(f"ENTRYPOINT: Unknown mode '{loaded_config.mode}'", file=sys.stderr, flush=True)
```

### Entrypoint Best Practices

1. **Import all worker modules** at the top with `# noqa: F401`
2. **Use `loaded_config.mode`** to determine server vs worker
3. **Check `list_worker_names()`** for valid worker modes
4. **Handle errors gracefully** with stderr output
5. **Never import server code** in worker mode (conditional import)

---

### Application Factory Pattern (`application.py`)

The application factory creates and configures the FastAPI app with lifespan, middleware, and routers.

```python
# =============================================================================
# app/application.py
# =============================================================================
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.router import api_router
from utils.custom_middleware import SecurityHeadersMiddleware
from utils.load_config import run_on_startup, run_on_exit


# =============================================================================
# Lifespan Context Manager
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.

    - run_on_startup: Initialize logging, DB connections, observability
    - run_on_exit: Cleanup resources, close connections
    """
    await run_on_startup()
    yield
    await run_on_exit()


# =============================================================================
# Application Factory
# =============================================================================

def get_app() -> FastAPI:
    """
    Create and configure FastAPI application.

    This is the main constructor called by uvicorn.

    Returns:
        Configured FastAPI application
    """
    app = FastAPI(
        debug=True,
        title="night_eye",
        docs_url="/api-reference",
        openapi_url="/openapi.json",
        lifespan=lifespan,
        root_path="/"
    )

    # =========================================================================
    # Middleware (order matters - first added = last executed)
    # =========================================================================

    # CORS - Configure allowed origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[],  # Configure per environment
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Session middleware
    app.add_middleware(
        SessionMiddleware,
        secret_key="your-secret-key"  # Use env var in production
    )

    # Custom security headers
    app.add_middleware(SecurityHeadersMiddleware)

    # =========================================================================
    # Routers
    # =========================================================================

    app.include_router(api_router)

    return app
```

### Application Factory Best Practices

1. **Use `@asynccontextmanager`** for lifespan management
2. **Initialize observability** in `run_on_startup` (logging, Sentry, Prometheus)
3. **Add middleware in correct order** (first added = last executed)
4. **Use factory pattern** (`get_app`) for testability
5. **Configure CORS** appropriately per environment
6. **Never hardcode secrets** - use environment variables

---

### Router Pattern (`app/router.py`)

The main router aggregates all module routers and defines health check endpoints.

```python
# =============================================================================
# app/router.py
# =============================================================================
from fastapi.routing import APIRouter
from fastapi.responses import JSONResponse

from app.routing import CustomRequestRoute
from config.settings import loaded_config

# =============================================================================
# Module Router Imports
# =============================================================================
from brand_identity.routes import router as brand_identity_router, router_v2 as brand_identity_router_v2
from trend_signals.routes import router as trend_signals_router
from canonical_attribute.routes import router as canonical_attribute_router
from file_upload.routes import router as file_upload_router
from deck_generation.routes import router as deck_generation_router
from design_generation.routes import router as design_generation_router


# =============================================================================
# Health Check Endpoints
# =============================================================================

async def healthz():
    """
    Liveness probe - returns 200 if process is alive.

    Used by Kubernetes for liveness checks.
    """
    return JSONResponse(status_code=200, content={"success": True})


async def readyz():
    """
    Readiness probe - returns 200 only if dependencies are ready.

    Should check:
    - Database connectivity
    - Redis connectivity (if used)
    - Other critical dependencies

    Used by Kubernetes for readiness checks.
    """
    # TODO: Add actual dependency checks
    # try:
    #     async with get_connection_handler_for_app() as conn:
    #         await conn.session.execute(text("SELECT 1"))
    #     return JSONResponse(status_code=200, content={"success": True})
    # except Exception:
    #     return JSONResponse(status_code=503, content={"success": False})
    return JSONResponse(status_code=200, content={"success": True})


# =============================================================================
# Main API Router
# =============================================================================

api_router = APIRouter()


# =============================================================================
# Versioned API Routes (v1.0)
# =============================================================================

api_router_v1 = APIRouter(
    prefix='/v1.0',
    route_class=CustomRequestRoute  # Custom route class for request tracking
)

# Conditional router inclusion based on server type
if loaded_config.server_type == "public":
    # Public-facing routes
    api_router_v1.include_router(brand_identity_router)
    api_router_v1.include_router(brand_identity_router_v2)
    api_router_v1.include_router(trend_signals_router)
    api_router_v1.include_router(canonical_attribute_router)
    api_router_v1.include_router(file_upload_router)
    api_router_v1.include_router(deck_generation_router)
    api_router_v1.include_router(design_generation_router)
else:
    # Internal/private routes
    pass


# =============================================================================
# Health Check Routes (no prefix, not in OpenAPI schema)
# =============================================================================

api_router_healthz = APIRouter()
api_router_healthz.add_api_route(
    "/_healthz",
    methods=['GET'],
    endpoint=healthz,
    include_in_schema=False  # Hide from OpenAPI docs
)
api_router_healthz.add_api_route(
    "/_readyz",
    methods=['GET'],
    endpoint=readyz,
    include_in_schema=False
)


# =============================================================================
# Assemble All Routers
# =============================================================================

api_router.include_router(api_router_healthz)  # Health checks at root
api_router.include_router(api_router_v1)       # Versioned API at /v1.0
```

### Router Best Practices

1. **Use versioned prefixes** (`/v1.0`, `/v2.0`) for API stability
2. **Health checks at root** (`/_healthz`, `/_readyz`) without version prefix
3. **Hide health checks** from OpenAPI schema (`include_in_schema=False`)
4. **Use CustomRequestRoute** for request tracking/logging
5. **Conditional routing** based on `server_type` for multi-purpose deployments
6. **Import module routers** at the top for clear dependencies

---

### Server Startup Pattern (`app/server.py` or `app/main.py`)

The server module configures and starts uvicorn.

```python
# =============================================================================
# app/server.py (or app/main.py)
# =============================================================================
import uvicorn
from config.settings import loaded_config


def main() -> None:
    """
    Start the uvicorn server.

    Configuration is loaded from environment variables via loaded_config.
    """
    uvicorn.run(
        "app.application:get_app",  # Import path to factory function
        workers=loaded_config.workers_count,
        host=loaded_config.host,
        port=loaded_config.port,
        reload=loaded_config.debug,
        factory=True,  # REQUIRED when using factory pattern
    )


if __name__ == "__main__":
    main()
```

### Server Startup Best Practices

1. **Use factory=True** when app is created by a function
2. **Configure via environment** - never hardcode host/port
3. **Enable reload** only in debug mode
4. **Use multiple workers** in production for concurrency
5. **Import path format**: `"module.submodule:function_name"`

---

### Bootstrap Flow Summary

```
entrypoint.py
    │
    ├── mode == "server"
    │   └── app/server.py (main)
    │       └── uvicorn.run("app.application:get_app", factory=True)
    │           └── app/application.py (get_app)
    │               ├── lifespan → run_on_startup()
    │               ├── add_middleware(...)
    │               └── include_router(api_router)
    │                   └── app/router.py
    │                       ├── /_healthz, /_readyz
    │                       └── /v1.0/module-name/...
    │
    └── mode in list_worker_names()
        └── utils/temporal/health.py (run_worker)
            └── Temporal worker starts
```

### Adding a New Module to Bootstrap

1. **Create module routes** in `module_name/routes.py`
2. **Import router** in `app/router.py`:
   ```python
   from module_name.routes import router as module_name_router
   ```
3. **Include router** in versioned API:
   ```python
   api_router_v1.include_router(module_name_router)
   ```
4. **If module has Temporal workers**, import in `entrypoint.py`:
   ```python
   import module_name.temporal.workers  # noqa: F401
   ```

---

## Mapping GOAT Template → NightEye Repo

Claude MUST MAP, not restructure the repo blindly:

- GOAT `core/*` → existing app/utils/middleware/application setup
- GOAT `db/*` → existing SQLAlchemy + Alembic locations
- GOAT `agents/*` → `agent_workflows/` or module-specific agent logic
- GOAT observability → shared utils, not duplicated per module

---

## Temporal Rules
- Long-running tasks MUST use Temporal
- All activities MUST define:
  - task_queue
  - start_to_close_timeout
  - retry policy
- Workers MUST be registered via worker registry
- Workers MUST be importable by `entrypoint.py`

---

## Temporal Infrastructure Patterns (MANDATORY)

This section documents the shared Temporal infrastructure used across all modules.

### Worker Registry Pattern (`utils/temporal/worker_registry.py`)

The worker registry provides a centralized way to register and discover Temporal workers.

```python
# =============================================================================
# utils/temporal/worker_registry.py
# =============================================================================
from typing import Dict, Callable, Any
import sys


class WorkerRegistry:
    """
    Global registry for Temporal workers.

    Maintains a dictionary of registered workers and provides
    methods to register and retrieve workers.
    """

    def __init__(self):
        self._workers: Dict[str, Any] = {}

    def register(self, name: str, worker_func: Callable) -> None:
        """
        Register a worker function with the given name.

        Args:
            name: The name to register the worker under (e.g., "trend_analyzer_worker")
            worker_func: The async worker function to register
        """
        if name in self._workers:
            print(f"WARNING: Worker '{name}' is already registered. Overwriting.",
                  file=sys.stderr, flush=True)

        self._workers[name] = worker_func

    def get(self, name: str):
        """Get a registered worker by name."""
        return self._workers.get(name)

    def get_all(self) -> Dict[str, Any]:
        """Get all registered workers."""
        return self._workers.copy()

    def list_workers(self) -> list[str]:
        """Get a list of all registered worker names."""
        return list(self._workers.keys())


# Global registry instance
_global_registry = WorkerRegistry()


# =============================================================================
# Decorator for Worker Registration
# =============================================================================

def register_worker(name: str):
    """
    Decorator to register a worker function in the global registry.

    Usage:
        @register_worker("my_worker")
        async def my_worker():
            # Worker implementation
            pass

    Args:
        name: The name to register the worker under

    Returns:
        Decorator function
    """
    def decorator(func: Callable):
        _global_registry.register(name, func)
        return func
    return decorator


# =============================================================================
# Registry Access Functions
# =============================================================================

def get_worker(name: str) -> Callable | None:
    """Get a registered worker by name."""
    return _global_registry.get(name)


def get_all_workers() -> Dict[str, Callable]:
    """Get all registered workers."""
    return _global_registry.get_all()


def list_worker_names() -> list[str]:
    """Get a list of all registered worker names."""
    return _global_registry.list_workers()
```

---

### Worker Health Check Pattern (`utils/temporal/health.py`)

Health checks ensure Kubernetes can monitor worker pods.

```python
# =============================================================================
# utils/temporal/health.py
# =============================================================================
"""
Temporal Health Check.

Required by K8s to ensure worker pods don't die.
Writes to files that K8s liveness/readiness probes check.
"""
import asyncio
import logging

import aiofiles

# CRITICAL: Import worker modules to trigger registration
import brand_identity.temporal.workers  # noqa: F401
import trend_signals.temporal.workers  # noqa: F401
import canonical_attribute.temporal.workers  # noqa: F401
# Add more worker imports as needed

from utils.load_config import init_connections
from utils.temporal.constants import (
    HEALTH_CHECK_CONSUMER_TIME,
    HEALTH_CHECK_FILENAME,
    HEALTH_CHECK_LOG_INFO_MESSAGE,
    READY_CHECK_CONSUMER_TIME,
    READY_CHECK_FILENAME,
    READY_CHECK_LOG_INFO_MESSAGE
)
from utils.temporal.worker_registry import get_all_workers

logger = logging.getLogger(__name__)


async def _healthz():
    """
    Perform health check on consumer every N seconds.

    Writes to a file that K8s liveness probe checks.
    """
    while True:
        async with aiofiles.open(HEALTH_CHECK_FILENAME, 'w') as out:
            await out.write(' ')
            await out.flush()
            logger.debug(HEALTH_CHECK_LOG_INFO_MESSAGE)
        await asyncio.sleep(HEALTH_CHECK_CONSUMER_TIME)


async def _readyz():
    """
    Perform ready check on consumer every N seconds.

    Writes to a file that K8s readiness probe checks.
    """
    while True:
        async with aiofiles.open(READY_CHECK_FILENAME, 'w') as out:
            await out.write(' ')
            await out.flush()
            logger.debug(READY_CHECK_LOG_INFO_MESSAGE)
        await asyncio.sleep(READY_CHECK_CONSUMER_TIME)


async def run_worker(worker_name: str):
    """
    Run the Temporal worker for scheduled tasks.

    Args:
        worker_name: Name of the registered worker to run

    This function:
    1. Initializes database/service connections
    2. Looks up the worker by name from registry
    3. Starts the worker as a background task
    4. Starts health check tasks
    5. Awaits all tasks (runs forever)
    """
    # Initialize connections (DB, Redis, etc.)
    await init_connections()

    # Get all registered workers
    workers = get_all_workers()

    # Find and start the requested worker
    worker = workers.get(worker_name)
    if worker:
        asyncio.create_task(worker())
    else:
        print(f"Worker with name: {worker_name} not registered!")
        return

    # Start health check background tasks
    asyncio.create_task(_healthz())
    asyncio.create_task(_readyz())

    # Wait for all tasks (run forever)
    all_tasks = asyncio.all_tasks()
    executed_tasks = asyncio.gather(*all_tasks, return_exceptions=True)
    results = await executed_tasks

    # Log any exceptions
    for result in results:
        if isinstance(result, Exception):
            print(f"Exception in a task: {result}")
```

---

### Temporal Client Pattern (`utils/temporal/client.py`)

A generalized Temporal client for managing workflows.

```python
# =============================================================================
# utils/temporal/client.py
# =============================================================================
import asyncio
import logging
import uuid
from datetime import timedelta
from typing import Dict, Any, Optional, Callable, List

from temporalio.client import Client, WorkflowHandle
from temporalio.common import RetryPolicy
from temporalio.exceptions import WorkflowAlreadyStartedError

from config.logging import logger
from config.settings import loaded_config


class TemporalClient:
    """
    A generalized Temporal client for managing workflows.

    Provides a comprehensive interface for interacting with Temporal workflows,
    including starting, querying, signaling, and managing workflow lifecycles.
    """

    def __init__(
        self,
        host: Optional[str] = None,
        namespace: str = "default",
        logger_instance: Optional[logging.Logger] = None,
    ):
        """
        Initialize the Temporal client.

        Args:
            host: Temporal server host (defaults to config)
            namespace: Temporal namespace (defaults to "default")
            logger_instance: Custom logger (optional)
        """
        self._client = None
        self._host = host or loaded_config.temporal_host
        self._namespace = namespace
        self._logger = logger_instance or logger

    async def get_client(self) -> Client:
        """Get or create Temporal client connection."""
        if not self._client:
            self._client = await Client.connect(
                target_host=self._host,
                namespace=self._namespace
            )
            self._logger.info(
                f"Connected to Temporal at {self._host} in namespace {self._namespace}"
            )
        return self._client

    # =========================================================================
    # Workflow Execution
    # =========================================================================

    async def start_workflow(
        self,
        workflow_class: Any,
        workflow_method: Callable,
        args: List[Any] = None,
        workflow_id: Optional[str] = None,
        task_queue: str = "default",
        execution_timeout: Optional[timedelta] = None,
        run_timeout: Optional[timedelta] = None,
        task_timeout: Optional[timedelta] = None,
        retry_policy: Optional[RetryPolicy] = None,
        memo: Optional[Dict[str, Any]] = None,
        search_attributes: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Start a new workflow execution.

        Args:
            workflow_class: The workflow class to execute
            workflow_method: The workflow method (usually workflow_class.run)
            args: Arguments to pass to the workflow
            workflow_id: Unique identifier (auto-generated if None)
            task_queue: Task queue name
            execution_timeout: Max time for entire workflow
            run_timeout: Max time for single run
            task_timeout: Max time for tasks
            retry_policy: Retry policy
            memo: Memo data
            search_attributes: Search attributes

        Returns:
            str: The workflow execution ID
        """
        client = await self.get_client()
        args = args or []

        if not workflow_id:
            workflow_id = f"{workflow_class.__name__.lower()}-{uuid.uuid4()}"

        try:
            handle = await client.start_workflow(
                workflow_method,
                *args,
                id=workflow_id,
                task_queue=task_queue,
                execution_timeout=execution_timeout,
                run_timeout=run_timeout,
                task_timeout=task_timeout,
                retry_policy=retry_policy,
                memo=memo,
                search_attributes=search_attributes,
            )
            return handle.id

        except WorkflowAlreadyStartedError:
            raise
        except Exception as e:
            raise

    async def get_workflow_handle(
        self,
        workflow_id: str,
        run_id: Optional[str] = None
    ) -> WorkflowHandle:
        """Get a handle to an existing workflow."""
        client = await self.get_client()
        return client.get_workflow_handle(workflow_id, run_id=run_id)

    # =========================================================================
    # Workflow Status & Queries
    # =========================================================================

    async def get_workflow_status(
        self,
        workflow_id: str,
        run_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get the status of a workflow."""
        handle = await self.get_workflow_handle(workflow_id, run_id)
        description = await handle.describe()

        return {
            "workflow_id": workflow_id,
            "run_id": description.run_id,
            "status": description.status.name,
            "start_time": description.start_time,
            "execution_time": description.execution_time,
            "close_time": description.close_time,
            "task_queue": description.task_queue,
            "workflow_type": description.workflow_type,
        }

    async def query_workflow(
        self,
        workflow_id: str,
        query_name: str,
        args: List[Any] = None,
        run_id: Optional[str] = None,
    ) -> Any:
        """Query a workflow for information."""
        args = args or []
        handle = await self.get_workflow_handle(workflow_id, run_id)
        return await handle.query(query_name, *args)

    # =========================================================================
    # Workflow Signals & Control
    # =========================================================================

    async def signal_workflow(
        self,
        workflow_id: str,
        signal_name: str,
        args: List[Any] = None,
        run_id: Optional[str] = None,
    ) -> None:
        """Send a signal to a running workflow."""
        args = args or []
        handle = await self.get_workflow_handle(workflow_id, run_id)
        await handle.signal(signal_name, *args)

    async def cancel_workflow(
        self,
        workflow_id: str,
        run_id: Optional[str] = None
    ) -> None:
        """Cancel a running workflow."""
        handle = await self.get_workflow_handle(workflow_id, run_id)
        await handle.cancel()

    async def terminate_workflow(
        self,
        workflow_id: str,
        reason: Optional[str] = None,
        run_id: Optional[str] = None,
    ) -> None:
        """Terminate a workflow immediately."""
        handle = await self.get_workflow_handle(workflow_id, run_id)
        await handle.terminate(reason=reason)

    # =========================================================================
    # Workflow Results
    # =========================================================================

    async def wait_for_workflow_result(
        self,
        workflow_id: str,
        timeout: Optional[timedelta] = None,
        run_id: Optional[str] = None,
    ) -> Any:
        """Wait for a workflow to complete and return its result."""
        handle = await self.get_workflow_handle(workflow_id, run_id)

        if timeout:
            result = await asyncio.wait_for(
                handle.result(),
                timeout=timeout.total_seconds()
            )
        else:
            result = await handle.result()

        return result

    async def list_workflows(
        self,
        query: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """List workflows based on query criteria."""
        client = await self.get_client()
        workflows = []

        async for workflow in client.list_workflows(query or "", page_size=limit):
            workflows.append({
                "workflow_id": workflow.id,
                "run_id": workflow.run_id,
                "workflow_type": workflow.workflow_type,
                "status": workflow.status.name,
                "start_time": workflow.start_time,
                "execution_time": workflow.execution_time,
                "close_time": workflow.close_time,
                "task_queue": workflow.task_queue,
            })

            if len(workflows) >= limit:
                break

        return workflows

    async def close(self) -> None:
        """Close the Temporal client connection."""
        if self._client:
            await self._client.close()
            self._client = None
```

---

### Module-Level Worker Pattern (`module_name/temporal/workers.py`)

Each module defines its workers in a `temporal/workers.py` file.

```python
# =============================================================================
# module_name/temporal/workers.py
# =============================================================================
"""
Temporal workers for module_name.

This file MUST be imported in entrypoint.py to register workers.
"""
from datetime import timedelta
from typing import List

from temporalio.worker import Worker

from config.settings import loaded_config
from utils.temporal.client import TemporalClient
from utils.temporal.worker_registry import register_worker

from module_name.temporal.workflows import (
    MyWorkflow,
    AnotherWorkflow,
)
from module_name.temporal.activities import (
    my_activity,
    another_activity,
)
from module_name.temporal.constants import (
    TASK_QUEUE_NAME,
)


# =============================================================================
# Worker Registration
# =============================================================================

@register_worker("module_name_worker")
async def run_module_worker():
    """
    Run the Temporal worker for module_name.

    This worker handles:
    - MyWorkflow: Description of what it does
    - AnotherWorkflow: Description of what it does
    """
    client = TemporalClient()
    temporal_client = await client.get_client()

    worker = Worker(
        temporal_client,
        task_queue=TASK_QUEUE_NAME,
        workflows=[
            MyWorkflow,
            AnotherWorkflow,
        ],
        activities=[
            my_activity,
            another_activity,
        ],
    )

    print(f"Starting worker for task queue: {TASK_QUEUE_NAME}")
    await worker.run()


# =============================================================================
# Multiple Workers (if needed)
# =============================================================================

@register_worker("module_name_image_worker")
async def run_image_worker():
    """
    Separate worker for image processing tasks.

    Use separate workers for:
    - Different resource requirements
    - Different scaling needs
    - Isolation of failure domains
    """
    client = TemporalClient()
    temporal_client = await client.get_client()

    worker = Worker(
        temporal_client,
        task_queue=f"{TASK_QUEUE_NAME}_images",
        workflows=[ImageWorkflow],
        activities=[process_image_activity],
    )

    await worker.run()
```

---

### Module-Level Temporal Client (`module_name/temporal/temporal_client.py`)

Each module has a client wrapper for starting its workflows.

```python
# =============================================================================
# module_name/temporal/temporal_client.py
# =============================================================================
"""
Temporal client wrapper for module_name workflows.
"""
import uuid
from datetime import timedelta
from typing import Dict, Any, Optional

from temporalio.common import RetryPolicy

from utils.temporal.client import TemporalClient
from module_name.temporal.workflows import MyWorkflow
from module_name.temporal.constants import TASK_QUEUE_NAME


class ModuleTemporalClient:
    """
    Client for starting module_name workflows.

    Provides typed methods for each workflow type.
    """

    def __init__(self):
        self._client = TemporalClient()

    async def start_my_workflow(
        self,
        params: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> str:
        """
        Start MyWorkflow.

        Args:
            params: Workflow input parameters
            workflow_id: Custom workflow ID (optional)

        Returns:
            Workflow execution ID
        """
        if not workflow_id:
            workflow_id = f"my-workflow-{uuid.uuid4()}"

        return await self._client.start_workflow(
            workflow_class=MyWorkflow,
            workflow_method=MyWorkflow.run,
            args=[params],
            workflow_id=workflow_id,
            task_queue=TASK_QUEUE_NAME,
            execution_timeout=timedelta(hours=24),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=10),
                maximum_interval=timedelta(minutes=10),
                maximum_attempts=3,
            ),
        )

    async def get_workflow_status(self, workflow_id: str) -> Dict[str, Any]:
        """Get status of a workflow."""
        return await self._client.get_workflow_status(workflow_id)

    async def cancel_workflow(self, workflow_id: str) -> None:
        """Cancel a running workflow."""
        await self._client.cancel_workflow(workflow_id)
```

---

### Temporal Constants (`module_name/temporal/constants.py`)

```python
# =============================================================================
# module_name/temporal/constants.py
# =============================================================================
"""
Temporal constants for module_name.
"""

# Task queue names
TASK_QUEUE_NAME = "module_name_task_queue"
IMAGE_TASK_QUEUE = "module_name_image_queue"

# Timeouts
DEFAULT_ACTIVITY_TIMEOUT_SECONDS = 300  # 5 minutes
LONG_ACTIVITY_TIMEOUT_SECONDS = 1800    # 30 minutes

# Retry settings
MAX_RETRY_ATTEMPTS = 3
INITIAL_RETRY_INTERVAL_SECONDS = 10
MAX_RETRY_INTERVAL_SECONDS = 300
```

---

### Temporal Module Structure Summary

```
module_name/
└── temporal/
    ├── __init__.py
    ├── constants.py          # Task queues, timeouts, retry settings
    ├── temporal_client.py    # Module-specific client wrapper
    ├── workflows.py          # Workflow definitions
    ├── workers.py            # Worker registration (@register_worker)
    └── activities/
        ├── __init__.py
        └── processing.py     # Activity implementations
```

### Adding a New Temporal Worker

1. **Create module temporal structure**:
   ```
   module_name/temporal/
   ├── constants.py
   ├── temporal_client.py
   ├── workflows.py
   ├── workers.py
   └── activities/
   ```

2. **Register worker** in `workers.py`:
   ```python
   from utils.temporal.worker_registry import register_worker

   @register_worker("module_name_worker")
   async def run_worker():
       # Worker implementation
   ```

3. **Import in entrypoint.py**:
   ```python
   import module_name.temporal.workers  # noqa: F401
   ```

4. **Import in health.py**:
   ```python
   import module_name.temporal.workers  # noqa: F401
   ```

5. **Run worker**:
   ```bash
   MODE=module_name_worker python entrypoint.py
   ```

### Temporal Best Practices

1. **Use `@register_worker` decorator** for worker registration
2. **Import worker modules** in both `entrypoint.py` and `health.py`
3. **Define constants** in `constants.py` for task queues and timeouts
4. **Use typed client wrappers** per module (`ModuleTemporalClient`)
5. **Set appropriate timeouts** for activities and workflows
6. **Configure retry policies** for resilience
7. **Use separate task queues** for different workload types
8. **Health checks** via file-based probes for K8s

---

## MCP (Claude AI Tools) Rules
- MCP tools MUST return `MCPResponse(...).model_dump()`
- MCP tools may call services but must not bypass business logic
- Errors must be caught and returned in MCPResponse format

---

## Acceptance Criteria (Claude MUST Verify)

Before finishing work, Claude MUST ensure:

- `alembic upgrade head` succeeds
- FastAPI server starts without errors
- `GET /_healthz` returns 200
- `GET /_readyz` fails if DB is unavailable
- `GET /metrics` exposes request latency histogram
- Sentry captures a test exception when enabled
- Token usage is persisted for at least one agent run
- Prometheus counters reflect token usage
- No sync DB access exists in request paths

---

## Forbidden Behavior

Claude MUST NOT:
- Use `uuid.uuid4()` for primary keys
- Use `datetime` objects in DB models
- Log secrets or raw prompts
- Add high-cardinality Prometheus labels
- Perform DB queries in views
- Introduce import-time side effects
- Skip observability wiring
- **Use `@router` decorators** - always use `router.add_api_route()` in `routes.py`
- **Modify `requirements.txt` directly** - always edit `requirements.in` and compile

### Session Management Forbidden Behaviors

Claude MUST NOT:
- **Hold a DB session across async external calls** (LLM, HTTP, message queues)
- **Store SQLAlchemy ORM objects for use outside their session scope** - store IDs instead
- **Use session factory directly** - always use `get_connection_handler_for_app`
- **Create sessions at context manager entry and use them throughout** - create short-lived sessions per operation
- **Pass session objects between methods in long-running trackers** - pass IDs and create new sessions
- **Forget to commit** - always call `await connection_handler.session_commit()` explicitly

#### Quick Reference: Correct Session Pattern

```python
# At the top of files that need DB access:
from utils.connection_handler import get_connection_handler_for_app

# For each discrete DB operation:
async def do_db_operation(record_id: UUID, data: dict) -> None:
    async with get_connection_handler_for_app() as connection_handler:
        dao = MyDAO(connection_handler.session)
        await dao.update(record_id, data)
        await connection_handler.session_commit()
```

### Logging Forbidden Behaviors

Claude MUST NOT:
- **Use `import logging` or `logging.getLogger()`** - Always use `from config.logging import get_logger`
- **Use `print()` statements** in production code - Always use logger
- Log sensitive data (passwords, API keys, tokens, credentials)
- Log raw LLM prompts (may contain PII)
- Log full request/response bodies (use summaries)
- Configure logging at import time (use `configure_logging()` at startup)
- Call `structlog.configure()` multiple times
- Add high-cardinality fields to logs (no UUIDs as keys, no unbounded strings)
- Create custom loggers without using `get_logger()` from `config/logging.py`
- Skip request_id in request-scoped logging

#### Quick Reference: Correct Logging Pattern

```python
# At the top of every Python file that needs logging:
from config.logging import get_logger

logger = get_logger(__name__)

# Usage:
logger.info("event_name", key1="value1", key2=123)
logger.warning("warning_event", reason="description")
logger.error("error_event", error=str(e), error_type=type(e).__name__)
```

### Agent Forbidden Behaviors

Claude MUST NOT:
- **Create agents at import time** - always build agents in functions (`build_*_agent()`)
- **Omit web search tool** - all agents MUST have web search by default unless explicitly disabled
- **Skip middleware** - use `TodoListMiddleware` and `SummarizationMiddleware` for complex agents
- **Forget token tracking** - always wrap agent runs with `track_agent_run` context manager
- **Hardcode API keys** - use environment variables for all LLM provider credentials
- **Use deprecated agent patterns** - use `deepagents.create_deep_agent()` not legacy patterns
- **Create flat agent files** - follow the `agents/` folder structure (orchestrator, sub_agents, tools)
- **Mix tool definitions with agent logic** - keep tools in separate `tools.py` or `tools/` folder
- **Skip Pydantic schemas for tools** - always use `args_schema` for structured tool inputs

#### Quick Reference: Correct Agent Pattern

```python
# In module_name/agents/orchestrator.py:
from deepagents import create_deep_agent
from deepagents.middleware import TodoListMiddleware, SummarizationMiddleware
from langchain_community.tools import TavilySearchResults
from utils.agent_tracking.token_tracker import track_agent_run

def build_orchestrator_agent(model: str = "gpt-4o"):
    return create_deep_agent(
        model=ChatOpenAI(model=model),
        system_prompt="...",
        tools=[TavilySearchResults()],  # Web search by default
        middleware=[TodoListMiddleware(), SummarizationMiddleware(...)],
    )

async def run_agent(input_text: str, state: dict):
    agent = build_orchestrator_agent()
    async with track_agent_run(
        agent_name="module.orchestrator",
        request_id=state.get("request_id"),
        model="gpt-4o",
    ) as tracker:
        result = await agent.ainvoke({"messages": [...]})
        tracker.record_result(result)
    return result
```

### Routes & Views Forbidden Behaviors

Claude MUST NOT:
- **Use `@router.get()`, `@router.post()`, or any `@router` decorators** - ALWAYS use `router.add_api_route()` in `routes.py`
- **Define routes in `views.py`** - views.py contains only async handler functions, routes.py defines the routes
- **Mix route definitions with view logic** - keep strict separation between routes.py and views.py

#### Quick Reference: Correct Routes Pattern

```python
# WRONG - Never do this in views.py:
@router.post("/analyze")
async def analyze(request: AnalysisRequest):
    ...

# CORRECT - In views.py, define plain async functions:
async def analyze(request: AnalysisRequest):
    ...

# CORRECT - In routes.py, use add_api_route:
router.add_api_route(
    path="/analyze",
    endpoint=analyze,
    methods=["POST"],
    response_model=AnalysisResponse,
    description="Run analysis",
    tags=["Analysis"],
)
```

### Dependencies Forbidden Behaviors

Claude MUST NOT:
- **Modify `requirements.txt` directly** - it is auto-generated
- **Add dependencies without using `requirements.in`** - always edit `requirements.in`

#### Quick Reference: Correct Dependencies Pattern

```bash
# WRONG - Never edit requirements.txt directly

# CORRECT - Edit requirements.in then compile:
# 1. Add dependency to requirements.in
# 2. Run: pip-compile requirements.in -o requirements.txt
# 3. Commit both files
```

---

## Final Instruction

Claude: treat this file as **law**, not suggestions.

If you are unsure, ask for clarification before implementing.
If you partially implement a feature, that is a failure.

Build it cleanly. Build it once.
