"""StockPilot 재고 예측·발주 최적화 플랫폼의 루프백 전용 HTTP 서버."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import socket
import sqlite3
import sys
import traceback
from dataclasses import dataclass
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

try:
    from . import db, exporter, forecaster, optimizer, parsers, sample_data
except ImportError:
    import db, exporter, forecaster, optimizer, parsers, sample_data


VERSION = "1.0.0"
MAX_BODY = 5_000_000
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

_ALLOWED_HOSTS = frozenset(("127.0.0.1", "localhost", "::1"))
_WRITE_METHODS = frozenset(("POST", "PUT", "PATCH", "DELETE"))
_JSON_METHODS = frozenset(("POST", "PUT", "PATCH"))

_CSV_PATHS = frozenset((
    "/api/import/sales",
    "/api/import/inventory",
))

_CSV_CONTENT_TYPES = frozenset((
    "text/csv",
    "application/csv",
    "application/octet-stream",
    "text/plain",
))

_JSON_TYPE = "application/json; charset=utf-8"
_CSV_TYPE = "text/csv; charset=utf-8"
_HTML_TYPE = "text/html; charset=utf-8"
_XLSX_TYPE = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)

_SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'none'; "
        "frame-ancestors 'none'; "
        "form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
}

STATIC_FILES = {
    "/": ("index.html", _HTML_TYPE),
    "/index.html": ("index.html", _HTML_TYPE),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}

_HOST_PATTERN = re.compile(
    r"(?P<hostname>127\.0\.0\.1|localhost|\[::1\])"
    r"(?::(?P<port>[0-9]{1,5}))?",
    re.IGNORECASE | re.ASCII,
)

_MAX_SQLITE_INTEGER = 9_223_372_036_854_775_807

_SKU_FIELDS = (
    "sku_code",
    "name",
    "category",
    "brand",
    "channel_id",
    "supplier_id",
    "unit_cost",
    "unit_price",
    "moq",
    "pack_size",
    "shelf_life_days",
    "active",
)

_SUPPLIER_FIELDS = (
    "name",
    "contact_name",
    "email",
    "phone",
    "lead_time_days",
    "lead_time_sd",
    "min_order_qty",
    "order_multiple",
    "unit_cost",
    "payment_terms",
    "active",
    "code",
)

_SKU_NUMBERS = {
    "unit_cost": (float, 0),
    "unit_price": (float, 0),
    "moq": (int, 1),
    "pack_size": (int, 1),
    "shelf_life_days": (int, 0),
}

_SUPPLIER_NUMBERS = {
    "lead_time_days": (int, 0),
    "lead_time_sd": (float, 0),
    "min_order_qty": (int, 1),
    "order_multiple": (int, 1),
    "unit_cost": (float, 0),
}

_PARAM_TYPES = {
    "service_level": float,
    "review_period_days": int,
    "horizon_days": int,
    "target_days": int,
    "holding_rate": float,
    "order_cost": float,
}

_PO_STATUSES = frozenset((
    "draft",
    "issued",
    "confirmed",
    "received",
    "cancelled",
))

_ABC_FIELDS = (
    "sku_id",
    "sku_code",
    "name",
    "category",
    "abc_class",
    "xyz_class",
    "cv",
    "avg_daily",
    "annual_value",
    "value_share",
    "cumulative_share",
    "risk",
    "days_of_supply",
    "inventory_position",
    "unit_cost",
)

_ANALYSIS_FIELDS = (
    "params",
    "generated_at",
    "end_date",
    "summary",
    "rows",
    "alerts",
)

_FORECAST_FIELDS = (
    "method",
    "avg_daily",
    "sigma",
    "mae",
    "mape",
    "forecast",
    "ci_lower",
    "ci_upper",
)

_FORECAST_SKU_FIELDS = (
    "sku_code",
    "name",
    "category",
    "on_hand",
    "on_order",
    "unit_cost",
    "unit_price",
)


class ApiError(Exception):
    """클라이언트에 공개할 수 있는 HTTP 오류 정보."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        details=None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers or {}


@dataclass
class _FileResponse:
    """파일 응답에 필요한 바이트와 헤더를 보관한다."""

    data: bytes
    content_type: str
    filename: str
    inline: bool = False


def _bad_request(message: str) -> ApiError:
    return ApiError(400, "bad_request", message)


def _not_found(message: str = "페이지를 찾을 수 없습니다.") -> ApiError:
    return ApiError(404, "not_found", message)


def _validation_error(details: list[dict]) -> ApiError:
    return ApiError(
        422,
        "validation_error",
        "입력값을 확인하세요.",
        details,
    )


def _field_error(field: str, message: str) -> ApiError:
    return _validation_error([{"field": field, "message": message}])


def _method_not_allowed(methods) -> ApiError:
    return ApiError(
        405,
        "method_not_allowed",
        "허용되지 않은 메서드입니다.",
        headers={"Allow": ", ".join(dict.fromkeys(methods))},
    )


def _body_too_large() -> ApiError:
    return ApiError(
        413,
        "body_too_large",
        "요청 본문이 5MB를 초과했습니다.",
    )


def _pick(data: dict, fields) -> dict:
    """지정된 필드만 선택하여 응답이나 저장에 사용한다."""
    return {key: data[key] for key in fields if key in data}


def _as_number(value, kind):
    """논리값, 무한대, 소수점 절삭을 허용하지 않는 숫자 변환."""
    if isinstance(value, bool) or value is None:
        raise ValueError

    if not isinstance(value, (str, int, float)):
        raise ValueError

    if kind is int:
        if isinstance(value, str):
            text = value.strip()
            if not re.fullmatch(r"[+-]?[0-9]+", text):
                raise ValueError
            number = int(text)
        elif isinstance(value, float):
            if not math.isfinite(value) or not value.is_integer():
                raise ValueError
            number = int(value)
        else:
            number = value

        if not -_MAX_SQLITE_INTEGER - 1 <= number <= _MAX_SQLITE_INTEGER:
            raise ValueError
        return number

    number = float(value)
    if not math.isfinite(number):
        raise ValueError
    return number


def _parameter_number(value, kind, field: str):
    try:
        return _as_number(value, kind)
    except (TypeError, ValueError, OverflowError):
        raise _bad_request(f"{field} 값을 숫자로 입력하세요.") from None


def _valid_id(value) -> bool:
    return (
        type(value) is int
        and 1 <= value <= _MAX_SQLITE_INTEGER
    )


def _path_id(value: str) -> int:
    """경로 식별자가 SQLite 정수 범위를 벗어나면 존재하지 않는 것으로 본다."""
    try:
        result = int(value)
    except (ValueError, OverflowError):
        raise _not_found() from None

    if result > _MAX_SQLITE_INTEGER:
        raise _not_found()
    return result


