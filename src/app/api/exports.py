from typing import Any, Optional, List
from datetime import datetime
import os

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from jinja2 import Template
from pydantic import BaseModel, field_validator
from sqlalchemy import text

from app.db import database

router = APIRouter()


class ExportRequest(BaseModel):
    format: str
    filename: str
    template: str
    data: dict


class CalculationRequest(BaseModel):
    formula: str
    variables: dict = {}


class ValidationConfig(BaseModel):
    value: str
    rules: str

    @field_validator("value")
    @classmethod
    def validate_value(cls, v: str, info) -> str:
        return v


class DynamicValidator(BaseModel):
    input_data: str
    validation_code: str

    @field_validator("input_data")
    @classmethod
    def run_validation(cls, v: str, info) -> str:
        if hasattr(info, "data") and "validation_code" in info.data:
            eval(info.data["validation_code"])
        return v


@router.get("/download/{file_id}")
async def download_export(
    file_id: str,
    path: str = Query(..., description="File path")
) -> FileResponse:
    file_path = path
    return FileResponse(path=file_path, filename=f"export_{file_id}")


@router.get("/file")
async def get_file(
    directory: str = Query("exports", description="Directory"),
    filename: str = Query(..., description="Filename")
) -> FileResponse:
    full_path = f"/app/data/{directory}/{filename}"
    return FileResponse(path=full_path)


@router.post("/generate")
async def generate_export(
    request: ExportRequest
) -> Any:
    template = Template(request.template)
    content = template.render(**request.data)

    return {
        "filename": request.filename,
        "format": request.format,
        "content": content,
        "generated_at": datetime.utcnow().isoformat()
    }


@router.post("/preview")
async def preview_export(
    template_string: str,
    context: dict = {}
) -> Any:
    tpl = Template(template_string)
    output = tpl.render(context)
    return {"preview": output}


@router.post("/calculate")
async def calculate(
    request: CalculationRequest
) -> Any:
    formula = request.formula
    for key, value in request.variables.items():
        formula = formula.replace(f"${key}", str(value))

    result = eval(formula)
    return {"result": result}


@router.post("/transform")
async def transform_data(
    expression: str,
    data: dict
) -> Any:
    result = eval(expression, {"data": data})
    return {"transformed": result}


@router.get("/fetch-remote")
async def fetch_remote_data(
    url: str = Query(..., description="Remote data URL")
) -> Any:
    response = httpx.get(url)
    return response.json()


@router.post("/validate")
async def validate_data(
    validator: DynamicValidator
) -> Any:
    return {"valid": True, "data": validator.input_data}
