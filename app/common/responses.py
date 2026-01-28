"""Standardized API responses."""

from __future__ import annotations

from typing import Generic, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """Standard API response envelope."""

    success: bool
    data: Optional[T] = None
    error: Optional[dict] = None
    request_id: Optional[str] = None

    @classmethod
    def success_response(cls, data: T, request_id: Optional[str] = None) -> "APIResponse[T]":
        return cls(success=True, data=data, request_id=request_id)

    @classmethod
    def error_response(
        cls,
        code: str,
        message: str,
        request_id: Optional[str] = None,
    ) -> "APIResponse[None]":
        return cls(success=False, error={"code": code, "message": message}, request_id=request_id)