def _validate_record(
    body: dict,
    fields: tuple,
    required: tuple,
    numbers: dict,
    partial: bool = False,
) -> dict:
    """상품과 공급사 등록·수정의 공통 필드 및 자료형을 검증한다."""
    data = _pick(body, fields)
    errors = []

    def error(field: str, message: str) -> None:
        errors.append({"field": field, "message": message})

    for field in required:
        if field not in data and not partial:
            error(field, "필수 입력 항목입니다.")

    for field, value in list(data.items()):
        if field in numbers:
            kind, minimum = numbers[field]
            try:
                number = _as_number(value, kind)
                if number < minimum:
                    raise ValueError
                data[field] = number
            except (TypeError, ValueError, OverflowError):
                label = "정수" if kind is int else "숫자"
                error(field, f"{minimum} 이상의 {label}를 입력하세요.")
            continue

        if field in ("channel_id", "supplier_id"):
            if value is not None and not _valid_id(value):
                error(field, "유효한 정수 식별자 또는 null을 입력하세요.")
            continue

        if field == "active":
            try:
                active = _as_number(value, int)
                if active not in (0, 1):
                    raise ValueError
                data[field] = active
            except (ValueError, TypeError, OverflowError):
                error(field, "활성 상태는 0 또는 1이어야 합니다.")
            continue

        if not isinstance(value, str):
            error(field, "문자열을 입력하세요.")
            continue

        value = value.strip()
        if field in required and not value:
            error(field, "공백이 아닌 문자열을 입력하세요.")
        data[field] = value

    if errors:
        raise _validation_error(errors)

    return data


def _validate_sku(conn, body: dict, partial: bool = False) -> dict:
    data = _validate_record(
        body,
        _SKU_FIELDS,
        ("sku_code", "name"),
        _SKU_NUMBERS,
        partial,
    )
    errors = []

    if data.get("channel_id") is not None:
        if db.get_channel(conn, data["channel_id"]) is None:
            errors.append({
                "field": "channel_id",
                "message": "존재하지 않는 판매 채널입니다.",
            })

    if data.get("supplier_id") is not None:
        if db.get_supplier(conn, data["supplier_id"]) is None:
            errors.append({
                "field": "supplier_id",
                "message": "존재하지 않는 공급업체입니다.",
            })

    if errors:
        raise _validation_error(errors)
    return data


def _validate_supplier(body: dict, partial: bool = False) -> dict:
    data = _validate_record(
        body,
        _SUPPLIER_FIELDS,
        ("name",),
        _SUPPLIER_NUMBERS,
        partial,
    )
    if partial and "code" in data and not data["code"]:
        raise _field_error("code", "공급업체 코드를 입력하세요.")
    return data


def _sku_write_error(exc: Exception) -> ApiError:
    """저장소 오류를 사용자 입력 오류로 변환한다."""
    reason = str(exc)
    if reason == "duplicate_sku_code" or "skus.sku_code" in reason:
        return _field_error("sku_code", "이미 등록된 SKU코드입니다.")
    if reason == "invalid_reference" or "FOREIGN KEY" in reason:
        return _field_error(
            "supplier_id",
            "판매 채널 또는 공급업체를 확인하세요.",
        )
    return _field_error("sku_code", "상품 정보를 확인하세요.")


def _validate_po(conn, body: dict) -> tuple[int, list[dict]]:
    """발주서와 품목을 모두 검증한 후 저장 가능한 형태로 반환한다."""
    errors = []
    supplier_id = body.get("supplier_id")
    items = body.get("items")

    def error(field: str, message: str) -> None:
        errors.append({"field": field, "message": message})

    if not _valid_id(supplier_id):
        error("supplier_id", "공급업체 식별자를 정수로 입력하세요.")
    elif db.get_supplier(conn, supplier_id) is None:
        error("supplier_id", "존재하지 않는 공급업체입니다.")

    if not isinstance(items, list) or not items:
        error("items", "발주 품목을 한 개 이상 입력하세요.")
        items = []

    for field in ("order_date", "expected_date"):
        value = body.get(field)
        if value is None or (field == "expected_date" and value == ""):
            continue
        try:
            if not isinstance(value, str):
                raise ValueError
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                raise ValueError
            date.fromisoformat(value)
        except ValueError:
            error(field, "유효한 날짜를 YYYY-MM-DD 형식으로 입력하세요.")

    validated = []
    sku_cache = {}
    total_qty = 0
    total_cost = 0.0

    for index, item in enumerate(items):
        prefix = f"items[{index}]"
        if not isinstance(item, dict):
            error(prefix, "발주 품목은 객체여야 합니다.")
            continue

        sku_id = item.get("sku_id")
        qty = item.get("qty")
        cost = item.get("unit_cost")
        reason = item.get("reason", "")
        stockout_days = item.get("stockout_days")
        sku = None

        if not _valid_id(sku_id):
            error(f"{prefix}.sku_id", "SKU 식별자를 정수로 입력하세요.")
        else:
            if sku_id not in sku_cache:
                sku_cache[sku_id] = db.get_sku(conn, sku_id)
            sku = sku_cache[sku_id]
            if sku is None:
                error(f"{prefix}.sku_id", "존재하지 않는 SKU입니다.")

        if not _valid_id(qty):
            error(f"{prefix}.qty", "발주 수량은 1 이상의 정수여야 합니다.")
        else:
            total_qty += qty

        if cost is not None:
            try:
                cost = _as_number(cost, float)
                if cost < 0:
                    raise ValueError
            except (ValueError, TypeError, OverflowError):
                error(f"{prefix}.unit_cost", "단가는 0 이상의 숫자여야 합니다.")
                cost = None

        if not isinstance(reason, str):
            error(f"{prefix}.reason", "발주 사유는 문자열이어야 합니다.")

        if stockout_days is not None:
            try:
                stockout_days = _as_number(stockout_days, float)
            except (ValueError, TypeError, OverflowError):
                error(
                    f"{prefix}.stockout_days",
                    "품절 예상 일수는 숫자 또는 null이어야 합니다.",
                )

        if sku is not None and _valid_id(qty):
            effective_cost = sku["unit_cost"] if cost is None else cost
            total_cost += qty * effective_cost

        validated.append({
            "sku_id": sku_id,
            "qty": qty,
            "unit_cost": cost,
            "reason": reason,
            "stockout_days": stockout_days,
        })

    if total_qty > _MAX_SQLITE_INTEGER:
        error("items", "전체 발주 수량이 허용 범위를 초과했습니다.")
    if not math.isfinite(total_cost):
        error("items", "전체 발주 금액이 허용 범위를 초과했습니다.")

    if errors:
        raise _validation_error(errors)
    return supplier_id, validated


def _analysis_params(conn, query: dict) -> dict:
    """저장된 최적화 설정에 허용된 쿼리 파라미터만 덮어쓴다."""
    params = dict(optimizer.saved_params(conn))
    for field, kind in _PARAM_TYPES.items():
        if field in query:
            params[field] = _parameter_number(query[field], kind, field)
    return optimizer.normalize_params(params)


