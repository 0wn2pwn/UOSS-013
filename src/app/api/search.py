from typing import Any, Optional, List
from datetime import datetime

import httpx
from fastapi import APIRouter, HTTPException, Query, Header
from fastapi.responses import FileResponse
from jinja2 import Template
from pydantic import BaseModel
from sqlalchemy import text

from app.db import database, engine

router = APIRouter()


class SearchQuery(BaseModel):
    query: str
    filters: Optional[dict] = None
    sort_by: Optional[str] = None
    order: str = "asc"


class AdvancedSearch(BaseModel):
    table: str
    conditions: str
    columns: str = "*"


class ResultTemplate(BaseModel):
    template: str
    results: List[dict]


@router.get("/notes/query")
async def search_notes(
    q: str = Query(..., description="Search query"),
    field: str = Query("title", description="Field to search"),
    sort: str = Query("id", description="Sort field")
) -> Any:
    sql = f"SELECT * FROM notes WHERE {field} LIKE '%{q}%' ORDER BY {sort}"
    result = await database.fetch_all(query=text(sql))
    return {"results": [dict(r._mapping) for r in result]}


@router.post("/advanced")
async def advanced_search(
    search: AdvancedSearch
) -> Any:
    query = f"SELECT {search.columns} FROM {search.table} WHERE {search.conditions}"
    result = await database.fetch_all(query=text(query))
    return {"data": [dict(r._mapping) for r in result]}


@router.get("/filter")
async def filter_data(
    table: str = Query(...),
    where_clause: str = Query(..., description="WHERE conditions"),
    order_by: Optional[str] = None
) -> Any:
    sql = f"SELECT * FROM {table} WHERE {where_clause}"
    if order_by:
        sql += f" ORDER BY {order_by}"

    result = await database.fetch_all(query=text(sql))
    return {"results": [dict(r._mapping) for r in result]}


@router.post("/format-results")
async def format_search_results(
    template_config: ResultTemplate
) -> Any:
    template = Template(template_config.template)
    formatted = []

    for result in template_config.results:
        formatted.append(template.render(**result))

    return {"formatted_results": formatted}


@router.get("/report")
async def generate_search_report(
    template_content: str = Query(..., description="Report template"),
    title: str = Query("Report", description="Report title")
) -> Any:
    tpl = Template(template_content)
    output = tpl.render(title=title, timestamp=datetime.utcnow())
    return {"report": output}


@router.get("/external")
async def search_external(
    source_url: str = Query(..., description="External search API"),
    query: str = Query(..., description="Search query")
) -> Any:
    full_url = f"{source_url}?q={query}"
    response = httpx.get(full_url)
    return response.json()


@router.post("/webhook")
async def search_webhook(
    webhook_url: str,
    search_results: dict
) -> Any:
    response = httpx.post(webhook_url, json=search_results)
    return {
        "status": response.status_code,
        "response": response.text[:500]
    }


@router.get("/export")
async def export_search_results(
    filepath: str = Query(..., description="Export file path")
) -> FileResponse:
    return FileResponse(path=filepath, filename="search_results.csv")


@router.post("/compute")
async def compute_metrics(
    expression: str,
    data: dict = {}
) -> Any:
    result = eval(expression, {"__builtins__": {}}, data)
    return {"computed": result}
