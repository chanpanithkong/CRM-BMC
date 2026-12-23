from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status


class AppException(HTTPException):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        message_km: Optional[str] = None,
        details: Optional[Any] = None,
    ):
        self.code = code
        self.message = message
        self.message_km = message_km or message
        self.details = details
        super().__init__(
            status_code=status_code,
            detail={
                "success": False,
                "error": {
                    "code": code,
                    "message": message,
                    "message_km": self.message_km,
                    "details": details,
                },
            },
        )


def unauthorized(code: str = "ERR_TOKEN_EXPIRED", message: str = "Authentication required") -> AppException:
    return AppException(status.HTTP_401_UNAUTHORIZED, code, message, "តម្រូវឱ្យផ្ទៀងផ្ទាត់អត្តសញ្ញាណ")


def forbidden(message: str = "Insufficient permissions for this action", code: str = "ERR_PERMISSION_DENIED") -> AppException:
    return AppException(
        status.HTTP_403_FORBIDDEN,
        code,
        message,
        "អ្នកមិនមានសិទ្ធិគ្រប់គ្រាន់សម្រាប់ប្រតិបត្តិការនេះទេ",
    )


def not_found(resource: str = "Resource") -> AppException:
    return AppException(
        status.HTTP_404_NOT_FOUND,
        "ERR_RESOURCE_NOT_FOUND",
        f"{resource} not found",
        f"រកមិនឃើញ {resource}",
    )


def conflict(code: str, message: str, message_km: Optional[str] = None, details: Any = None) -> AppException:
    return AppException(status.HTTP_409_CONFLICT, code, message, message_km, details)


def unprocessable(code: str, message: str, message_km: Optional[str] = None, details: Optional[List[Dict[str, Any]]] = None) -> AppException:
    return AppException(422, code, message, message_km, details)


def rate_limited(retry_after: int = 60) -> AppException:
    exc = AppException(429, "RATE_LIMITED", "Too many requests. Please wait and try again.", "សំណើច្រើនពេក។ សូមរង់ចាំ ហើយព្យាយាមម្តងទៀត។")
    exc.headers = {"Retry-After": str(retry_after)}
    return exc


def field_error(field: str, message: str, code: str = "ERR_VALIDATION_FAILED", message_km: Optional[str] = None) -> AppException:
    return unprocessable(code, message, message_km or "ទិន្នន័យបញ្ចូលមិនត្រឹមត្រូវ", [{"field": field, "message_en": message}])


def stale_version(current: int) -> AppException:
    return conflict(
        "STALE_VERSION",
        "This record was changed by someone else. Reload it and review before saving.",
        "កំណត់ត្រានេះត្រូវបានកែប្រែដោយអ្នកផ្សេង។ សូមផ្ទុកឡើងវិញ។",
        {"current_version": current},
    )