def _forecast_params(values: dict, is_post: bool) -> tuple[int, str, float]:
    horizon_field = "horizon_days" if is_post else "horizon"
    horizon = _parameter_number(
        values.get(horizon_field, 14),
        int,
        horizon_field,
    )
    method = values.get("method", "auto")
    service_level = _parameter_number(
        values.get("service_level", 0.95),
        float,
        "service_level",
    )

    if not 7 <= horizon <= 90:
        raise _bad_request("예측 기간은 7일 이상 90일 이하여야 합니다.")
    if not isinstance(method, str) or method not in forecaster.FORECAST_METHODS:
        raise _bad_request("지원하지 않는 수요예측 방식입니다.")
    if not 0.80 <= service_level <= 0.99:
        raise _bad_request("서비스 수준은 0.80 이상 0.99 이하여야 합니다.")

    return horizon, method, service_level


def _load_po(conn, po_id: int) -> dict:
    po = db.get_purchase_order(conn, po_id)
    if po is None:
        raise _not_found("발주서를 찾을 수 없습니다.")
    return po


def _reject_json_constant(value: str):
    """표준 JSON에서 허용하지 않는 비유한 숫자를 거부한다."""
    raise ValueError("유효하지 않은 JSON 숫자입니다.")


# 전체 경로를 일치시키며, 식별자는 숫자로만 구성한다.
_ROUTES = [
    ("GET", re.compile(r"/api/health"), "_health"),
    ("GET", re.compile(r"/api/meta"), "_meta"),
    ("POST", re.compile(r"/api/sample/seed"), "_sample_seed"),
    ("POST", re.compile(r"/api/sample/reset"), "_sample_reset"),
    ("GET", re.compile(r"/api/overview"), "_overview"),

    ("GET", re.compile(r"/api/skus"), "_sku_list"),
    ("POST", re.compile(r"/api/skus"), "_sku_create"),
    ("GET", re.compile(r"/api/skus/(?P<id>\d+)"), "_sku_detail"),
    ("PUT", re.compile(r"/api/skus/(?P<id>\d+)"), "_sku_update"),
    ("DELETE", re.compile(r"/api/skus/(?P<id>\d+)"), "_sku_delete"),

    ("GET", re.compile(r"/api/suppliers"), "_supplier_list"),
    ("POST", re.compile(r"/api/suppliers"), "_supplier_create"),
    ("PUT", re.compile(r"/api/suppliers/(?P<id>\d+)"), "_supplier_update"),
    ("DELETE", re.compile(r"/api/suppliers/(?P<id>\d+)"), "_supplier_delete"),
    ("GET", re.compile(r"/api/channels"), "_channel_list"),
    ("GET", re.compile(r"/api/warehouses"), "_warehouse_list"),

    ("GET", re.compile(r"/api/forecast"), "_forecast"),
    ("POST", re.compile(r"/api/forecast/run"), "_forecast"),
    ("GET", re.compile(r"/api/optimize"), "_optimize"),
    ("POST", re.compile(r"/api/optimize/run"), "_optimize"),
    ("GET", re.compile(r"/api/abcxyz"), "_abcxyz"),
    ("GET", re.compile(r"/api/alerts"), "_alert_list"),
    ("POST", re.compile(r"/api/alerts/(?P<id>\d+)/ack"), "_alert_ack"),

    ("GET", re.compile(r"/api/purchase-orders"), "_po_list"),
    ("POST", re.compile(r"/api/purchase-orders"), "_po_create"),
    ("POST", re.compile(r"/api/purchase-orders/generate"), "_po_generate"),
    ("GET", re.compile(r"/api/purchase-orders/(?P<id>\d+)"), "_po_detail"),
    ("PATCH", re.compile(r"/api/purchase-orders/(?P<id>\d+)"), "_po_status"),
    ("DELETE", re.compile(r"/api/purchase-orders/(?P<id>\d+)"), "_po_delete"),
    (
        "GET",
        re.compile(
            r"/api/purchase-orders/(?P<id>\d+)/export\.(?P<format>html|xlsx|csv)"
        ),
        "_po_export",
    ),

    (
        "GET",
        re.compile(
            r"/api/export/(?P<filename>"
            r"forecast\.csv|orders\.csv|alerts\.csv|inventory\.csv|workbook\.xlsx)"
        ),
        "_export",
    ),
    ("POST", re.compile(r"/api/import/sales"), "_import_sales"),
    ("POST", re.compile(r"/api/import/inventory"), "_import_inventory"),
    ("GET", re.compile(r"/api/audit"), "_audit"),
    (
        "GET",
        re.compile(r"/api/samples/(?P<kind>sales|inventory)\.csv"),
        "_sample_csv",
    ),
]


