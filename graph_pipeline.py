from typing import TypedDict

class PipelineState(TypedDict):
    jd_text: str
    company_name: str
    role_title: str
    jd_analysis: dict
    matched_data: dict
    written_resume: dict
    output_path: str



from langgraph.graph import StateGraph, END
import asyncio

from jd_analyzer import analyze_jd
from agent2_matcher import run_matcher
from company_research_agent import run_research_pipeline
from writer_agent import write_resume
from formatter_agent import generate_resume


def node_jd_analyzer(state: PipelineState) -> dict:
    analysis = analyze_jd(state["jd_text"])
    return {"jd_analysis": analysis}


def node_project_matcher(state: PipelineState) -> dict:
    matched = run_matcher(state["jd_analysis"])
    return {"matched_data": matched}


async def node_company_research(state: PipelineState) -> dict:
    # Async because it calls Tavily over MCP - LangGraph supports async nodes natively
    await run_research_pipeline(state["company_name"], state["role_title"])
    return {}  # nothing new added to state - it wrote directly to Postgres


def node_writer(state: PipelineState) -> dict:
    written = write_resume(
        state["matched_data"], state["jd_analysis"],
        state["company_name"], state["role_title"]
    )
    return {"written_resume": written}


def node_formatter(state: PipelineState) -> dict:
    output_path = f"data/tailored_resume_{state['company_name'].lower()}.docx"
    generate_resume(state["written_resume"], state["matched_data"], output_path)
    return {"output_path": output_path}


graph = StateGraph(PipelineState)

graph.add_node("jd_analyzer", node_jd_analyzer)
graph.add_node("project_matcher", node_project_matcher)
graph.add_node("company_research", node_company_research)
graph.add_node("writer", node_writer)
graph.add_node("formatter", node_formatter)

graph.set_entry_point("jd_analyzer")
graph.add_edge("jd_analyzer", "project_matcher")
graph.add_edge("project_matcher", "company_research")
graph.add_edge("company_research", "writer")
graph.add_edge("writer", "formatter")
graph.add_edge("formatter", END)

app = graph.compile()


if __name__ == "__main__":
    with open("data/job_descriptions/sample_jd.txt") as f:
        jd_text = f.read()

    initial_state = {
        "jd_text": jd_text,
        "company_name": "Yardstick",
        "role_title": "Software Engineer Intern"
    }

    result = asyncio.run(app.ainvoke(initial_state))
    print(f"\nResume generated at: {result['output_path']}")