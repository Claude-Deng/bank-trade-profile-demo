"""Trilingual messages for the customer-service API.

The product requirement is that every user-facing string supports zh / en / vi.
Exceptions still carry a single ``detail`` string; one handler translates it at
the HTTP boundary, so no endpoint has to know about languages.

Unknown strings pass through unchanged — translation must never hide an error.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

LANGS = ("zh", "en", "vi")

MESSAGES: Dict[str, Dict[str, str]] = {
    "验证链接无效或已使用": {
        "en": "This verification link is invalid or has already been used.",
        "vi": "Liên kết xác minh không hợp lệ hoặc đã được sử dụng.",
    },
    "验证链接已过期，请重新发送": {
        "en": "This verification link has expired. Please request a new one.",
        "vi": "Liên kết xác minh đã hết hạn. Vui lòng yêu cầu liên kết mới.",
    },
    "未登录或会话已过期": {
        "en": "Not signed in, or the session has expired.",
        "vi": "Chưa đăng nhập hoặc phiên đã hết hạn.",
    },
    "邮箱或密码不正确": {
        "en": "Email or password is incorrect.",
        "vi": "Email hoặc mật khẩu không đúng.",
    },
    "账户不存在": {"en": "Account not found.", "vi": "Không tìm thấy tài khoản."},
    "邮箱尚未验证，请先完成邮箱验证": {
        "en": "Email is not verified yet. Please verify it first.",
        "vi": "Email chưa được xác minh. Vui lòng xác minh trước.",
    },
    "账户已停用，请联系客户服务": {
        "en": "This account is disabled. Please contact customer service.",
        "vi": "Tài khoản đã bị vô hiệu hóa. Vui lòng liên hệ bộ phận khách hàng.",
    },
    "账户已停用": {"en": "This account is disabled.", "vi": "Tài khoản đã bị vô hiệu hóa."},
    "CSRF 校验失败，请刷新页面后重试": {
        "en": "Security check failed. Please refresh the page and try again.",
        "vi": "Kiểm tra bảo mật thất bại. Vui lòng tải lại trang và thử lại.",
    },
    "文件不存在": {"en": "File not found.", "vi": "Không tìm thấy tệp."},
    "需求不存在": {"en": "Request not found.", "vi": "Không tìm thấy yêu cầu."},
    "该邮箱已注册": {"en": "This email is already registered.", "vi": "Email này đã được đăng ký."},
    "查询类型必须是 enterprise 或 industry": {
        "en": "Request type must be enterprise or industry.",
        "vi": "Loại yêu cầu phải là enterprise hoặc industry.",
    },
    "单次需求最多 200 家企业": {
        "en": "A single request can include at most 200 companies.",
        "vi": "Mỗi yêu cầu tối đa 200 doanh nghiệp.",
    },
    "两次输入的密码不一致": {"en": "The two passwords do not match.", "vi": "Hai mật khẩu không khớp."},
    "期望交付日期格式应为 YYYY-MM-DD": {
        "en": "Expected delivery date must be YYYY-MM-DD.",
        "vi": "Ngày mong muốn phải có định dạng YYYY-MM-DD.",
    },
    "企业列表格式不正确": {"en": "The company list is malformed.", "vi": "Danh sách doanh nghiệp không hợp lệ."},
    "企业名称不能为空": {"en": "Company name is required.", "vi": "Tên doanh nghiệp không được để trống."},
    "企业名称或注册号过长": {
        "en": "Company name or registration number is too long.",
        "vi": "Tên doanh nghiệp hoặc số đăng ký quá dài.",
    },
    "请填写国家或地区": {"en": "Please provide a country or region.", "vi": "Vui lòng nhập quốc gia hoặc khu vực."},
    "请选择国家或地区": {"en": "Please select a country or region.", "vi": "Vui lòng chọn quốc gia hoặc khu vực."},
    "请选择行业": {"en": "Please select an industry.", "vi": "Vui lòng chọn ngành."},
    "请至少添加一家企业": {"en": "Please add at least one company.", "vi": "Vui lòng thêm ít nhất một doanh nghiệp."},
    "筛选条件格式不正确": {"en": "The filter format is invalid.", "vi": "Định dạng bộ lọc không hợp lệ."},
    "邮箱格式不正确": {"en": "Email format is invalid.", "vi": "Định dạng email không hợp lệ."},
    "请至少选择一个数据维度": {
        "en": "Please select at least one data dimension.",
        "vi": "Vui lòng chọn ít nhất một chiều dữ liệu.",
    },
    "尝试次数过多，请稍后再试": {
        "en": "Too many attempts. Please try again later.",
        "vi": "Quá nhiều lần thử. Vui lòng thử lại sau.",
    },
    "尝试次数过多，账户已临时锁定": {
        "en": "Too many attempts. The account is temporarily locked.",
        "vi": "Quá nhiều lần thử. Tài khoản tạm thời bị khóa.",
    },
    "尝试次数过多，账户暂时锁定，请稍后再试": {
        "en": "Too many attempts. The account is temporarily locked; try again later.",
        "vi": "Quá nhiều lần thử. Tài khoản tạm thời bị khóa, vui lòng thử lại sau.",
    },
    "操作过于频繁，请稍后再试": {
        "en": "Too many requests. Please slow down and try again later.",
        "vi": "Quá nhiều yêu cầu. Vui lòng thử lại sau.",
    },
    "需求编号生成失败，请重试": {
        "en": "Could not allocate a request number. Please retry.",
        "vi": "Không thể tạo số yêu cầu. Vui lòng thử lại.",
    },
    "验证邮件发送失败，请稍后再试": {
        "en": "Could not send the verification email. Please try again later.",
        "vi": "Không gửi được email xác minh. Vui lòng thử lại sau.",
    },
    "邮件服务尚未配置，无法发送验证邮件": {
        "en": "Email service is not configured, so the verification email cannot be sent.",
        "vi": "Dịch vụ email chưa được cấu hình nên không thể gửi email xác minh.",
    },
    "邮件服务尚未配置，暂时无法完成注册，请联系管理员": {
        "en": "Email service is not configured; registration cannot be completed. Please contact the administrator.",
        "vi": "Dịch vụ email chưa được cấu hình; không thể hoàn tất đăng ký. Vui lòng liên hệ quản trị viên.",
    },
    "非法文件路径": {"en": "Illegal file path.", "vi": "Đường dẫn tệp không hợp lệ."},
    "文件内容与扩展名不匹配": {
        "en": "File content does not match its extension.",
        "vi": "Nội dung tệp không khớp với phần mở rộng.",
    },
    "文件为空": {"en": "The file is empty.", "vi": "Tệp trống."},
    "未找到数据": {"en": "No data found.", "vi": "Không có dữ liệu."},
}

# Prefix rules for messages that interpolate values.
PREFIXES: List[Tuple[str, Dict[str, str]]] = [
    ("未知数据模块: ", {"en": "Unknown data module: ", "vi": "Mô-đun dữ liệu không xác định: "}),
    ("模块 ", {"en": "Module ", "vi": "Mô-đun "}),
    ("文件超过 ", {"en": "File exceeds ", "vi": "Tệp vượt quá "}),
    ("不支持的文件类型: ", {"en": "Unsupported file type: ", "vi": "Loại tệp không được hỗ trợ: "}),
]


def normalize_lang(value: str | None) -> str:
    raw = (value or "").split(",")[0].split(";")[0].strip().lower()
    if raw.startswith("en"):
        return "en"
    if raw.startswith("vi"):
        return "vi"
    return "zh"


def lang_from_request(request) -> str:
    try:
        query_lang = request.query_params.get("lang")
    except Exception:
        query_lang = None
    if query_lang:
        return normalize_lang(query_lang)
    header = ""
    try:
        header = request.headers.get("accept-language", "")
    except Exception:
        header = ""
    return normalize_lang(header)


def translate(text: str, lang: str) -> str:
    if lang == "zh" or not text:
        return text
    hit = MESSAGES.get(text)
    if hit:
        return hit.get(lang) or text
    for prefix, packs in PREFIXES:
        if text.startswith(prefix):
            rest = text[len(prefix):]
            # "模块 x 的字段不能为空" / "模块 x 中不存在字段: y"
            if prefix == "模块 " and lang in ("en", "vi"):
                if " 的字段不能为空" in rest:
                    mod = rest.split(" 的字段不能为空")[0]
                    if lang == "en":
                        return f"Module {mod} needs at least one field."
                    return f"Mô-đun {mod} cần ít nhất một trường."
                if " 中不存在字段: " in rest:
                    mod, field = rest.split(" 中不存在字段: ", 1)
                    if lang == "en":
                        return f"Field {field} does not exist in module {mod}."
                    return f"Trường {field} không tồn tại trong mô-đun {mod}."
            return (packs.get(lang) or prefix) + rest
    # generic "xxx 不能为空"
    if text.endswith(" 不能为空") and lang in ("en", "vi"):
        field = text[:-len(" 不能为空")]
        return f"{field} is required." if lang == "en" else f"{field} không được để trống."
    return text
