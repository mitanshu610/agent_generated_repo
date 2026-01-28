"""LangGraph agent for brand analysis with pluggable web search.

- Web search provider is selected per job (tavily|serper|custom)
- Uses PostgreSQL checkpointing with MemorySaver fallback
- Supports streaming
"""

import os
from typing import Annotated, TypedDict, List, AsyncIterator, Optional, Callable

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.tools import BaseTool
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.memory import MemorySaver

from langchain_google_vertexai import ChatVertexAI
from langchain_community.tools.tavily_search import TavilySearchResults

from logger.config import logger
from config.settings import settings

from brand_analysis.agents.tools import get_brand_analysis_tools


class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    brand_analysis_context: dict


_checkpointer: Optional[object] = None
_use_memory_fallback: bool = False


async def get_checkpointer():
    global _checkpointer, _use_memory_fallback
    if _checkpointer is not None:
        return _checkpointer

    try:
        db_url = settings.database.postgres_read_write
        checkpointer = AsyncPostgresSaver.from_conn_string(db_url)
        await checkpointer.setup()
        _checkpointer = checkpointer
        logger.info("brand_analysis agent using PostgreSQL checkpointing")
        return checkpointer
    except Exception as e:
        logger.warning(f"brand_analysis checkpointer init failed: {e}; using MemorySaver")
        _use_memory_fallback = True
        _checkpointer = MemorySaver()
        return _checkpointer


def _serper_tool_from_env() -> Optional[BaseTool]:
    """Optional Serper tool if installed/configured.

    We keep this resilient: if dependency missing, return None.
    """
    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
        return None
    try:
        from langchain_community.tools.serper import SerperDevTool

        return SerperDevTool()
    except Exception as e:
        logger.warning(f"Serper tool unavailable: {e}")
        return None


def _custom_provider_tool(factory_path: str) -> Optional[BaseTool]:
    """Load a custom provider tool via import path 'module:callable'."""
    if not factory_path:
        return None
    try:
        module_path, fn_name = factory_path.split(":", 1)
        import importlib

        mod = importlib.import_module(module_path)
        fn: Callable[[], BaseTool] = getattr(mod, fn_name)
        tool = fn()
        return tool
    except Exception as e:
        logger.warning(f"Custom provider tool load failed ({factory_path}): {e}")
        return None


def select_web_search_tool(provider: str, provider_config: dict) -> Optional[BaseTool]:
    provider = (provider or "").lower().strip()
    provider_config = provider_config or {}

    if provider == "tavily":
        if not os.getenv("TAVILY_API_KEY"):
            return None
        try:
            return TavilySearchResults(max_results=int(provider_config.get("max_results", 5)))
        except Exception as e:
            logger.warning(f"Tavily tool init failed: {e}")
            return None
    if provider == "serper":
        return _serper_tool_from_env()
    if provider == "custom":
        return _custom_provider_tool(str(provider_config.get("factory", "")))

    return None


def create_brand_analysis_agent(model_name: str = "gpt-5.2", web_provider: str = "tavily", web_provider_config: dict | None = None) -> StateGraph:
    """Create agent graph bound to the selected web provider tool."""

    publisher_model_id = f"publishers/anthropic/models/{model_name}"
    llm = ChatVertexAI(
        model=publisher_model_id,
        project=settings.vertex_ai.project_id,
        location=settings.vertex_ai.region,
        temperature=0.2,
        streaming=True,
        max_retries=3,
    )

    tools: list[BaseTool] = []
    web_tool = select_web_search_tool(web_provider, web_provider_config or {})
    if web_tool:
        tools.append(web_tool)
    tools.extend(get_brand_analysis_tools())

    llm_with_tools = llm.bind_tools(tools) if tools else llm

    def agent_node(state: AgentState) -> AgentState:
        try:
            resp = llm_with_tools.invoke(state["messages"])
            return {"messages": [resp]}
        except Exception as e:
            logger.error(f"brand_analysis agent_node error: {e}")
            return {"messages": [AIMessage(content=f"Agent error: {str(e)}")]}

    tool_node = ToolNode(tools) if tools else None

    def should_continue(state: AgentState) -> str:
        last = state["messages"][-1]
        if not hasattr(last, "tool_calls") or not last.tool_calls:
            return "end"
        return "continue"

    g = StateGraph(AgentState)
    g.add_node("agent", agent_node)
    if tool_node:
        g.add_node("tools", tool_node)
    g.set_entry_point("agent")

    if tool_node:
        g.add_conditional_edges("agent", should_continue, {"continue": "tools", "end": END})
        g.add_edge("tools", "agent")
    else:
        g.add_edge("agent", END)

    return g.compile()


async def run_brand_analysis_agent_query(query: str, thread_id: str, context: dict, web_provider: str, web_provider_config: dict) -> str:
    try:
        checkpointer = await get_checkpointer()
        base = create_brand_analysis_agent(web_provider=web_provider, web_provider_config=web_provider_config)
        agent = base.compile(checkpointer=checkpointer)
        result = await agent.ainvoke(
            {"messages": [HumanMessage(content=query)], "brand_analysis_context": context or {}},
            config={"configurable": {"thread_id": thread_id}},
        )
        msg = result["messages"][-1]
        return msg.content if hasattr(msg, "content") else str(msg)
    except Exception as e:
        logger.error(f"run_brand_analysis_agent_query failed: {e}")
        return f"Error: {str(e)}"


async def stream_brand_analysis_agent(query: str, thread_id: str, context: dict, web_provider: str, web_provider_config: dict) -> AsyncIterator[dict]:
    try:
        checkpointer = await get_checkpointer()
        base = create_brand_analysis_agent(web_provider=web_provider, web_provider_config=web_provider_config)
        agent = base.compile(checkpointer=checkpointer)
        async for chunk in agent.astream(
            {"messages": [HumanMessage(content=query)], "brand_analysis_context": context or {}},
            config={"configurable": {"thread_id": thread_id}},
        ):
            yield chunk
    except Exception as e:
        logger.error(f"stream_brand_analysis_agent failed: {e}")
        yield {"error": str(e)}


async def check_brand_analysis_agent_health() -> dict:
    try:
        _ = create_brand_analysis_agent()
        checkpointer_status = "memory" if _use_memory_fallback else "postgres"
        return {"status": "healthy", "checkpointer": checkpointer_status, "tools_count": len(get_brand_analysis_tools())}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}