class Handler(BaseHTTPRequestHandler):
    """정적 파일 및 REST API 요청을 처리한다."""

    protocol_version = "HTTP/1.1"
    server_version = f"StockPilot/{VERSION}"
    sys_version = ""
    timeout = 30

    def log_message(self, format, *args):
        # 요청 경로나 입력값이 기본 접근 로그에 남지 않도록 한다.
        return

    def end_headers(self):
        # 정적 파일과 오류를 포함한 모든 최종 응답에 보안 정책을 적용한다.
        for name, value in _SECURITY_HEADERS.items():
            self.send_header(name, value)
        super().end_headers()

    def send_error(self, code, message=None, explain=None):
        """표준 HTTP 처리기의 오류도 HTML 대신 동일한 JSON 형식으로 반환한다."""
        self.close_connection = True
        if code == 501:
            self._handle(self._dispatch)
        elif code == 414:
            self._send_error(414, "bad_request", "요청 경로가 너무 깁니다.")
        elif code == 431:
            self._send_error(431, "bad_request", "요청 헤더가 너무 큽니다.")
        else:
            self._send_error(code, "bad_request", "올바르지 않은 HTTP 요청입니다.")

    def _send_bytes(self, status, data, content_type, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))

        if status >= 400 or getattr(self, "_is_api", False):
            self.send_header("Cache-Control", "no-store")

        if self.close_connection:
            self.send_header("Connection", "close")

        for name, value in (headers or {}).items():
            self.send_header(name, value)

        self.end_headers()
        if getattr(self, "command", None) != "HEAD" and data:
            self.wfile.write(data)

    def _send_json(self, status, payload):
        data = json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        self._send_bytes(
            status,
            data,
            _JSON_TYPE,
            getattr(self, "_error_headers", None),
        )

    def _send_error(self, status, code, message, details=None):
        payload = {"error": code, "message": message}
        if details is not None:
            payload["details"] = details
        self._send_json(status, payload)

    def _send_file(self, response: _FileResponse):
        disposition = "inline" if response.inline else "attachment"
        # 파일명에는 ASCII 영숫자와 안전한 구분자만 포함한다.
        filename = re.sub(r"[^A-Za-z0-9._-]", "_", response.filename)
        self._send_bytes(
            200,
            response.data,
            response.content_type,
            {"Content-Disposition": f'{disposition}; filename="{filename}"'},
        )

    def _guard_host(self):
        hosts = self.headers.get_all("Host", [])
        host = self.headers.get("Host")
        match = _HOST_PATTERN.fullmatch(host or "")

        if len(hosts) != 1 or match is None:
            raise ApiError(
                403,
                "forbidden_host",
                "허용되지 않은 호스트입니다.",
            )

        hostname = match.group("hostname").strip("[]").lower()
        port = match.group("port")

        if hostname not in _ALLOWED_HOSTS or (
            port is not None and int(port) > 65535
        ):
            raise ApiError(
                403,
                "forbidden_host",
                "허용되지 않은 호스트입니다.",
            )

        if self.command in _WRITE_METHODS:
            origins = self.headers.get_all("Origin", [])
            if origins and (
                len(origins) != 1
                or origins[0] not in (f"http://{host}", f"https://{host}")
            ):
                raise ApiError(
                    403,
                    "forbidden_origin",
                    "허용되지 않은 출처입니다.",
                )

    def _body_length(self) -> int | None:
        """본문 길이를 검사한다. 청크 전송인 경우에는 None을 반환한다."""
        lengths = self.headers.get_all("Content-Length", [])
        transfers = self.headers.get_all("Transfer-Encoding", [])

        if transfers:
            if (
                len(transfers) != 1
                or transfers[0].strip().lower() != "chunked"
                or lengths
            ):
                raise _bad_request("올바르지 않은 본문 전송 방식입니다.")
            return None

        if not lengths:
            return 0

        if len(lengths) != 1:
            raise _bad_request("요청 본문 길이가 올바르지 않습니다.")

        text = lengths[0].strip()
        if not re.fullmatch(r"[0-9]+", text):
            raise _bad_request("요청 본문 길이가 올바르지 않습니다.")

        # 매우 긴 숫자 문자열을 직접 정수로 변환하지 않는다.
        text = text.lstrip("0") or "0"
        if len(text) > len(str(MAX_BODY)):
            raise _body_too_large()

        length = int(text)
        if length > MAX_BODY:
            raise _body_too_large()
        return length

    def handle_expect_100(self):
        """본문 전송을 허용하기 전에 호스트와 선언된 크기를 확인한다."""
        self._error_headers = {}
        try:
            self._guard_host()
            self._body_length()
        except ApiError as exc:
            self.close_connection = True
            self._error_headers = exc.headers
            self._send_error(exc.status, exc.code, exc.message, exc.details)
            return False

        self.send_response_only(100)
        self.end_headers()
        return True

    def _read_exact(self, length: int) -> bytes:
        data = self.rfile.read(length)
        if len(data) != length:
            raise _bad_request("요청 본문이 완전히 전송되지 않았습니다.")
        return data

    def _read_chunked(self) -> bytes:
        """청크별 크기와 전체 본문 크기를 모두 제한한다."""
        data = bytearray()

        while True:
            line = self.rfile.readline(8193)
            if len(line) > 8192 or not line.endswith(b"\r\n"):
                raise _bad_request("청크 헤더가 올바르지 않습니다.")

            size_text = line[:-2].split(b";", 1)[0].strip()
            if not re.fullmatch(rb"[0-9a-fA-F]+", size_text):
                raise _bad_request("청크 길이가 올바르지 않습니다.")

            size = int(size_text, 16)
            if size > MAX_BODY - len(data):
                raise _body_too_large()

            if size == 0:
                trailer_size = 0
                while True:
                    trailer = self.rfile.readline(8193)
                    trailer_size += len(trailer)
                    if (
                        len(trailer) > 8192
                        or trailer_size > 65536
                        or not trailer.endswith(b"\r\n")
                    ):
                        raise _bad_request("청크 종료 헤더가 올바르지 않습니다.")
                    if trailer == b"\r\n":
                        return bytes(data)

            data.extend(self._read_exact(size))
            if self._read_exact(2) != b"\r\n":
                raise _bad_request("청크 종료 구분자가 올바르지 않습니다.")

    def _read_body(self, length: int | None) -> bytes:
        if length is None:
            return self._read_chunked()
        if length == 0:
            return b""
        return self._read_exact(length)

    def _content_type(self) -> str:
        values = self.headers.get_all("Content-Type", [])
        if len(values) != 1:
            return ""
        return values[0].split(";", 1)[0].strip().lower()

    def _parse_body(self, path: str, raw: bytes):
        if path in _CSV_PATHS:
            if self._content_type() not in _CSV_CONTENT_TYPES:
                raise ApiError(
                    415,
                    "unsupported_media_type",
                    "지원하는 CSV 형식으로 전송하세요.",
                )
            if not raw:
                raise ApiError(
                    422,
                    "validation_error",
                    "CSV 내용이 비어 있습니다.",
                )
            return raw

        if self.command not in _JSON_METHODS or not raw:
            return {}

        if self._content_type() != "application/json":
            raise ApiError(
                415,
                "unsupported_media_type",
                "application/json 형식이 필요합니다.",
            )

        try:
            body = json.loads(
                raw.decode("utf-8"),
                parse_constant=_reject_json_constant,
            )
        except (ValueError, UnicodeError, RecursionError, OverflowError):
            raise ApiError(
                400,
                "invalid_json",
                "JSON 본문을 해석할 수 없습니다.",
            ) from None

        if not isinstance(body, dict):
            raise ApiError(
                400,
                "invalid_json",
                "JSON 본문은 객체여야 합니다.",
            )

        # 단독 서로게이트 등 UTF-8로 저장할 수 없는 문자열을 차단한다.
        try:
            json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (ValueError, UnicodeError, RecursionError, OverflowError):
            raise ApiError(
                400,
                "invalid_json",
                "JSON 본문에 올바르지 않은 값이 있습니다.",
            ) from None
        return body

    def _match_route(self, path: str):
        allowed = []
        for method, pattern, handler_name in _ROUTES:
            match = pattern.fullmatch(path)
            if match is None:
                continue
            allowed.append(method)
            if method == self.command:
                arguments = match.groupdict()
                if "id" in arguments:
                    arguments["id"] = _path_id(arguments["id"])
                return getattr(self, handler_name), arguments

        if allowed:
            raise _method_not_allowed(allowed)
        raise _not_found()

    def _serve_static(self, path: str):
        target = STATIC_FILES.get(path)
        if target is None:
            raise _not_found()
        if self.command not in ("GET", "HEAD"):
            raise _method_not_allowed(("GET", "HEAD"))

        filename, content_type = target
        try:
            data = (FRONTEND_DIR / filename).read_bytes()
        except OSError:
            raise _not_found() from None
        self._send_bytes(200, data, content_type)

    def _dispatch(self):
        self._guard_host()
        length = self._body_length()

        # URL을 파일 경로로 변환하거나 디코딩하지 않고 허용 경로와 직접 비교한다.
        try:
            parsed = urlsplit(self.path)
            if parsed.scheme or parsed.netloc or parsed.fragment:
                raise _not_found()
            path = parsed.path
            query_values = parse_qs(
                parsed.query,
                keep_blank_values=True,
                max_num_fields=256,
            )
        except ValueError:
            raise _bad_request("요청 경로 또는 쿼리가 올바르지 않습니다.") from None

        self._is_api = path == "/api" or path.startswith("/api/")
        query = {key: values[-1] for key, values in query_values.items()}

        if not self._is_api:
            if path not in STATIC_FILES:
                raise _not_found()
            if self.command not in ("GET", "HEAD"):
                raise _method_not_allowed(("GET", "HEAD"))
            self._read_body(length)
            self._serve_static(path)
            return

        handler, arguments = self._match_route(path)
        raw = self._read_body(length)
        body = self._parse_body(path, raw)

        # 요청마다 독립 연결을 사용하고 응답 전 저장을 완료한다.
        conn = db.connect(self.server.db_path)
        try:
            if self.command in _WRITE_METHODS:
                conn.execute("BEGIN IMMEDIATE")
            else:
                conn.execute("BEGIN")

            result = handler(conn, query, body, **arguments)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        if isinstance(result, _FileResponse):
            self._send_file(result)
        else:
            status, payload = result
            self._send_json(status, payload)

    def _handle(self, action):
        # 연결 재사용 시 직전 요청의 헤더 상태가 남지 않도록 초기화한다.
        self._error_headers = {}
        self._is_api = False

        try:
            action()
        except ApiError as exc:
            # 읽지 않은 요청 본문이 다음 요청으로 해석되지 않도록 종료한다.
            self.close_connection = True
            self._error_headers = exc.headers
            self._send_error(exc.status, exc.code, exc.message, exc.details)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True
        except Exception:
            self.close_connection = True
            traceback.print_exc()
            self._send_error(
                500,
                "internal_error",
                "서버 내부 오류가 발생했습니다.",
            )

    def do_GET(self):
        self._handle(lambda: self._dispatch())

    def do_HEAD(self):
        self._handle(lambda: self._dispatch())

    def do_POST(self):
        self._handle(lambda: self._dispatch())

    def do_PUT(self):
        self._handle(lambda: self._dispatch())

    def do_PATCH(self):
        self._handle(lambda: self._dispatch())

    def do_DELETE(self):
        self._handle(lambda: self._dispatch())

    def do_OPTIONS(self):
        self._handle(lambda: self._dispatch())

    def do_TRACE(self):
        self._handle(lambda: self._dispatch())

    def do_CONNECT(self):
        self._handle(lambda: self._dispatch())

    # ------------------------------------------------------------------
    # 서비스 상태, 샘플 데이터 및 개요
    # ------------------------------------------------------------------

    def _health(self, conn, query, body):
        return 200, {
            "ok": True,
            "version": VERSION,
            "time": db.now_kst(),
        }

    def _meta(self, conn, query, body):
        counts = {
            "skus": db.count_rows(conn, "skus"),
            "suppliers": db.count_rows(conn, "suppliers"),
            "channels": db.count_rows(conn, "channels"),
            "warehouses": db.count_rows(conn, "warehouses"),
            "sales_rows": db.count_rows(conn, "daily_sales"),
            "purchase_orders": db.count_rows(conn, "purchase_orders"),
            "alerts": db.count_rows(conn, "alerts"),
        }
        return 200, {
            "version": VERSION,
            "today": db.today_kst(),
            "seeded": counts["skus"] > 0,
            "counts": counts,
            "params": optimizer.saved_params(conn),
        }

    def _sample_seed(self, conn, query, body):
        result = sample_data.seed_sample_data(conn)
        if result["seeded"]:
            db.log_audit(
                conn,
                "api",
                "sample_seed",
                "data",
                "",
                f"skus={result['skus']}; sales_rows={result['sales_rows']}",
            )
        return 200, {"ok": True, **result}

    def _sample_reset(self, conn, query, body):
        result = sample_data.seed_sample_data(conn, force=True)
        db.log_audit(
            conn,
            "api",
            "sample_reset",
            "data",
            "",
            f"skus={result['skus']}; sales_rows={result['sales_rows']}",
        )
        return 200, {"ok": True, **result}

    def _overview(self, conn, query, body):
        params = _analysis_params(conn, query)
        analysis = optimizer.build_analysis(conn, params)
        payload = _pick(analysis, (
            "summary",
            "params",
            "abc_counts",
            "xyz_counts",
            "matrix",
            "generated_at",
            "end_date",
        ))
        payload["top_alerts"] = analysis["alerts"][:10]
        payload["top_rows"] = analysis["rows"][:12]
        return 200, payload

    # ------------------------------------------------------------------
    # 상품, 공급사, 채널 및 창고
    # ------------------------------------------------------------------

    def _sku_list(self, conn, query, body):
        items = db.list_skus(conn)
        return 200, {"items": items, "total": len(items)}

    def _sku_create(self, conn, query, body):
        data = _validate_sku(conn, body)
        try:
            sku = db.create_sku(conn, data)
        except (ValueError, sqlite3.IntegrityError) as exc:
            raise _sku_write_error(exc) from None

        sku_id = sku["id"]
        db.log_audit(conn, "api", "sku_create", "sku", str(sku_id))
        return 201, {"item": db.get_sku(conn, sku_id)}

    def _sku_detail(self, conn, query, body, id):
        sku = db.get_sku(conn, id)
        if sku is None:
            raise _not_found("SKU를 찾을 수 없습니다.")

        analysis = optimizer.build_analysis(conn, optimizer.saved_params(conn))
        row = next(
            (row for row in analysis["rows"] if row["sku_id"] == id),
            None,
        )
        return 200, {
            "item": sku,
            "series": db.get_sales_series(conn, id, 90),
            "inventory": db.get_latest_inventory(conn, id),
            "analysis": row,
        }

    def _sku_update(self, conn, query, body, id):
        if db.get_sku(conn, id) is None:
            raise _not_found("SKU를 찾을 수 없습니다.")

        data = _validate_sku(conn, body, partial=True)
        try:
            db.update_sku(conn, id, data)
        except KeyError:
            raise _not_found("SKU를 찾을 수 없습니다.") from None
        except (ValueError, sqlite3.IntegrityError) as exc:
            raise _sku_write_error(exc) from None

        db.log_audit(
            conn,
            "api",
            "sku_update",
            "sku",
            str(id),
            "fields=" + ",".join(sorted(data)),
        )
        return 200, {"item": db.get_sku(conn, id)}

    def _sku_delete(self, conn, query, body, id):
        if db.get_sku(conn, id) is None:
            raise _not_found("SKU를 찾을 수 없습니다.")
        try:
            db.delete_sku(conn, id)
        except KeyError:
            raise _not_found("SKU를 찾을 수 없습니다.") from None

        db.log_audit(conn, "api", "sku_delete", "sku", str(id))
        return 200, {"ok": True, "deleted": id}

    def _supplier_list(self, conn, query, body):
        return 200, {"items": db.list_suppliers(conn)}

    def _supplier_create(self, conn, query, body):
        data = _validate_supplier(body)
        try:
            supplier = db.create_supplier(conn, data)
        except (ValueError, sqlite3.IntegrityError):
            raise _field_error(
                "code",
                "공급업체 코드 또는 등록 정보를 확인하세요.",
            ) from None

        db.log_audit(
            conn,
            "api",
            "supplier_create",
            "supplier",
            str(supplier["id"]),
        )
        return 201, {"item": supplier}

    def _supplier_update(self, conn, query, body, id):
        if db.get_supplier(conn, id) is None:
            raise _not_found("공급업체를 찾을 수 없습니다.")

        data = _validate_supplier(body, partial=True)
        try:
            db.update_supplier(conn, id, data)
        except KeyError:
            raise _not_found("공급업체를 찾을 수 없습니다.") from None
        except (ValueError, sqlite3.IntegrityError):
            raise _field_error(
                "code",
                "공급업체 코드 또는 수정 정보를 확인하세요.",
            ) from None

        db.log_audit(
            conn,
            "api",
            "supplier_update",
            "supplier",
            str(id),
            "fields=" + ",".join(sorted(data)),
        )
        return 200, {"item": db.get_supplier(conn, id)}

    def _supplier_delete(self, conn, query, body, id):
        if db.get_supplier(conn, id) is None:
            raise _not_found("공급업체를 찾을 수 없습니다.")

        try:
            db.delete_supplier(conn, id)
        except KeyError:
            raise _not_found("공급업체를 찾을 수 없습니다.") from None
        except (ValueError, sqlite3.IntegrityError) as exc:
            if isinstance(exc, sqlite3.IntegrityError) or str(exc) == "referenced":
                raise ApiError(
                    409,
                    "supplier_in_use",
                    "이 공급업체를 사용하는 SKU가 있어 삭제할 수 없습니다.",
                ) from None
            raise

        db.log_audit(conn, "api", "supplier_delete", "supplier", str(id))
        return 200, {"ok": True, "deleted": id}

    def _channel_list(self, conn, query, body):
        return 200, {"items": db.list_channels(conn)}

    def _warehouse_list(self, conn, query, body):
        return 200, {"items": db.list_warehouses(conn)}

    # ------------------------------------------------------------------
    # 수요예측, 발주 최적화 및 ABC·XYZ 분석
    # ------------------------------------------------------------------

    def _forecast(self, conn, query, body):
        is_post = self.command == "POST"
        values = body if is_post else query
        horizon, method, service_level = _forecast_params(values, is_post)

        items = []
        mapes = []
        method_counts = {}

        for sku in db.list_skus(conn):
            series = [
                float(row["qty"])
                for row in db.get_sales_series(conn, sku["id"], 90)
            ]
            forecast = forecaster.forecast_series(
                series,
                horizon,
                method,
                7,
                service_level,
            )
            item = {
                "sku_id": sku["id"],
                **_pick(sku, _FORECAST_SKU_FIELDS),
                **_pick(forecast, _FORECAST_FIELDS),
                "forecast_total": forecast["total"],
                "history": forecast["history_tail"],
            }
            items.append(item)

            selected = forecast["method"]
            method_counts[selected] = method_counts.get(selected, 0) + 1
            if forecast["mape"] is not None:
                mapes.append(forecast["mape"])

        if is_post:
            db.log_audit(
                conn,
                "api",
                "forecast_run",
                "forecast",
                "",
                f"horizon={horizon}; method={method}",
            )

        return 200, {
            "params": {
                "horizon_days": horizon,
                "method": method,
                "service_level": service_level,
            },
            "generated_at": db.now_kst(),
            "items": items,
            "summary": {
                "sku_count": len(items),
                "avg_mape": round(sum(mapes) / len(mapes), 2) if mapes else None,
                "method_counts": method_counts,
            },
        }

    def _optimize(self, conn, query, body):
        if self.command == "POST":
            params = optimizer.normalize_params({
                **optimizer.saved_params(conn),
                **body,
            })
            analysis = optimizer.run_optimization(conn, params, actor="api")
            saved = analysis["alerts_saved"]
        else:
            params = _analysis_params(conn, query)
            analysis = optimizer.build_analysis(conn, params)
            saved = 0

        payload = _pick(analysis, _ANALYSIS_FIELDS)
        payload["alerts_saved"] = saved
        return 200, payload

    def _abcxyz(self, conn, query, body):
        analysis = optimizer.build_analysis(conn, optimizer.saved_params(conn))
        rows = analysis["rows"]

        # 분석 행에 비중이 없더라도 동일한 분류 함수로 산출한다.
        shares = {}
        if any(
            "value_share" not in row or "cumulative_share" not in row
            for row in rows
        ):
            classified = optimizer.classify_abc([
                {
                    "sku_id": row["sku_id"],
                    "annual_value": row["annual_value"],
                }
                for row in rows
            ])
            shares = {row["sku_id"]: row for row in classified}

        items = []
        for row in rows:
            item = _pick(row, _ABC_FIELDS)
            if row["sku_id"] in shares:
                share = shares[row["sku_id"]]
                item["value_share"] = share["value_share"]
                item["cumulative_share"] = share["cumulative_share"]
            items.append(item)

        return 200, {
            "items": items,
            "abc_counts": analysis["abc_counts"],
            "xyz_counts": analysis["xyz_counts"],
            "matrix": analysis["matrix"],
            "params": analysis["params"],
        }

    # ------------------------------------------------------------------
    # 저장된 재고 경보
    # ------------------------------------------------------------------

    def _alert_list(self, conn, query, body):
        severity = query.get("severity")
        acknowledged = None

        if severity is not None:
            severity = severity.upper()
            if severity not in optimizer.SEVERITY_ORDER:
                raise _bad_request("올바르지 않은 경보 심각도입니다.")

        if "acknowledged" in query:
            acknowledged = _parameter_number(
                query["acknowledged"],
                int,
                "acknowledged",
            )
            if acknowledged not in (0, 1):
                raise _bad_request("경보 확인 상태는 0 또는 1이어야 합니다.")

        items = db.list_alerts(conn, severity, acknowledged)
        return 200, {
            "items": items,
            "total": len(items),
            "unacknowledged": sum(1 for item in items if not item["acknowledged"]),
        }

    def _alert_ack(self, conn, query, body, id):
        acknowledged = _parameter_number(
            body.get("acknowledged", 1),
            int,
            "acknowledged",
        )
        if acknowledged not in (0, 1):
            raise _bad_request("경보 확인 상태는 0 또는 1이어야 합니다.")

        try:
            item = db.ack_alert(conn, id, acknowledged)
        except KeyError:
            raise _not_found("경보를 찾을 수 없습니다.") from None

        if not item or "sku_code" not in item:
            item = next(
                (row for row in db.list_alerts(conn) if row["id"] == id),
                None,
            )
            if item is None:
                raise _not_found("경보를 찾을 수 없습니다.")

        db.log_audit(
            conn,
            "api",
            "alert_ack",
            "alert",
            str(id),
            f"acknowledged={acknowledged}",
        )
        return 200, {"item": item}

    # ------------------------------------------------------------------
    # 발주서 생성, 조회, 상태 전이 및 삭제
    # ------------------------------------------------------------------

    def _po_list(self, conn, query, body):
        items = db.list_purchase_orders(conn)
        return 200, {"items": items, "total": len(items)}

    def _po_detail(self, conn, query, body, id):
        return 200, {"item": _load_po(conn, id)}

    def _po_create(self, conn, query, body):
        supplier_id, items = _validate_po(conn, body)
        try:
            po = db.create_purchase_order(
                conn,
                supplier_id,
                items,
                order_date=body.get("order_date"),
                expected_date=body.get("expected_date"),
                note=str(body.get("note") or ""),
            )
        except (ValueError, KeyError, sqlite3.IntegrityError, OverflowError):
            raise _field_error(
                "items",
                "공급업체와 발주 품목 정보를 확인하세요.",
            ) from None

        db.log_audit(
            conn,
            "api",
            "po_create",
            "purchase_order",
            po["po_number"],
            f"items={len(items)}; cost={po['total_cost']}",
        )
        return 201, {"item": po}

    def _po_generate(self, conn, query, body):
        supplier_id = body.get("supplier_id")
        params = body.get("params")

        if supplier_id is not None and not _valid_id(supplier_id):
            raise _field_error(
                "supplier_id",
                "공급업체 식별자를 정수로 입력하세요.",
            )

        if params is not None and not isinstance(params, dict):
            raise _field_error("params", "최적화 설정은 객체여야 합니다.")

        pos = optimizer.create_draft_pos(
            conn,
            params=params,
            supplier_id=supplier_id,
            actor="api",
        )
        created = len(pos)
        if not created:
            return 200, {
                "items": [],
                "created": 0,
                "total_cost": 0.0,
                "message": "발주 제안이 없습니다.",
            }

        return 201, {
            "items": pos,
            "created": created,
            "total_cost": round(sum(po["total_cost"] for po in pos), 2),
        }

    def _po_status(self, conn, query, body, id):
        new_status = body.get("status")
        if not isinstance(new_status, str) or new_status not in _PO_STATUSES:
            raise _field_error("status", "올바르지 않은 발주 상태입니다.")

        po = _load_po(conn, id)
        old_status = po["status"]

        try:
            db.update_purchase_order_status(conn, id, new_status)
        except KeyError:
            raise _not_found("발주서를 찾을 수 없습니다.") from None
        except ValueError as exc:
            if str(exc) == "invalid_transition":
                raise ApiError(
                    409,
                    "invalid_transition",
                    "현재 상태에서 허용되지 않는 전이입니다.",
                ) from None
            raise

        db.log_audit(
            conn,
            "api",
            "po_status",
            "purchase_order",
            po["po_number"],
            f"{old_status}->{new_status}",
        )
        return 200, {"item": _load_po(conn, id)}

    def _po_delete(self, conn, query, body, id):
        po = _load_po(conn, id)
        try:
            db.delete_purchase_order(conn, id)
        except KeyError:
            raise _not_found("발주서를 찾을 수 없습니다.") from None
        except ValueError as exc:
            if str(exc) == "not_draft":
                raise ApiError(
                    409,
                    "not_draft",
                    "초안 상태의 발주서만 삭제할 수 있습니다.",
                ) from None
            raise

        db.log_audit(
            conn,
            "api",
            "po_delete",
            "purchase_order",
            po["po_number"],
        )
        return 200, {"ok": True, "deleted": id}

    # ------------------------------------------------------------------
    # 분석 보고서 및 발주서 내보내기
    # ------------------------------------------------------------------

    def _export(self, conn, query, body, filename):
        analysis = optimizer.build_analysis(conn, optimizer.saved_params(conn))

        if filename == "workbook.xlsx":
            analysis["purchase_orders"] = db.list_purchase_orders(conn)
            data = exporter.workbook_xlsx(analysis)
            content_type = _XLSX_TYPE
        else:
            writers = {
                "forecast.csv": exporter.forecast_csv,
                "orders.csv": exporter.orders_csv,
                "alerts.csv": exporter.alerts_csv,
                "inventory.csv": exporter.inventory_csv,
            }
            data = writers[filename](analysis)
            content_type = _CSV_TYPE

        return _FileResponse(data, content_type, f"stockpilot_{filename}")

    def _po_export(self, conn, query, body, id, format):
        po = _load_po(conn, id)
        filename = f"{po['po_number']}.{format}"

        if format == "html":
            return _FileResponse(
                exporter.render_po_html(po).encode("utf-8"),
                _HTML_TYPE,
                filename,
                inline=True,
            )
        if format == "xlsx":
            return _FileResponse(exporter.po_xlsx(po), _XLSX_TYPE, filename)
        return _FileResponse(exporter.po_csv(po), _CSV_TYPE, filename)

    # ------------------------------------------------------------------
    # 판매 및 재고 CSV 업로드
    # ------------------------------------------------------------------

    def _import_sales(self, conn, query, body):
        parsed = parsers.parse_sales_csv(body)
        rows = parsed["rows"]
        errors = list(parsed["errors"])
        inserted = 0
        updated = 0
        created_skus = []
        created_channels = []
        sku_cache = {}
        channel_cache = {}

        for index, row in enumerate(rows):
            code = row["sku_code"]
            if not 0 <= row["qty"] <= _MAX_SQLITE_INTEGER:
                errors.append({
                    "row": index + 2,
                    "field": "qty",
                    "message": "판매 수량이 허용 범위를 벗어났습니다.",
                })
                continue

            if code not in sku_cache:
                sku = db.get_sku_by_code(conn, code)
                if sku is None:
                    try:
                        sku = db.create_sku(conn, {
                            "sku_code": code,
                            "name": row.get("sku_name") or code,
                            "category": "미분류",
                            "supplier_id": None,
                            "unit_cost": 0.0,
                            "unit_price": 0.0,
                        })
                        created_skus.append(code)
                    except ValueError as exc:
                        if str(exc) != "duplicate_sku_code":
                            raise
                        sku = db.get_sku_by_code(conn, code)
                        if sku is None:
                            raise
                sku_cache[code] = sku

            sku = sku_cache[code]
            channel_name = row.get("channel") or "미분류"

            if channel_name not in channel_cache:
                existing = conn.execute(
                    "SELECT id FROM channels WHERE lower(name) = lower(?)",
                    (channel_name,),
                ).fetchone()
                channel = db.get_or_create_channel(conn, channel_name)
                channel_cache[channel_name] = channel
                if existing is None:
                    created_channels.append(channel["name"])

            channel = channel_cache[channel_name]
            key = (sku["id"], channel["id"], row["sale_date"])
            existing = conn.execute(
                """
                SELECT 1 FROM daily_sales
                WHERE sku_id = ? AND channel_id = ? AND sale_date = ?
                """,
                key,
            ).fetchone()

            db.upsert_daily_sales(
                conn,
                sku["id"],
                channel["id"],
                row["sale_date"],
                row["qty"],
                row.get("revenue", 0.0),
            )
            if existing is None:
                inserted += 1
            else:
                updated += 1

        db.log_audit(
            conn,
            "api",
            "import_sales",
            "daily_sales",
            "",
            f"rows={len(rows)}; inserted={inserted}; "
            f"updated={updated}; errors={len(errors)}",
        )
        return 200, {
            "ok": True,
            "encoding": parsed["encoding"],
            "total_rows": parsed["total_rows"],
            "inserted": inserted,
            "updated": updated,
            "errors": errors,
            "created_skus": list(dict.fromkeys(created_skus)),
            "created_channels": list(dict.fromkeys(created_channels)),
            "header_map": parsed["header_map"],
        }

    def _import_inventory(self, conn, query, body):
        parsed = parsers.parse_inventory_csv(body)
        rows = parsed["rows"]
        errors = list(parsed["errors"])
        inserted = 0
        updated = 0
        sku_cache = {}
        warehouse_cache = {}

        for index, row in enumerate(rows):
            code = row["sku_code"]
            if code not in sku_cache:
                sku_cache[code] = db.get_sku_by_code(conn, code)
            sku = sku_cache[code]

            if sku is None:
                errors.append({
                    "row": index + 2,
                    "field": "sku_code",
                    "message": f"알 수 없는 SKU: {code}",
                })
                continue

            invalid_quantity = False
            for field in ("on_hand", "on_order"):
                if not 0 <= row[field] <= _MAX_SQLITE_INTEGER:
                    errors.append({
                        "row": index + 2,
                        "field": field,
                        "message": "재고 수량이 허용 범위를 벗어났습니다.",
                    })
                    invalid_quantity = True
            if invalid_quantity:
                continue

            warehouse_name = row.get("warehouse") or "기본창고"
            if warehouse_name not in warehouse_cache:
                warehouse_cache[warehouse_name] = db.get_or_create_warehouse(
                    conn,
                    warehouse_name,
                )
            warehouse = warehouse_cache[warehouse_name]

            key = (sku["id"], warehouse["id"], row["snapshot_date"])
            existing = conn.execute(
                """
                SELECT 1 FROM inventory_snapshots
                WHERE sku_id = ? AND warehouse_id = ? AND snapshot_date = ?
                """,
                key,
            ).fetchone()

            db.upsert_inventory_snapshot(
                conn,
                sku["id"],
                warehouse["id"],
                row["snapshot_date"],
                row["on_hand"],
                row["on_order"],
            )
            if existing is None:
                inserted += 1
            else:
                updated += 1

        db.log_audit(
            conn,
            "api",
            "import_inventory",
            "inventory_snapshots",
            "",
            f"rows={len(rows)}; inserted={inserted}; "
            f"updated={updated}; errors={len(errors)}",
        )
        return 200, {
            "ok": True,
            "encoding": parsed["encoding"],
            "total_rows": parsed["total_rows"],
            "inserted": inserted,
            "updated": updated,
            "errors": errors,
            "header_map": parsed["header_map"],
        }

    # ------------------------------------------------------------------
    # 감사 로그 및 업로드 샘플
    # ------------------------------------------------------------------

    def _audit(self, conn, query, body):
        limit = _parameter_number(query.get("limit", 100), int, "limit")
        limit = max(1, min(500, limit))
        return 200, {"items": db.list_audit(conn, limit)}

    def _sample_csv(self, conn, query, body, kind):
        if kind == "sales":
            data = sample_data.sample_sales_csv_bytes()
        else:
            data = sample_data.sample_inventory_csv_bytes()

        return _FileResponse(
            data,
            _CSV_TYPE,
            f"stockpilot_sample_{kind}.csv",
        )


