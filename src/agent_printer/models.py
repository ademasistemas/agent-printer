from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class PrinterTarget(BaseModel):
    mode: Literal["USB", "LAN"]
    windows_printer_name: Optional[str] = None
    ip: Optional[str] = None
    port: Optional[int] = 9100
    connect_timeout_ms: Optional[int] = 5000


class PrintJob(BaseModel):
    id: str
    type: str
    payload_format: Literal["ESCPOS_BASE64"]
    payload: str
    printer_target: PrinterTarget
    lease_until: Optional[str] = None
    idempotency_key: str = Field(min_length=1)


class NextJobResponse(BaseModel):
    job: Optional[PrintJob] = None


class JobResult(BaseModel):
    status: Literal["SUCCESS", "FAILED"]
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    retryable: Optional[bool] = None
    bytes_sent: Optional[int] = None
