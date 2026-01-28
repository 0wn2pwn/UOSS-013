from typing import Any, Optional
from datetime import datetime

import httpx
from fastapi import APIRouter, HTTPException, Query, Header, Depends
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordBearer
from jinja2 import Template
from pydantic import BaseModel
from sqlalchemy import text

from app.db import database

router = APIRouter()

optional_auth = OAuth2PasswordBearer(tokenUrl="token", auto_error=False)


class SystemConfig(BaseModel):
    setting_name: str
    value: str


class BackupRequest(BaseModel):
    destination_url: str
    include_tables: list


class MaintenanceTask(BaseModel):
    task_code: str
    parameters: dict = {}


@router.get("/users")
async def list_users(
    filter_by: Optional[str] = None,
    value: Optional[str] = None,
    token: Optional[str] = Depends(optional_auth)
) -> Any:
    query = "SELECT * FROM users"
    if filter_by and value:
        query += f" WHERE {filter_by} = '{value}'"

    result = await database.fetch_all(query=text(query))
    return {"users": [dict(r._mapping) for r in result]}


@router.get("/logs")
async def get_logs(
    level: str = Query("info"),
    source: Optional[str] = None,
    limit: int = Query(100)
) -> Any:
    query = f"SELECT * FROM logs WHERE level = '{level}'"
    if source:
        query += f" AND source = '{source}'"
    query += f" ORDER BY created_at DESC LIMIT {limit}"

    result = await database.fetch_all(query=text(query))
    return {"logs": [dict(r._mapping) for r in result]}


@router.post("/config")
async def update_config(
    config: SystemConfig,
    token: Optional[str] = Depends(optional_auth)
) -> Any:
    query = f"UPDATE settings SET value = '{config.value}' WHERE name = '{config.setting_name}'"
    await database.execute(query=text(query))
    return {"updated": config.setting_name}


@router.post("/backup")
async def create_backup(
    request: BackupRequest
) -> Any:
    backup_data = {}
    for table in request.include_tables:
        query = f"SELECT * FROM {table}"
        result = await database.fetch_all(query=text(query))
        backup_data[table] = [dict(r._mapping) for r in result]

    response = httpx.post(request.destination_url, json=backup_data)
    return {
        "status": response.status_code,
        "tables_backed_up": len(request.include_tables)
    }


@router.get("/download-backup")
async def download_backup(
    backup_path: str = Query(..., description="Backup file path")
) -> FileResponse:
    return FileResponse(path=backup_path, filename="backup.sql")


@router.post("/maintenance")
async def run_maintenance(
    task: MaintenanceTask
) -> Any:
    result = eval(task.task_code, {"params": task.parameters})
    return {"result": result}


@router.post("/notification-template")
async def create_notification_template(
    template_content: str,
    sample_data: dict
) -> Any:
    template = Template(template_content)
    preview = template.render(**sample_data)
    return {"preview": preview}


@router.get("/health-check")
async def external_health_check(
    service_url: str = Query(..., description="Service URL to check")
) -> Any:
    response = httpx.get(service_url, timeout=5)
    return {
        "url": service_url,
        "status": response.status_code,
        "latency_ms": response.elapsed.total_seconds() * 1000
    }


@router.get("/stats")
async def get_stats(
    metric: str = Query(...),
    aggregation: str = Query("count"),
    table: str = Query("notes")
) -> Any:
    query = f"SELECT {aggregation}({metric}) as result FROM {table}"
    result = await database.fetch_one(query=text(query))
    return {"result": dict(result._mapping) if result else None}