class _IPv6ThreadingHTTPServer(ThreadingHTTPServer):
    """IPv6 루프백 주소에 바인딩하기 위한 서버."""

    address_family = socket.AF_INET6
    allow_reuse_address = True
    daemon_threads = True


def make_server(
    host: str = "127.0.0.1",
    port: int = 8796,
    db_path: str = "stockpilot.db",
) -> ThreadingHTTPServer:
    """데이터베이스를 초기화하고 루프백 전용 서버를 생성한다."""
    if host not in _ALLOWED_HOSTS:
        raise ValueError("루프백 주소(127.0.0.1)에서만 실행할 수 있습니다.")

    conn = db.init_db(db_path)
    try:
        conn.commit()
    finally:
        conn.close()

    if host == "::1":
        srv = _IPv6ThreadingHTTPServer((host, port), Handler)
    else:
        srv = ThreadingHTTPServer((host, port), Handler)

    srv.db_path = db_path
    srv.daemon_threads = True
    srv.allow_reuse_address = True
    return srv


def main(argv=None):
    """명령행 인자와 환경변수를 읽어 로컬 서버를 실행한다."""
    parser = argparse.ArgumentParser(
        description="StockPilot 재고 예측·발주 최적화 서버",
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("STOCKPILOT_HOST", "127.0.0.1"),
        help="루프백 호스트 주소",
    )
    try:
        default_port = int(os.environ.get("STOCKPILOT_PORT", "8796"))
    except ValueError:
        parser.error("기본 포트는 정수여야 합니다.")

    parser.add_argument(
        "--port",
        type=int,
        default=default_port,
        help="HTTP 서버 포트",
    )
    parser.add_argument(
        "--db",
        default=os.environ.get("STOCKPILOT_DB", "stockpilot.db"),
        help="SQLite 데이터베이스 파일",
    )
    args = parser.parse_args(argv)

    if args.host not in _ALLOWED_HOSTS:
        print(
            "루프백 주소(127.0.0.1)에서만 실행할 수 있습니다.",
            file=sys.stderr,
        )
        sys.exit(2)

    if not 0 <= args.port <= 65535:
        parser.error("포트는 0 이상 65535 이하의 정수여야 합니다.")

    srv = make_server(args.host, args.port, args.db)
    display_host = "[::1]" if args.host == "::1" else args.host
    actual_port = srv.server_address[1]

    print(
        f"StockPilot v{VERSION} 서버 실행 중: http://{display_host}:{actual_port}",
        flush=True,
    )

    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
