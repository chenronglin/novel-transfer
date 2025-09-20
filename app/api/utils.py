"""API 工具函数"""

from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional

from fastapi import status
from fastapi.responses import JSONResponse


def success_response(data: Optional[Dict[str, Any]] = None, message: str = "操作成功", status_code: int = status.HTTP_200_OK) -> JSONResponse:
    """构造统一的成功响应"""
    payload: Dict[str, Any] = {
        "result": True,
        "data": data or {},
        "message": message,
    }
    return JSONResponse(status_code=status_code, content=_normalize_payload(payload))


def error_response(
    error_code: str,
    error_message: str,
    *,
    status_code: int = status.HTTP_400_BAD_REQUEST,
    details: Optional[Dict[str, Any]] = None,
) -> JSONResponse:
    """构造统一的错误响应"""
    payload: Dict[str, Any] = {
        "result": False,
        "error_code": error_code,
        "error_message": error_message,
    }
    if details:
        payload["details"] = _normalize_payload(details)
    return JSONResponse(status_code=status_code, content=payload)


def _normalize_payload(value: Any) -> Any:
    """递归转换响应中的特殊类型，确保JSON可序列化"""
    if isinstance(value, dict):
        return {key: _normalize_payload(val) for key, val in value.items()}
    if isinstance(value, list):
        return [_normalize_payload(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value
