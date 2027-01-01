"""Đổi lỗi của Git thành câu nói cho người dùng biết cần làm gì."""

from __future__ import annotations

from ..githost import GitHostError

SIGN_IN_AGAIN = (
    "Token Git của bạn đã hết hạn hoặc bị thu hồi, nhập token mới ở trang Tài khoản của tôi"
)
UNSTABLE = "Git không trả lời ổn định, thử lại sau ít phút"


def explain(exc: GitHostError, doing: str) -> str:
    if exc.status is None and exc.plain:
        return str(exc)
    if exc.status == 403:
        need = f". Token cần thêm quyền {exc.missing}" if exc.missing else ""
        return f"Token hoặc tài khoản Git của bạn thiếu quyền {doing}{need}"
    known = {
        400: f"Git từ chối yêu cầu {doing}. Kiểm lại nhánh gốc của dự án",
        401: SIGN_IN_AGAIN,
        404: "Không thấy kho hoặc nhánh gốc bằng token của bạn. "
        "Kiểm lại tên kho, hoặc token chưa gồm kho này",
        409: f"Git từ chối yêu cầu {doing} vì trạng thái đã đổi, thử lại",
        422: f"Git từ chối yêu cầu {doing}. Kiểm lại nhánh gốc của dự án",
    }
    return known.get(exc.status or 0, UNSTABLE)
