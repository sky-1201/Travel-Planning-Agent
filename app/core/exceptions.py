"""业务异常与错误码体系，对齐 API接口文档.md 第二节。

错误码分段：
  1xxx 通用错误
  2xxx 业务错误
  3xxx 引擎错误
  4xxx 外部依赖错误
"""

from typing import Any


class AppError(Exception):
    """业务异常基类。"""

    def __init__(
        self,
        code: int,
        message: str,
        http_status: int = 400,
        details: dict[str, Any] | None = None,
    ):
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details or {}
        super().__init__(message)


# ============ 通用错误 1xxx ============
class ParamError(AppError):
    def __init__(self, message: str = "参数错误", details=None):
        super().__init__(1001, message, 400, details)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "未授权"):
        super().__init__(1002, message, 401)


class NotFoundError(AppError):
    def __init__(self, message: str = "资源不存在"):
        super().__init__(1003, message, 404)


class RateLimitError(AppError):
    def __init__(self, message: str = "请求过于频繁"):
        super().__init__(1004, message, 429)


class InternalError(AppError):
    def __init__(self, message: str = "内部错误"):
        super().__init__(1005, message, 500)


# ============ 业务错误 2xxx ============
class RequirementIncompleteError(AppError):
    def __init__(self, message: str = "需求信息不完整", details=None):
        super().__init__(2001, message, 400, details)


class TripNotFoundError(AppError):
    def __init__(self, message: str = "行程不存在"):
        super().__init__(2002, message, 404)


class TripForbiddenError(AppError):
    def __init__(self, message: str = "无权限操作该行程"):
        super().__init__(2003, message, 403)


class VersionNotFoundError(AppError):
    def __init__(self, message: str = "行程版本不存在"):
        super().__init__(2004, message, 404)


# ============ 引擎错误 3xxx ============
class NoSolutionError(AppError):
    def __init__(self, message: str = "无可行方案", details=None):
        super().__init__(3001, message, 422, details)


class SolverTimeoutError(AppError):
    def __init__(self, message: str = "求解超时"):
        super().__init__(3002, message, 422)


class ValidationFailedError(AppError):
    def __init__(self, message: str = "可行性校验失败", details=None):
        super().__init__(3003, message, 422, details)


class InsufficientCandidatesError(AppError):
    def __init__(self, message: str = "候选景点不足"):
        super().__init__(3004, message, 422)


# ============ 外部依赖错误 4xxx ============
class AmapAPIError(AppError):
    def __init__(self, message: str = "高德 API 调用失败", details=None):
        super().__init__(4001, message, 502, details)


class QweatherAPIError(AppError):
    def __init__(self, message: str = "和风天气 API 调用失败", details=None):
        super().__init__(4002, message, 502, details)


class LLMError(AppError):
    def __init__(self, message: str = "LLM 调用失败", details=None):
        super().__init__(4003, message, 502, details)


class MCPToolError(AppError):
    def __init__(self, message: str = "MCP 工具调用失败"):
        super().__init__(4004, message, 502)
