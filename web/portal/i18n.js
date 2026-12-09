/* GEI Customer Portal — trilingual UI (zh / en / vi).
 *
 * Chinese source strings are the keys so the dictionaries stay readable next to
 * the templates.  Anything missing falls back to the Chinese source, never to a
 * blank label.
 */
(function () {
  var DICT = {
    "这些文件尚未上传成功。刷新后原始文件无法恢复，请重新选择它们；已成功的附件不会重复。": {
      en: "These files have not been uploaded. After a refresh the original selection cannot be restored — please pick them again; files that already succeeded are not duplicated.",
      vi: "Các tệp này chưa được tải lên. Sau khi làm mới, lựa chọn gốc không thể khôi phục — vui lòng chọn lại; tệp đã thành công sẽ không bị nhân đôi."
    },

    "需求已创建，编号": {
      en: "Request created. Number:",
      vi: "Đã tạo yêu cầu. Mã:"
    },
    "附件正在上传，失败不会影响需求本身。": {
      en: "Attachments are uploading; a failure does not affect the request itself.",
      vi: "Tệp đang được tải lên; lỗi tải tệp không ảnh hưởng đến yêu cầu."
    },
    "全部附件已上传。": {
      en: "All attachments uploaded.",
      vi: "Đã tải lên tất cả tệp."
    },
    "以下附件上传失败：": {
      en: "These attachments failed to upload:",
      vi: "Các tệp sau tải lên thất bại:"
    },
    "需求已创建成功，请在此页重新上传缺失附件；已成功的附件不会重复。": {
      en: "The request was created. Re-upload the missing attachments here; files that already succeeded are not duplicated.",
      vi: "Yêu cầu đã được tạo. Hãy tải lại các tệp còn thiếu tại đây; tệp đã thành công sẽ không bị nhân đôi."
    },
    "重新上传": {
      en: "Upload again",
      vi: "Tải lên lại"
    },
    "浏览器无法可靠保存附件状态，本次上传尚未开始，请处理浏览器存储问题后重试。": {
      en: "The browser cannot reliably store the attachment state, so no upload was started. Fix browser storage and try again.",
      vi: "Trình duyệt không lưu trạng thái tệp một cách đáng tin cậy nên chưa bắt đầu tải lên. Hãy xử lý dung lượng lưu trữ rồi thử lại."
    },
    "浏览器无法保存或读取附件状态，当前无法确认附件是否全部上传。": {
      en: "This browser cannot save or read the attachment state, so completion cannot be confirmed.",
      vi: "Trình duyệt không lưu hoặc đọc được trạng thái tệp, nên chưa thể xác nhận đã tải lên đầy đủ."
    },
    "请以服务端文件列表为准核对；需要补传时请重新选择文件。": {
      en: "Verify against the server file list; reselect files if anything still needs uploading.",
      vi: "Hãy đối chiếu danh sách tệp trên máy chủ; chọn lại tệp nếu còn thiếu."
    },
    "以下附件尚未确认上传成功：": {
      en: "These attachments are not confirmed as uploaded:",
      vi: "Các tệp sau chưa được xác nhận tải lên:"
    },
    "无法确认（缺少内容指纹）": {
      en: "cannot be confirmed (no content fingerprint)",
      vi: "không thể xác nhận (thiếu dấu vân tay nội dung)"
    },
    "这些文件仍需补传。刷新后原始文件无法恢复，请重新选择它们；已成功的附件不会重复。": {
      en: "These files still need uploading. After a refresh the original selection cannot be restored, so reselect them; successful attachments are not duplicated.",
      vi: "Các tệp này vẫn cần tải lên. Sau khi tải lại trang không thể khôi phục lựa chọn ban đầu, hãy chọn lại; tệp đã thành công không bị nhân đôi."
    },

    "账户状态": {
      en: "Account status",
      vi: "Trạng thái tài khoản"
    },
    "联系电话": {
      en: "Phone",
      vi: "Điện thoại"
    },
    "保存资料": {
      en: "Save changes",
      vi: "Lưu thay đổi"
    },
    "资料已保存。": {
      en: "Changes saved.",
      vi: "Đã lưu thay đổi."
    },
    "已验证": {
      en: "Verified",
      vi: "Đã xác minh"
    },
    "未验证": {
      en: "Unverified",
      vi: "Chưa xác minh"
    },
    "第二阶段范围：客户账户、邮箱验证、需求提交、附件与客户隔离。": {
      en: "Phase 2 scope: customer accounts, email verification, request submission, attachments and customer isolation.",
      vi: "Phạm vi giai đoạn 2: tài khoản khách hàng, xác minh email, gửi yêu cầu, tệp đính kèm và cách ly khách hàng."
    },

    "邮箱尚未验证。请查收验证邮件，或": {
      en: "Email not verified. Check your inbox, or",
      vi: "Email chưa xác minh. Kiểm tra hộp thư hoặc"
    },
    "返回入口总览": {
      en: "Back to workspaces",
      vi: "Về danh sách lối vào"
    },
    "联系人姓名 *": {
      en: "Contact name *",
      vi: "Tên người liên hệ *"
    },
    "工作邮箱 *": {
      en: "Work email *",
      vi: "Email công việc *"
    },
    "公司名称 *": {
      en: "Company name *",
      vi: "Tên công ty *"
    },
    "联系电话（可选）": {
      en: "Phone (optional)",
      vi: "Điện thoại (không bắt buộc)"
    },
    "国家或地区 *": {
      en: "Country or region *",
      vi: "Quốc gia hoặc khu vực *"
    },
    "密码 *": {
      en: "Password *",
      vi: "Mật khẩu *"
    },
    "至少 10 位，包含大写、小写、数字、符号中的至少三类。": {
      en: "At least 10 characters with three of: upper case, lower case, digit, symbol.",
      vi: "Ít nhất 10 ký tự, gồm 3 trong 4: chữ hoa, chữ thường, số, ký hiệu."
    },
    "确认密码 *": {
      en: "Confirm password *",
      vi: "Xác nhận mật khẩu *"
    },
    "注册": {
      en: "Create account",
      vi: "Đăng ký"
    },
    "已有账户？": {
      en: "Already have an account? ",
      vi: "Đã có tài khoản? "
    },
    "直接登录": {
      en: "Sign in",
      vi: "Đăng nhập"
    },
    "重新发送验证邮件": {
      en: "resend the verification email",
      vi: "gửi lại email xác minh"
    },
    "邮箱或密码不正确。": {
      en: "Email or password is incorrect.",
      vi: "Email hoặc mật khẩu không đúng."
    },

    "示例：企业名单格式": {
      en: "Format: Company name | Registration no. (one per line, up to 200)",
      vi: "Định dạng: Tên công ty | Mã đăng ký (mỗi dòng một công ty, tối đa 200)"
    },
    "五步完成：选择类型 → 查询对象 → 数据维度 → 补充要求 → 检查提交。": {
      en: "Five steps: type, scope, data dimensions, notes, review.",
      vi: "Năm bước: loại yêu cầu, phạm vi, chiều dữ liệu, ghi chú, kiểm tra."
    },
    "任务、原始资料与交付；将在后续阶段开放": {
      en: "Tasks, source materials and delivery — available in a later phase",
      vi: "Nhiệm vụ, tài liệu gốc và bàn giao — mở ở giai đoạn sau"
    },
    "使用注册邮箱与密码登录；未验证邮箱需要先完成验证。": {
      en: "Sign in with your registered email. Unverified emails must be verified first.",
      vi: "Đăng nhập bằng email đã đăng ký. Email chưa xác minh phải xác minh trước."
    },
    "例如：HS 0901、年进口额 > 100 万美元": {
      en: "e.g. HS 0901, annual imports > USD 1 million",
      vi: "Ví dụ: HS 0901, nhập khẩu năm > 1 triệu USD"
    },
    "例如：中国 / 越南 / 马来西亚": {
      en: "e.g. China / Vietnam / Malaysia",
      vi: "Ví dụ: Trung Quốc / Việt Nam / Malaysia"
    },
    "例如：咖啡 / 电子 / 塑料": {
      en: "e.g. coffee / electronics / plastics",
      vi: "Ví dụ: cà phê / điện tử / nhựa"
    },
    "例如：客户开发 / 授信评估": {
      en: "e.g. customer development / credit assessment",
      vi: "Ví dụ: phát triển khách hàng / đánh giá tín dụng"
    },
    "例如：越南咖啡进口商初步筛选": {
      en: "e.g. screening coffee importers in Vietnam",
      vi: "Ví dụ: sàng lọc nhà nhập khẩu cà phê tại Việt Nam"
    },
    "例如：速溶咖啡": { en: "e.g. instant coffee", vi: "Ví dụ: cà phê hòa tan" },
    "允许：": { en: "Allowed: ", vi: "Cho phép: " },
    "入口总览": { en: "Workspaces", vi: "Tổng quan lối vào" },
    "共 ": { en: "Total ", vi: "Tổng " },
    " 家": { en: " companies", vi: " doanh nghiệp" },
    "内部员工": { en: "Internal staff", vi: "Nhân viên nội bộ" },
    "内部员工、数据人员与系统管理将在后续阶段开放。</div>": {
      en: "Internal staff, data operations and system administration open in later phases.</div>",
      vi: "Nhân viên nội bộ, vận hành dữ liệu và quản trị hệ thống sẽ mở ở giai đoạn sau.</div>"
    },
    "内部管理入口": { en: "Admin Portal", vi: "Cổng quản trị" },
    "创建需求": { en: "Create request", vi: "Tạo yêu cầu" },
    "只显示当前账户提交的需求；点击编号查看详情。": {
      en: "Only requests submitted by this account. Open a number to see details.",
      vi: "Chỉ hiển thị yêu cầu của tài khoản này. Mở số để xem chi tiết."
    },
    "可修改联系人、公司、电话与国家/地区；邮箱不可在此修改。": {
      en: "You can edit contact, company, phone and country/region. Email cannot be changed here.",
      vi: "Có thể sửa người liên hệ, công ty, điện thoại và quốc gia/khu vực. Email không đổi tại đây."
    },
    "后续阶段": { en: "Later phase", vi: "Giai đoạn sau" },
    "处理中": { en: "Processing", vi: "Đang xử lý" },
    "客户": { en: "Customer", vi: "Khách hàng" },
    "客户上传附件": { en: "Customer attachments", vi: "Tệp khách hàng tải lên" },
    "客户与需求管理；将在后续阶段开放": {
      en: "Customer and request management — available in a later phase",
      vi: "Quản lý khách hàng và yêu cầu — mở ở giai đoạn sau"
    },
    "客户入口": { en: "Customer Portal", vi: "Cổng khách hàng" },
    "客户工作区": { en: "Customer workspace", vi: "Không gian khách hàng" },
    "客户工作台": { en: "Customer workspace", vi: "Bảng điều khiển khách hàng" },
    "客户注册": { en: "Customer registration", vi: "Đăng ký khách hàng" },
    "客户登录": { en: "Customer sign-in", vi: "Đăng nhập khách hàng" },
    "客户补充说明": { en: "Customer note", vi: "Ghi chú của khách hàng" },
    "工作入口": { en: "Workspaces", vi: "Lối vào làm việc" },
    "已关闭": { en: "Closed", vi: "Đã đóng" },
    "已处理": { en: "Processed", vi: "Đã xử lý" },
    "已完成": { en: "Completed", vi: "Hoàn thành" },
    "已开放": { en: "Available", vi: "Đã mở" },
    "已提交": { en: "Submitted", vi: "Đã gửi" },
    "希望了解的重点、排除条件、交付形式等": {
      en: "Focus points, exclusions, preferred delivery format…",
      vi: "Trọng tâm, loại trừ, hình thức bàn giao…"
    },
    "我的需求": { en: "My requests", vi: "Yêu cầu của tôi" },
    "指定企业": { en: "Named companies", vi: "Doanh nghiệp cụ thể" },
    "指定企业查询": { en: "Company lookup", vi: "Tra cứu doanh nghiệp" },
    "提交": { en: "Submit", vi: "Gửi" },
    "数据人员": { en: "Data operations", vi: "Vận hành dữ liệu" },
    "数据处理入口": { en: "Data Operations", vi: "Cổng vận hành dữ liệu" },
    "数据维度": { en: "Data dimensions", vi: "Chiều dữ liệu" },
    "整个模块": { en: "Whole module", vi: "Toàn bộ mô-đun" },
    "文件": { en: "Files", vi: "Tệp" },
    "更新": { en: "Updated", vi: "Cập nhật" },
    "未填注册号": { en: "No registration number", vi: "Chưa có số đăng ký" },
    "未选择": { en: "Not selected", vi: "Chưa chọn" },
    "查看需求进度、补充资料与账户信息。": {
      en: "Track requests, add information and manage your account.",
      vi: "Theo dõi yêu cầu, bổ sung thông tin và quản lý tài khoản."
    },
    "查询对象": { en: "Scope", vi: "Phạm vi" },
    "查询类型": { en: "Request type", vi: "Loại yêu cầu" },
    "标题": { en: "Title", vi: "Tiêu đề" },
    "检查提交": { en: "Review", vi: "Kiểm tra" },
    "正在验证…": { en: "Verifying…", vi: "Đang xác minh…" },
    "注册 / 登录 / 工作台 / 我的需求 / 创建需求": {
      en: "Register / sign in / workspace / my requests / new request",
      vi: "Đăng ký / đăng nhập / bảng điều khiển / yêu cầu / tạo mới"
    },
    "注册客户账户": { en: "Create a customer account", vi: "Tạo tài khoản khách hàng" },
    "状态": { en: "Status", vi: "Trạng thái" },
    "真实客户账户 · 数据与情报平台分离": {
      en: "Real customer accounts · separate from the intelligence platform",
      vi: "Tài khoản khách hàng thật · tách khỏi nền tảng tình báo"
    },
    "示例：\\nCông ty Cổ phần Điện tử Sao Mai | 0101234501\\n长江精密制造有限公司": {
      en: "Example:\\nSao Mai Electronics JSC | 0101234501\\nChangjiang Precision Manufacturing Co., Ltd",
      vi: "Ví dụ:\\nSao Mai Electronics JSC | 0101234501\\nChangjiang Precision Manufacturing Co., Ltd"
    },
    "等待客户补充": { en: "Waiting for customer", vi: "Chờ khách bổ sung" },
    "类型": { en: "Type", vi: "Loại" },
    "系统管理": { en: "System administration", vi: "Quản trị hệ thống" },
    "系统管理员": { en: "System administrator", vi: "Quản trị viên hệ thống" },
    "系统管理（预留）": { en: "System administration (reserved)", vi: "Quản trị hệ thống (dự phòng)" },
    "编号": { en: "Number", vi: "Số" },
    "行业与市场": { en: "Industry & market", vi: "Ngành & thị trường" },
    "行业与市场查询": { en: "Industry & market lookup", vi: "Tra cứu ngành & thị trường" },
    "补充信息或说明（提交后不可修改原始需求）": {
      en: "Additional information (the original request cannot be edited)",
      vi: "Thông tin bổ sung (yêu cầu gốc không thể sửa)"
    },
    "补充要求": { en: "Notes", vi: "Yêu cầu bổ sung" },
    "该入口属于后续阶段，本阶段只实现客户侧真实账户与需求。": {
      en: "This workspace belongs to a later phase; this phase implements customer accounts and requests only.",
      vi: "Lối vào này thuộc giai đoạn sau; giai đoạn này chỉ làm tài khoản và yêu cầu khách hàng."
    },
    "账户写入独立客户数据库；提交后需完成邮箱验证。": {
      en: "Accounts live in a separate customer database; email verification is required before submitting.",
      vi: "Tài khoản nằm trong cơ sở dữ liệu khách hàng riêng; cần xác minh email trước khi gửi."
    },
    "账户资料": { en: "Account", vi: "Tài khoản" },
    "邮箱验证": { en: "Email verification", vi: "Xác minh email" },
    "邮箱验证成功，请登录。": { en: "Email verified. Please sign in.", vi: "Đã xác minh email. Vui lòng đăng nhập." },
    "需求已提交": { en: "Request submitted", vi: "Đã gửi yêu cầu" },
    "需求总数": { en: "Total requests", vi: "Tổng số yêu cầu" },
    "需求提交后原始内容不可覆盖，可通过补充说明与附件追加信息。": {
      en: "Submitted requests are immutable; add notes or files instead.",
      vi: "Yêu cầu đã gửi không thể sửa; hãy bổ sung ghi chú hoặc tệp."
    },
    "需求详情": { en: "Request detail", vi: "Chi tiết yêu cầu" },
    "验证链接只能使用一次；过期后可重新发送。": {
      en: "The verification link works once; request a new one after it expires.",
      vi: "Liên kết chỉ dùng một lần; có thể gửi lại sau khi hết hạn."
    },
    "共": { en: "Total", vi: "Tổng" },
    "条": { en: "items", vi: "mục" },
    "家": { en: "companies", vi: "doanh nghiệp" },
    "按更新时间排序": { en: "Sorted by update time", vi: "Sắp xếp theo thời gian cập nhật" },
    "点击“创建需求”开始第一条查询。": { en: "Choose \"Create request\" to start your first enquiry.", vi: "Chọn \"Tạo yêu cầu\" để bắt đầu tra cứu đầu tiên." },
    "当前登录客户": { en: "Signed-in customer", vi: "Khách hàng đang đăng nhập" },
    "第一步：选择查询类型": { en: "Step 1: choose an enquiry type", vi: "Bước 1: chọn loại tra cứu" },
    "点击右上角“创建需求”提交第一条查询。": { en: "Use \"Create request\" at the top right to submit your first enquiry.", vi: "Dùng \"Tạo yêu cầu\" ở góc trên bên phải để gửi tra cứu đầu tiên." },
    "注册客户账户，按企业或行业提交查询需求，选择所需的数据维度，上传参考附件；需求与附件只对所属客户可见。": {
      en: "Register a customer account, submit enquiries by company or industry, choose the data dimensions you need and attach reference files. Requests and files are visible only to the owning customer.",
      vi: "Đăng ký tài khoản khách hàng, gửi yêu cầu theo doanh nghiệp hoặc ngành, chọn chiều dữ liệu cần thiết và tải tệp tham chiếu. Yêu cầu và tệp chỉ khách hàng sở hữu nhìn thấy."
    },
    "真实数据库账户、邮箱验证、需求提交、附件上传与客户隔离": {
      en: "Real database accounts, email verification, request submission, attachments and customer isolation",
      vi: "Tài khoản cơ sở dữ liệu thật, xác minh email, gửi yêu cầu, tệp đính kèm và cách ly khách hàng"
    },
    "Argon2id 密码哈希": { en: "Argon2id password hashing", vi: "Băm mật khẩu Argon2id" },
    "HttpOnly 会话": { en: "HttpOnly sessions", vi: "Phiên HttpOnly" },
    "CSRF 防护": { en: "CSRF protection", vi: "Bảo vệ CSRF" },
    "登录失败限制": { en: "Sign-in attempt limits", vi: "Giới hạn đăng nhập sai" },
    "私有文件存储": { en: "Private file storage", vi: "Lưu trữ tệp riêng tư" },
    "需求": { en: "Requests", vi: "Yêu cầu" },
    "最近需求": { en: "Recent requests", vi: "Yêu cầu gần đây" },
    "还没有需求": { en: "No requests yet", vi: "Chưa có yêu cầu" },
    "查看全部": { en: "View all", vi: "Xem tất cả" },
    "账户": { en: "Account", vi: "Tài khoản" },
    "联系人": { en: "Contact", vi: "Người liên hệ" },
    "公司": { en: "Company", vi: "Công ty" },
    "邮箱": { en: "Email", vi: "Email" },
    "国家/地区": { en: "Country / region", vi: "Quốc gia / khu vực" },
    "注册时间": { en: "Registered", vi: "Ngày đăng ký" },
    "角色入口": { en: "Role entrances", vi: "Lối vào theo vai trò" },
    "登录 · 客户": { en: "Sign in · Customer", vi: "Đăng nhập · Khách hàng" },
    "登录 · 内部员工": { en: "Sign in · Internal staff", vi: "Đăng nhập · Nhân viên" },
    "登录 · 数据运营": { en: "Sign in · Data operations", vi: "Đăng nhập · Vận hành dữ liệu" },
    "第一步：选择需求类型": { en: "Step 1: choose a request type", vi: "Bước 1: chọn loại yêu cầu" },
    "两种类型共用数据维度选择。": { en: "Both types share the data-dimension selection.", vi: "Hai loại dùng chung phần chọn chiều dữ liệu." },
    "按企业名称查询；可一次提交多家企业，支持粘贴名单。": {
      en: "Search by company name; submit several companies at once, or paste a list.",
      vi: "Tra cứu theo tên doanh nghiệp; có thể gửi nhiều doanh nghiệp cùng lúc hoặc dán danh sách."
    },
    "按国家/地区、行业与筛选条件查询一类市场。": {
      en: "Search a market segment by country/region, industry and filters.",
      vi: "Tra cứu một nhóm thị trường theo quốc gia/khu vực, ngành và bộ lọc."
    },
    "下一步": { en: "Next", vi: "Tiếp theo" },
    "客户查询服务": { en: "Customer enquiry service", vi: "Dịch vụ tra cứu khách hàng" },
    "进入客户工作台": { en: "Open customer workspace", vi: "Mở không gian khách hàng" },
    "进入": { en: "Open", vi: "Mở" },
    "本阶段已实现": { en: "Implemented in this phase", vi: "Đã triển khai trong giai đoạn này" },
    "工作邮箱": { en: "Work email", vi: "Email công việc" },
    "密码": { en: "Password", vi: "Mật khẩu" },
    "登录": { en: "Sign in", vi: "Đăng nhập" },
    "还没有账户？": { en: "No account yet?", vi: "Chưa có tài khoản?" },
    "返回": { en: "Back", vi: "Quay lại" },
    "返回情报平台": { en: "Back to intelligence platform", vi: "Quay lại nền tảng tình báo" },
    "退出": { en: "Sign out", vi: "Đăng xuất" },
    "GEI 客户服务": { en: "GEI Customer Service", vi: "Dịch vụ Khách hàng GEI" },
    "客户服务工作区": { en: "Customer Service Workspace", vi: "Không gian Dịch vụ Khách hàng" },
    "GEI 客户服务 · 真实账户，数据与情报平台分离": {
      en: "GEI Customer Service · real accounts, separated from the intelligence platform",
      vi: "Dịch vụ Khách hàng GEI · tài khoản thật, tách khỏi nền tảng tình báo"
    }
  };

  var LANG_KEY = "gei.portal.lang";
  var lang = "zh";
  try { lang = localStorage.getItem(LANG_KEY) || "zh"; } catch (e) { lang = "zh"; }
  if (["zh", "en", "vi"].indexOf(lang) < 0) lang = "zh";

  function t(s) {
    if (lang === "zh" || !s) return s;
    var row = DICT[s];
    return (row && row[lang]) || s;
  }

  function pick(obj) {
    if (!obj) return "";
    if (typeof obj === "string") return obj;
    return obj[lang] || obj.zh || obj.en || "";
  }

  function applyStatic() {
    document.documentElement.lang = lang === "zh" ? "zh-CN" : lang;
    document.querySelectorAll("[data-pt]").forEach(function (el) {
      var key = el.getAttribute("data-pt");
      var val = t(key);
      if (el.getAttribute("data-pt-html") === "1") el.innerHTML = val;
      else el.textContent = val;
    });
    document.querySelectorAll("[data-pt-placeholder]").forEach(function (el) {
      el.setAttribute("placeholder", t(el.getAttribute("data-pt-placeholder")));
    });
    document.querySelectorAll("[data-lang]").forEach(function (el) {
      el.classList.toggle("on", el.getAttribute("data-lang") === lang);
    });
    document.title = lang === "en" ? "GEI Customer Portal" :
      lang === "vi" ? "Cổng khách hàng GEI" : "GEI 客户服务";
  }

  var KEYS_BY_LEN = Object.keys(DICT).sort(function (a, b) { return b.length - a.length; });

  function localizeTextNode(node) {
    if (lang === "zh") return;
    var raw = node.nodeValue;
    if (!raw || !/[\u4e00-\u9fff]/.test(raw)) return;
    var trimmed = raw.trim();
    if (!trimmed) return;
    if (raw.indexOf("GEI 客户服务") >= 0) {
      raw = raw.replace(/GEI 客户服务/g, lang === "en" ? "GEI Customer Service" : "Dịch vụ Khách hàng GEI");
      node.nodeValue = raw;
    }
    var direct = DICT[trimmed];
    if (direct) {
      var lead = raw.slice(0, raw.indexOf(trimmed));
      var tail = raw.slice(raw.indexOf(trimmed) + trimmed.length);
      node.nodeValue = lead + (direct[lang] || trimmed) + tail;
      return;
    }
    var num = trimmed.match(/^(共|总计)?\s*(\d[\d,]*)\s*(条|家|项|个|天|分钟|秒)?$/);
    if (num) {
      var n = num[2];
      var unit = num[3] || "";
      var en = "Total " + n + (unit === "条" ? " items" : unit === "家" ? " companies" : unit === "项" ? " items" : unit === "个" ? " items" : unit === "天" ? " days" : unit === "分钟" ? " min" : unit === "秒" ? " s" : "");
      var vi = "Tổng " + n + (unit === "条" ? " mục" : unit === "家" ? " doanh nghiệp" : unit === "项" ? " mục" : unit === "个" ? " mục" : unit === "天" ? " ngày" : unit === "分钟" ? " phút" : unit === "秒" ? " giây" : "");
      node.nodeValue = raw.replace(trimmed, lang === "en" ? en : vi);
    }
  }

  function localize(root) {
    if (!root || lang === "zh") return;
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var batch = [];
    while (walker.nextNode()) batch.push(walker.currentNode);
    batch.forEach(localizeTextNode);
    (root.querySelectorAll ? root.querySelectorAll("[placeholder],[title]") : []).forEach(function (el) {
      ["placeholder", "title"].forEach(function (attr) {
        var v = el.getAttribute(attr);
        if (v && DICT[v.trim()]) el.setAttribute(attr, DICT[v.trim()][lang] || v);
      });
    });
  }

  var onChange = null;

  function setLang(next) {
    if (["zh", "en", "vi"].indexOf(next) < 0) return;
    lang = next;
    try { localStorage.setItem(LANG_KEY, lang); } catch (e) { /* private mode */ }
    applyStatic();
    if (onChange) onChange(lang);
  }

  window.PT = {
    get lang() { return lang; },
    t: t,
    pick: pick,
    setLang: setLang,
    apply: applyStatic,
    localize: localize,
    set onChange(fn) { onChange = fn; },
    get onChange() { return onChange; }
  };

  document.addEventListener("DOMContentLoaded", function () {
    applyStatic();
    localize(document.body);
    var view = document.body;
    if (view && window.MutationObserver) {
      var scheduled = false;
      var obs = new MutationObserver(function () {
        if (lang === "zh" || scheduled) return;
        scheduled = true;
        requestAnimationFrame(function () {
          scheduled = false;
          localize(view);
        });
      });
      obs.observe(view, { childList: true, subtree: true });
    }
    document.querySelectorAll("[data-lang]").forEach(function (el) {
      el.addEventListener("click", function () { setLang(el.getAttribute("data-lang")); });
    });
  });
})();
