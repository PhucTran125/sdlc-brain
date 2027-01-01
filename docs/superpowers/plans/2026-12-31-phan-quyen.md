# Kế hoạch: tài khoản, phân quyền và merge bằng tài khoản Git cá nhân

* Ngày: 2026-12-31, bản sửa lần 2
* Nhánh: `feat/phan-quyen`, cắt từ `develop` tại `7fa89fd`
* Trạng thái: đã duyệt ngày 2026-12-31, gồm việc bỏ AI chung ngay

> **Cho agent thực hiện:** dùng skill `superpowers:executing-plans` (hoặc `superpowers:subagent-driven-development`) để làm lần lượt từng việc. Các bước dùng ô `- [ ]` để theo dõi.

**Mục tiêu:** mỗi người đăng nhập bằng mã nhân viên, chỉ thấy dự án của mình, làm đúng việc của vai trò, và đưa tri thức vào kho bằng tài khoản Git của chính họ.

**Cách làm:** tài khoản, phiên, vai trò và token Git nằm trong PostgreSQL của ứng dụng, token được mã hóa. Mọi API khai quyền cần có ở một chỗ, máy chủ kiểm ở mỗi lần gọi; giao diện chỉ ẩn nút cho dễ dùng. Đăng nhập GitHub, cấu hình AI chung và token Git chung bị gỡ hẳn.

**Công nghệ:** giữ Python (FastAPI, SQLAlchemy, Alembic) và Next.js, đã chốt ngày 2026-12-31. Không thêm thư viện: Argon2id đã có trong `cryptography`.

**Nguồn yêu cầu:** `docs/backlog.md` và bản mô phỏng `out/thiet-ke/sdlc-brain-v2.html`, hiện chỉ có ở thư mục chính của máy này, chưa vào Git. File này đã chép đủ yêu cầu cần dùng nên đọc riêng vẫn làm được.

---

## Phần 1. Nội dung cần duyệt

### 1.1 Phạm vi

| Mã | Việc | Lần này |
|---|---|---|
| A1–A6 | Tài khoản mã nhân viên, đổi mật khẩu, khóa, quản trị đầu tiên, gỡ GitHub OAuth | Làm. Thuộc giai đoạn 1 nhưng `develop` chưa có, mà phân quyền cần nó |
| A7–A10 | Vai trò theo dự án, kiểm quyền ở mọi API, màn quản lý, nối dữ liệu cũ | Làm |
| B2 | Bỏ AI chung | **Làm (mới thêm):** bỏ trang Cài đặt AI, thanh trạng thái AI, khóa AI trên máy chủ |
| C1, C2, C4 | Cấu hình kho theo dự án, không trùng repo, chỉ quản trị dự án sửa | Làm. **Token là của từng người,** không phải của dự án |
| C5, C7, C8 | Duyệt và merge trong ứng dụng, ghi đúng người, báo lỗi khi mở MR thất bại | **Làm (mới thêm).** Chưa có nút "trả lại kèm lý do" |
| A11 | Quyền duyệt tạm trên tài khoản | Bỏ, vì có ngay vai trò theo dự án |
| B8 | Cờ "chỉ dùng AI nội bộ" | Chuyển sang phần agent. Máy chủ không còn gọi AI nên ở đây cờ này không có gì để chặn |
| F4 | Khung giao diện mới, "Việc của tôi" | Để đợt sau. Cần thiết kế giao diện riêng, và phải có vai trò trước |
| E9, E10 | Góp ý và phát hành skill, rule | Để đợt sau. Phụ thuộc skill trên máy chủ (E1, E2, E7), chưa có |

### 1.2 Hệ quả của việc bỏ AI chung

**Sau nhánh này và trước khi có phần agent, ứng dụng web chỉ chuẩn hóa được ở chế độ demo.** Nơi thay thế là "Chạy bằng agent của tôi" (D2 đến D4), hiện mới là bản thử ở `feat/agent-mcp`. Vì vậy:

- Nút "Chuẩn hóa" bị khóa kèm lý do. Tải tài liệu, xem, mở MR và merge các lô đã xong vẫn dùng được.
- File ảnh tải lên sẽ báo không đọc được, vì trước đây nhờ AI chung đọc.
- Muốn chạy tài liệu thật trong lúc chờ thì dùng lệnh `kb run` hoặc bản thử agent trên máy.
- **Các cấu hình AI và khóa đã lưu trong ứng dụng sẽ bị xóa** khi nâng cấp, gồm cả cấu hình bạn từng nhập trên máy này. Không khôi phục được từ ứng dụng, cần thì giữ khóa ở nơi khác trước.

Nên làm D2 đến D4 ngay sau nhánh này, trước khi đưa cho người khác dùng.

### 1.3 Merge bằng tài khoản Git của từng người

```mermaid
sequenceDiagram
  actor D as Người đề xuất
  actor B as BA, Tech lead hoặc Dev leader
  participant S as SDLC Brain
  participant G as GitLab
  D->>S: Mở MR đề xuất
  S->>G: Tạo nhánh, commit, mở MR (token của người đề xuất)
  S->>S: Ghi lại mã commit đã kiểm
  B->>S: Bấm "Duyệt và merge"
  S->>S: Kiểm vai trò trong dự án
  S->>G: Merge đúng mã commit đó (token của người duyệt)
  alt Git đồng ý
    G-->>S: Đã merge
    S-->>B: Lô đã vào kho
  else Nội dung đã đổi, hoặc người này không có quyền trên Git
    G-->>S: Từ chối
    S-->>B: Nói rõ lý do, lô giữ nguyên
  end
```

- **Mỗi người tự nhập token ở trang tài khoản,** một token cho mỗi máy chủ Git. GitLab từ bản 19.2 cho tạo token chỉ có quyền ở đúng repo kho tri thức, nên dùng loại này. Bản cũ hơn thì phải dùng token quyền `api`. Token được mã hóa, không ai xem lại được, kể cả quản trị; khóa tài khoản thì token bị xóa.
- **Phải qua cả hai lớp:** vai trò trong ứng dụng và quyền trên Git. Một BA chưa được merge vào nhánh gốc trên GitLab thì ứng dụng cũng không merge thay được.
- **Ai cần token:** người tạo lô ở dự án đã có kho (hệ thống phải đọc mã đã dùng), người mở MR, người merge. Người chỉ xem thì không cần.
- **Quản trị hệ thống khai danh sách máy chủ Git.** Quản trị dự án chỉ chọn từ danh sách, để token của mọi người không bị gửi tới địa chỉ lạ.
- Dùng được với cả GitLab và GitHub.

### 1.4 Bảng quyền

Vai trò gán theo từng dự án, một người có thể có nhiều vai trò và quyền là hợp của các vai trò. Riêng **Quản trị hệ thống** gắn vào tài khoản.

| Hành động | Viewer | BA | Tester | Dev | Dev leader | Tech lead | PM | QT dự án | QT hệ thống |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Xem dự án, tài liệu, lô, báo cáo | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Tải tài liệu, tạo lô, chạy lại lô lỗi, mở MR đề xuất | | ✓ | ✓ | ✓ | ✓ | ✓ | | | |
| Trả lời câu hỏi của lô | | ✓ | | | ✓ | ✓ | | | |
| Duyệt và merge vào kho | | ✓ | | | ✓ | ✓ | | | |
| Xem danh sách thành viên | | | | | ✓ | ✓ | ✓ | ✓ | ✓ |
| Thêm, bớt thành viên và vai trò | | | | | | | | ✓ | ✓ |
| Đổi tên dự án, cấu hình kho | | | | | | | | ✓ | ✓ |
| Tạo dự án, quản lý tài khoản, máy chủ Git | | | | | | | | | ✓ |

Câu trả lời của lô được xếp hạng nguồn cao nhất khi chuẩn hóa, nên chỉ ba vai trò duyệt được trả lời. Ai xem được lô cũng bấm được "Cập nhật trạng thái" nếu có token, vì nút này chỉ đọc lại từ Git.

### 1.5 Các điểm mình tự chọn, cần bạn xác nhận

1. **Quản trị hệ thống không duyệt tài liệu.** Bạn đã chốt chỉ BA, Tech lead, Dev leader duyệt; bản mô phỏng lại cho quản trị toàn quyền. Mình theo ý đã chốt. Quản trị muốn duyệt thì tự thêm vai trò BA cho mình ở dự án đó, và việc này được ghi nhật ký.
2. **Chỉ quản trị hệ thống tạo dự án,** rồi giao quản trị dự án.
3. **Bảng quyền cố định trong code,** giao diện chỉ cho xem. Bản mô phỏng cho sửa bảng này; nên chờ tới khi có vai trò thật sự cần khác.
4. **Tester và Dev được tải tài liệu, tạo lô và mở MR,** theo ý "vai trò khác chỉ xem và đề xuất": MR là đề xuất, merge mới là duyệt. Bản mô phỏng chỉ cho BA tải tài liệu.
5. **Giới hạn đăng nhập trong 15 phút:** 10 lần cho một mã từ một địa chỉ mạng, 50 lần cho một mã từ mọi nơi, 300 lần cho một địa chỉ mạng. Số cuối để rộng vì cả công ty có thể ra Internet bằng một địa chỉ.
6. **Ứng dụng chỉ merge đúng bản guard đã kiểm.** Ai sửa thêm trên nhánh ở GitLab thì nút merge từ chối, và phải merge trên GitLab. Cho merge cả bản đã sửa thì nội dung chưa kiểm sẽ vào kho.

### 1.6 Người dùng sẽ thấy gì

- **Đăng nhập:** nhập mã nhân viên và mật khẩu. Sai mã hay sai mật khẩu đều báo giống nhau. Thử quá nhiều lần thì phải chờ.
- **Lần đầu:** quản trị tạo tài khoản, màn hình hiện mật khẩu tạm một lần, dùng được 7 ngày. Người dùng phải đặt mật khẩu mới (ít nhất 12 ký tự) rồi mới dùng tiếp.
- **Khóa tài khoản hoặc đặt lại mật khẩu:** mọi phiên đang mở mất hiệu lực ngay, kể cả trang đang theo dõi tiến độ.
- **Người ngoài dự án:** nhận "Không tìm thấy" giống hệt dự án không tồn tại, dù đoán đúng địa chỉ.
- **Trong dự án nhưng thiếu quyền:** nút bị ẩn hoặc khóa kèm lý do; gọi thẳng API thì nhận 403.
- **Trang mới:** Tài khoản của tôi (mật khẩu, token Git), Quản trị (tài khoản, máy chủ Git), Thành viên trong từng dự án. **Trang bị bỏ:** Cài đặt AI.

### 1.7 Dữ liệu mới

```mermaid
erDiagram
  account ||--o{ auth_session : "đăng nhập"
  account ||--o{ project_member : "có vai trò"
  project ||--o{ project_member : "gồm"
  account ||--o{ git_token : "nhập token"
  git_server ||--o{ git_token : "dùng cho"
  git_server |o--o{ project : "chứa kho"
  account |o--o{ submission : "tạo, merge"
  account {
    string code "mã như người dùng nhập, đã bỏ khoảng trắng"
    string code_key "để so trùng, duy nhất"
    string password_hash "Argon2id"
    datetime temp_password_until "có giá trị thì phải đổi mật khẩu"
    bool is_admin
    bool is_active
  }
  git_token {
    string token_sealed "mã hóa bằng KB_SECRET_KEY"
    string username "tên trên Git"
    datetime expires_at
  }
  project_member {
    string role "một dòng cho mỗi vai trò"
  }
```

**Khi nâng cấp dữ liệu đang có:** dự án cũ chưa có thành viên nên lúc đầu chỉ quản trị hệ thống thấy. Tên người tạo cũ được giữ nguyên dạng chữ; lệnh `kb link-user <tên cũ> <mã nhân viên>` nối các bản ghi đó về tài khoản mới. Chưa xem được dữ liệu thật trên máy vì Docker đang tắt; Việc 15 sẽ thử nâng cấp trên bản sao.

### 1.8 Điều chưa giải quyết được ở nhánh này

- **Merge thẳng trên GitLab vẫn được** nếu Git cho phép người đó (việc C6). Muốn chặn thì trên GitLab, phần bảo vệ nhánh gốc, chỉ cho đúng các BA, Tech lead và Dev leader merge. Ứng dụng chưa tự kiểm việc này; `docs/ops.md` sẽ có hướng dẫn.
- **Token Git là bí mật nặng ký.** Token quyền `api` với tới mọi thứ người đó vào được trên GitLab, không riêng kho tri thức; chỉ token giới hạn theo repo (GitLab 19.2 trở lên) mới tránh được. Ai lấy được cả cơ sở dữ liệu lẫn `KB_SECRET_KEY` thì dùng được mọi token. Vì vậy hai thứ này phải cất tách nhau, và nên đặt hạn token ngắn.
- **Mất `KB_SECRET_KEY` thì mọi token Git phải nhập lại.** Khóa này phải được sao lưu riêng.
- **Phần agent** khi ghép phải dùng lại hàm kiểm quyền ở Việc 6, và tắt cách chạy này ở dự án chỉ dùng AI nội bộ. Hai nhánh cùng sửa `cli.py`, `pyproject.toml` và `uv.lock` nên sẽ có xung đột nhỏ.
- **Bản thiết kế deploy Oracle** đang dựa vào GitHub OAuth và `KB_ADMINS`, sẽ không còn đúng. Cần sửa trước khi deploy; nhánh này không đụng tới file đó.

---

## Phần 2. Các việc

### Ràng buộc chung

- Code không có comment hay docstring hàm (docstring đầu file thì được), dòng ≤ 100 ký tự, độ phức tạp ≤ 10, `ruff` và `mypy --strict` sạch. Chữ hiện cho người dùng viết tiếng Việt.
- Viết test trước, chạy cho thấy lỗi đúng chỗ, rồi mới viết code.
- Mỗi việc đổi API thì chạy `make openapi` và commit kèm `docs/openapi.json`, `frontend/src/lib/schema.d.ts`.
- Lỗi API theo RFC 9457 qua `Problem`. Mật khẩu, token phiên, token Git không bao giờ vào log, nhật ký hay thông báo lỗi.
- Commit theo Conventional Commits. Repo công khai: không đưa mã nhân viên, tên người hay dữ liệu thật vào test, tài liệu.
- Tham số Argon2id: `iterations=2, lanes=1, memory_cost=19456, length=32`, salt 16 byte, lưu dạng PHC.

### Trường hợp dễ bị bỏ sót, đã có test ở việc tương ứng

1. Mật khẩu có dấu tiếng Việt gõ trên macOS và Windows ra hai chuỗi Unicode khác nhau: vẫn đăng nhập được (Việc 2).
2. Hai quản trị cùng lúc gỡ quyền của nhau: luôn còn ít nhất một quản trị hoạt động (Việc 4).
3. Người bị gỡ khỏi dự án khi đang mở trang theo dõi lô: luồng tiến độ dừng (Việc 7).
4. Kẻ tấn công gửi hàng loạt mã nhân viên ngẫu nhiên: bộ đếm số lần thử không phình bộ nhớ (Việc 3).
5. Có người sửa nội dung trên Git sau khi guard đã kiểm: ứng dụng không merge bản lạ (Việc 10).
6. Phiên hết hạn hoặc bị khóa khi tab còn mở: trang đưa về màn đăng nhập, không trắng trang (Việc 11).

---

### Việc 0. Môi trường riêng cho worktree

- [ ] Trong worktree: `cd backend && uv sync --extra dev`, `cd frontend && npm ci`. Dùng PostgreSQL thử riêng, đặt `KB_TEST_DATABASE_URL`.
- [ ] `uv run python -c "import sdlc_brain; print(sdlc_brain.__file__)"` phải in đường dẫn trong worktree, không phải thư mục chính.
- [ ] Chạy toàn bộ test một lần trước khi sửa, để biết mốc ban đầu.

### Việc 1. Bỏ AI chung

Làm trước để các việc sau không phải phân quyền cho phần sắp xóa.

**File:** xóa `api/routes_llm.py`, `api/schemas_llm.py`, `services/llm_settings.py`, `services/llm_status.py`, `services/qualify.py`, `db/cache.py`, `tests/test_llm_settings.py`, `frontend/src/components/llm/`, `frontend/src/app/settings/llm/`, `frontend/src/lib/llmPresets.ts`, `frontend/src/lib/connectionView.ts` và hai file test của chúng; sửa `services/providers.py`, `api/app.py`, `worker/runner.py`, `__main__.py`, `api/routes_projects.py`, `api/routes_auth.py`, `services/submissions.py`, `db/models.py`, `frontend/src/app/layout.tsx`, `frontend/src/components/Nav.tsx`; tạo một migration sau `a3c41d7e9b52`, `tests/test_no_shared_ai.py`.

**Giữ lại:** gói `llm/` và `config/llm.yaml` cho lệnh `kb run`, `kb eval`, `kb qualify`; chế độ demo `KB_DEMO_REPLAY`; bảng `llm_qualification`.

**Cung cấp cho việc sau:** `providers.server_factory(settings) -> ProviderFactory | None`, chỉ có khi bật demo; `MeOut.ai_mode: "demo" | "none"`. Ở chế độ demo, trang nào cũng có dải báo "Chế độ demo: kết quả là mẫu ghi sẵn, không phải từ tài liệu của bạn", thay cho thanh trạng thái AI bị xóa.

- [ ] Viết test:
  - Không bật demo thì tạo lô, trả lời câu hỏi và chạy lại đều nhận 409 kèm `code: "ai_not_ready"`, không tạo lô và không tạo job; tải tài liệu, dán ghi chú và xem vẫn chạy.
  - Đặt `ANTHROPIC_API_KEY` và có `config/llm.yaml` hợp lệ thì ứng dụng vẫn không gọi AI.
  - Tải ảnh lên khi không có AI thì file ở trạng thái "không đọc được" kèm lý do, không báo lỗi máy chủ.
  - Không còn đường dẫn nào bắt đầu bằng `/api/llm` trong OpenAPI.
- [ ] Chuyển các test giới hạn tần suất trong `test_auth_prod.py` sang một API còn lại (đang gọi `/api/llm/profiles/zz/test`). Trong `flow.spec.ts`: bỏ hai kịch bản cài đặt AI, sửa kịch bản menu không còn mục "Cài đặt AI".
- [ ] Chạy test, thấy lỗi. Xóa và sửa code. Migration bỏ `llm_profile`, `llm_setting`, `llm_cache`; hạ xuống thì tạo lại bảng trống.
- [ ] Chạy toàn bộ test backend, `make web e2e eval-machine`.
- [ ] Commit `feat(llm)!: bỏ cấu hình AI chung của hệ thống`.

### Việc 2. Mật khẩu và bảng tài khoản

**File:** tạo `backend/src/sdlc_brain/passwords.py`, `backend/src/sdlc_brain/services/accounts.py`, một migration, `backend/tests/test_accounts.py`; sửa `db/models.py`, `pyproject.toml` (nâng `cryptography>=51.0.1`, đúng bản đang khóa trong `uv.lock` và đã thử hai hàm PHC của `Argon2id`).

**Cung cấp cho việc sau:**

- `passwords.hash_password(plain: str) -> str`, `verify_password(plain: str, hashed: str) -> bool`, `temporary_password() -> str` (16 ký tự, bỏ `0O1lI`), `weakness(plain: str, code: str) -> str | None`. Chuẩn hóa NFKC trước khi băm.
- `tables.Account(id, code, code_key, name, password_hash: str | None, temp_password_until: datetime | None, is_admin, is_active, last_login_at, created_at)`
- `tables.AuthSession(token_hash: str PK, account_id, created_at, expires_at)`, dùng từ Việc 3
- `accounts.clean_code(raw: str) -> str`, `code_key(raw: str) -> str` (NFKC, bỏ khoảng trắng hai đầu, `casefold`), `create_account(session, *, code, name, is_admin=False) -> tuple[Account, str]` trả kèm mật khẩu tạm hạn 7 ngày, `AccountError`.

- [ ] Viết test:

```python
def test_codes_keep_zeros_and_ignore_case(db):
    create_account(db, code="00123", name="A")
    create_account(db, code="123", name="B")
    create_account(db, code=" nv01 ", name="C")
    with pytest.raises(AccountError, match="đã có"):
        create_account(db, code="NV01", name="D")
    assert db.scalar(select(Account.code).where(Account.code_key == "nv01")) == "nv01"

def test_password_is_hashed_and_same_across_unicode_forms():
    hashed = hash_password("Mật khẩu của tôi")
    assert hashed.startswith("$argon2id$") and "Mật" not in hashed
    assert verify_password(unicodedata.normalize("NFD", "Mật khẩu của tôi"), hashed)
    assert not verify_password("Mật khẩu của toi", hashed)

@pytest.mark.parametrize("plain", ["ngan", "a" * 129, "matkhau-NV01-dai"])
def test_weak_passwords_are_explained(plain):
    assert weakness(plain, "nv01")

def test_new_account_gets_a_temporary_password_for_seven_days(db): ...
    # verify_password(tạm, account.password_hash) đúng; hạn nằm trong khoảng 7 ngày ± 1 phút
```

- [ ] Chạy `uv run pytest tests/test_accounts.py`, thấy lỗi thiếu module.
- [ ] Viết `passwords.py`, hai bảng, migration, `accounts.py`. Mã nhân viên dài 1 đến 50, không chứa khoảng trắng bên trong hay ký tự điều khiển.
- [ ] Chạy lại test; chạy `alembic upgrade head`, `downgrade -1`, `upgrade head` trên DB trống.
- [ ] Commit `feat(auth): tài khoản bằng mã nhân viên, băm mật khẩu Argon2id`.

### Việc 3. Đăng nhập, phiên, đổi mật khẩu; gỡ GitHub OAuth

**File:** viết lại `api/auth.py`, `api/routes_auth.py`; sửa `settings.py`, `api/app.py`, `api/deps.py`, `api/ratelimit.py`, `services/accounts.py`; thay `tests/test_auth_prod.py` bằng `tests/test_auth.py`; sửa test đang dùng `sign`, `verify`, `admins`.

**Cung cấp cho việc sau:**

- `accounts.sign_in(session, code, password) -> tuple[Account, str]` (chuỗi là token cookie), `account_of(session, token) -> Account | None`, `sign_out(session, token)`, `end_sessions(session, account_id)`, `change_password(session, account, current, new)`, `dev_account(session, code) -> Account`
- `deps.UserDep = Annotated[Account, Depends(current_account)]`, `deps.AdminDep`. Route đang truyền tên người dùng cho service thì truyền `user.code`.
- `KB_AUTH_MODE` nhận `dev` hoặc `password`. Bỏ `KB_ADMINS`, `KB_ALLOWED_USERS`, `KB_SESSION_KEY`, `KB_OAUTH_*`, `KB_PUBLIC_URL`, `github_url`, `github_api_url`.

| API | Vào | Ra |
|---|---|---|
| `POST /api/auth/login` | `{code, password}` | 200 `MeOut`, đặt cookie `kb_session` |
| `GET /api/auth/me` | | `{code, name, is_admin, must_change_password, auth_mode, ai_mode}` |
| `POST /api/auth/password` | `{current, new}` | 204, cookie mới, đóng mọi phiên khác |
| `POST /api/auth/logout` | | 204, xóa phiên trong DB |

- [ ] Viết test, mỗi dòng một hàm:
  - Đăng nhập đúng thì `/me` trả đúng mã, tên; cookie có `HttpOnly`, `SameSite=Lax`, `Secure`; DB chỉ có SHA-256 của token.
  - Sai mã và sai mật khẩu cho cùng `status`, `detail`; cả hai đều gọi `verify_password` đúng một lần (đếm bằng monkeypatch), để thời gian trả lời như nhau.
  - Tài khoản khóa mà đúng mật khẩu thì 403; mật khẩu tạm quá 7 ngày thì 403 "Mật khẩu tạm đã hết hạn, nhờ quản trị cấp lại".
  - Đang dùng mật khẩu tạm: mọi API khác trả 403 kèm `code: "password_change_required"`; `/me`, `/password`, `/logout` vẫn chạy.
  - Đổi mật khẩu thì phiên ở máy khác nhận 401 và phiên hiện tại vẫn dùng được; mật khẩu mới trùng mật khẩu cũ bị từ chối.
  - Đăng xuất rồi gửi lại đúng cookie cũ thì 401. Phiên quá 8 giờ thì 401.
  - Trong 15 phút, lần thử thứ 11 cho một mã từ một IP trả 429 kèm `Retry-After`, dù mã có tồn tại hay không; cùng mã từ IP khác và mã khác từ cùng IP vẫn đăng nhập được. Lần thứ 51 cho một mã từ nhiều IP và lần thứ 301 từ một IP cũng trả 429. Tự gửi `X-Forwarded-For` khác nhau ở mỗi lần không vượt được mức 50.
  - `Limiter` nhận 20.000 khóa khác nhau rồi hết cửa sổ thời gian thì số khóa còn giữ dưới 10.000.
  - Chế độ `password` thiếu `KB_SECRET_KEY` thì không khởi động. Chế độ `dev` không cần đăng nhập, 10 yêu cầu đầu tiên chạy song song chỉ tạo một tài khoản `dev-ba`.
- [ ] Chạy test, thấy lỗi.
- [ ] Viết code. Giữ `require_same_origin` nguyên như cũ; `POST /login` cũng đi qua nó.
- [ ] Chạy toàn bộ test backend. `rg -i "oauth|KB_ADMINS|allowed_users" backend/src` không còn kết quả.
- [ ] Commit `feat(auth): đăng nhập bằng mã nhân viên, phiên thu hồi được, gỡ GitHub OAuth`.

### Việc 4. Quản trị tài khoản và quản trị đầu tiên

**File:** tạo `api/routes_accounts.py`, `api/schemas_accounts.py`, `admin_cli.py`, `tests/test_accounts_api.py`; sửa `cli.py` (chỉ nối lệnh con).

**Cung cấp cho việc sau:** `accounts.reset_password(session, account) -> str`, `accounts.update_account(session, account, *, name=None, is_admin=None, is_active=None)`.

| API (chỉ quản trị hệ thống) | Vào | Ra |
|---|---|---|
| `GET /api/accounts` | | Danh sách `{id, code, name, is_admin, is_active, must_change_password, last_login_at}` |
| `POST /api/accounts` | `{code, name, is_admin}` | 201 `{account, temporary_password}` |
| `PATCH /api/accounts/{id}` | `{name?, is_admin?, is_active?}` | `AccountOut` |
| `POST /api/accounts/{id}/reset-password` | | `{temporary_password}` |

Lệnh: `kb create-admin <mã> --name "<tên>"` in mật khẩu tạm một lần. Mã đã có thì mở khóa, đặt làm quản trị và cấp mật khẩu mới, để cứu khi mất quyền.

- [ ] Viết test:
  - Người thường gọi cả 4 API đều nhận 403.
  - Khóa tài khoản hoặc đặt lại mật khẩu thì phiên đang mở của người đó nhận 401 ở yêu cầu kế tiếp.
  - Không khóa hay gỡ quyền được quản trị hoạt động cuối cùng: 409. Hai kết nối cùng gỡ quyền của nhau thì đúng một bên nhận 409 (dùng `SELECT … FOR UPDATE` trên các dòng quản trị).
  - Mật khẩu tạm không có trong nhật ký (`audit_event.detail`) và không có trong log; phản hồi có `Cache-Control: no-store`.
  - `kb create-admin` chạy hai lần với cùng mã: vẫn một tài khoản, mật khẩu lần sau đăng nhập được, mật khẩu lần trước thì không.
- [ ] Chạy test, thấy lỗi. Viết code. Chạy lại.
- [ ] Commit `feat(auth): quản trị tài khoản và lệnh tạo quản trị đầu tiên`.

### Việc 5. Gắn thao tác với tài khoản, nối dữ liệu cũ

**File:** tạo `services/audit.py`, một migration, `tests/test_ownership.py`; sửa `db/models.py`, `services/submissions.py`, `services/ingest.py`, `services/mr.py`, các file route, `admin_cli.py`.

**Cung cấp cho việc sau:**

- Cột mới, cho phép trống: `submission.created_by_id`, `raw_item.uploaded_by_id`, `audit_event.actor_id`. Cột chữ cũ giữ lại và ghi mã nhân viên.
- `audit.record(session, actor: Account | None, action: str, subject_type: str, subject_id: str | int, **detail) -> None`; `None` ghi là `system`. Thay mọi chỗ tự tạo `AuditEvent`.
- `create_submission`, `submit_answers`, `retry_submission`, `ingest_raw` nhận `user: Account`.
- `SubmissionOut.created_by_name`: tên tài khoản, không có thì tên cũ.

- [ ] Viết test: lô mới có `created_by_id`; bản ghi cũ không có tài khoản vẫn hiện tên cũ; `kb link-user dev-ba nv01` nối cả ba bảng, in số dòng mỗi bảng, chạy lần hai in 0 và không đụng bản ghi đã nối; mã không tồn tại thì báo lỗi và không đổi gì.
- [ ] Chạy test, thấy lỗi. Viết code. Chạy lại, kèm nâng và hạ migration trên DB có dữ liệu cũ.
- [ ] Commit `feat(auth): ghi người thao tác theo tài khoản, lệnh nối dữ liệu cũ`.

### Việc 6. Vai trò và hàm kiểm quyền

**File:** tạo `services/access.py`, `api/access.py`, một migration, `tests/test_access.py`; sửa `db/models.py`.

**Cung cấp cho việc sau:**

- `tables.ProjectMember(project_id, account_id, role, added_by_id, created_at)`, khóa chính gồm ba cột đầu.
- `access.Role`: `viewer, ba, tester, dev, dev_leader, tech_lead, pm, project_admin`.
- `access.Permission`: `VIEW="project.view"`, `PROPOSE="kb.propose"`, `ANSWER="kb.answer"`, `APPROVE="kb.approve"`, `MEMBERS_VIEW="members.view"`, `MEMBERS_EDIT="members.edit"`, `CONFIGURE="project.configure"`.
- `access.GRANTS: dict[Role, frozenset[Permission]]`, `SYSTEM_ADMIN: frozenset[Permission]`, đúng theo bảng ở mục 1.2.
- `access.permissions_of(session, account, project_id) -> frozenset[Permission]`; tập rỗng nghĩa là người ngoài. Không phụ thuộc FastAPI để máy chủ MCP dùng lại.
- `api.access.in_project(needed: Permission)` trả dependency cho `tables.Project`; `in_submission(needed)` cho `tables.Submission`. Hàm trả về mang thuộc tính `access` để test quét được.
- Chế độ `dev`: tài khoản dev có mọi quyền ở mọi dự án.

- [ ] Viết test: bảng mục 1.2 chép thành dữ liệu test cho 9 cột × 7 quyền theo dự án; người có hai vai trò được hợp quyền; vai trò ở dự án A không có tác dụng ở dự án B; tài khoản mới có tập rỗng ở mọi dự án.
- [ ] Chạy test, thấy lỗi. Viết code: người ngoài nhận `Problem(404)` với đúng câu chữ của dự án hoặc lô không tồn tại; thành viên thiếu quyền nhận `Problem(403, "Vai trò của bạn không làm được việc này")`.
- [ ] Commit `feat(auth): vai trò theo dự án và hàm kiểm quyền`.

### Việc 7. Áp quyền vào mọi API

**File:** sửa `api/routes_projects.py`, `api/routes_submissions.py`, `api/deps.py`, `api/schemas.py`; tạo `tests/test_api_access.py`.

| Quyền | API |
|---|---|
| Công khai | `/healthz`, `/readyz`, `POST /api/auth/login`, `POST /api/auth/logout` |
| Đã đăng nhập | `/api/auth/me`, `/api/auth/password`, `GET /api/projects` (chỉ trả dự án có quyền xem) |
| Quản trị hệ thống | `POST /api/projects`, `/api/accounts*` |
| `project.view` | 3 API `GET` theo dự án; 6 API `GET` theo lô, gồm luồng tiến độ `events`; `POST …/sync-review` |
| `kb.propose` | `POST …/raws`, `…/notes`, `…/submissions`, `…/retry`, `…/merge-request` |
| `kb.answer` | `POST …/answers` |
| `project.configure` | `PUT /api/projects/{id}/git` |

**Cung cấp cho việc sau:** `ProjectOut.permissions: list[str]`, `ProjectOut.roles: list[str]`.

- [ ] Viết test:

```python
def test_every_route_declares_its_access(app):
    assert declared_access(app) == EXPECTED

@pytest.mark.parametrize("method,path", INSIDE_A_PROJECT)
def test_outsider_cannot_tell_a_real_project_from_a_missing_one(world, method, path):
    real = world.outsider.request(method, fill(path, world.ids))
    missing = world.outsider.request(method, fill(path, NOTHING))
    assert real.status_code == missing.status_code == 404
    assert real.json()["detail"] == missing.json()["detail"]

@pytest.mark.parametrize("role,method,path", EVERY_ROLE_AND_ROUTE)
def test_role_gets_exactly_what_the_table_says(world, role, method, path): ...
    # thiếu quyền: 403; đủ quyền: khác 401, 403, 404
```

`EXPECTED` là bảng đầy đủ mọi route, nên thêm API mà quên khai quyền thì test lỗi. `INSIDE_A_PROJECT` và `EVERY_ROLE_AND_ROUTE` sinh từ `EXPECTED`. Thêm ba test: chưa đăng nhập thì mọi API không công khai trả 401; danh sách dự án không chứa dự án người đó không tham gia; đang mở `events` mà bị gỡ khỏi dự án hoặc bị khóa thì luồng kết thúc trong một nhịp.

- [ ] Chạy test, thấy lỗi. Thay `project_or_404`, `submission_or_404` bằng hai dependency của Việc 6. `events` kiểm lại phiên và quyền ở mỗi nhịp.
- [ ] Chạy toàn bộ test backend và test hợp đồng OpenAPI.
- [ ] Commit `feat(api): kiểm quyền theo dự án ở mọi API`.

### Việc 8. API thành viên và đổi tên dự án

**File:** tạo `services/members.py`, `api/routes_members.py`, `tests/test_members_api.py`; sửa `api/routes_projects.py`, `api/schemas.py`.

| API | Quyền | Ghi chú |
|---|---|---|
| `GET /api/roles` | Đã đăng nhập | Tên tiếng Việt, mô tả và quyền của từng vai trò, lấy từ `GRANTS` |
| `GET /api/projects/{id}/members` | `members.view` | `{account_id, code, name, is_active, roles}` |
| `PUT /api/projects/{id}/members/{account_id}` | `members.edit` | `{roles}` ít nhất 1; ghi đè cả danh sách nên bấm hai lần không sao |
| `DELETE /api/projects/{id}/members/{account_id}` | `members.edit` | 204 |
| `GET /api/projects/{id}/candidates?q=` | `members.edit` | Tìm tài khoản đang hoạt động theo mã hoặc tên, `q` từ 2 ký tự, tối đa 10 kết quả |
| `PUT /api/projects/{id}` | `project.configure` | `{name}` |

- [ ] Viết test: quản trị dự án A không sửa được thành viên dự án B (404); gỡ vai trò thì mất quyền ở yêu cầu kế tiếp; gỡ quản trị dự án cuối cùng vẫn được vì quản trị hệ thống còn vào được; không thêm được tài khoản đã khóa (409); mỗi thay đổi ghi nhật ký vai trò trước và sau.
- [ ] Bổ sung các API này vào `EXPECTED` của Việc 7.
- [ ] Chạy test, thấy lỗi. Viết code. Chạy lại.
- [ ] Commit `feat(api): quản lý thành viên dự án`.

### Việc 9. Máy chủ Git, token cá nhân, cấu hình kho theo dự án

**File:** tạo `services/git_access.py`, `api/routes_git.py`, `api/schemas_git.py`, một migration, `tests/test_git_access.py`; sửa `db/models.py`, `vault.py`, `githost/__init__.py`, `githost/base.py`, `githost/gitlab.py`, `githost/github.py`, `services/mr.py`, `services/process.py`, `services/accounts.py`, `services/submissions.py`, `worker/runner.py`, `settings.py`, `api/routes_projects.py`.

**Cung cấp cho việc sau:**

- `tables.GitServer(id, kind: "gitlab"|"github", name, base_url)`, `base_url` duy nhất; `tables.GitToken(account_id, server_id, token_sealed, hint, username, expires_at, updated_at)`, khóa chính hai cột đầu.
- `Project.git_server_id`, `git_project`, `git_base_branch` (mặc định `main`) thay `git_host`.
- `git_access.host_as(session, project, account) -> GitHost | None`: kho của dự án, dùng token của đúng người đó. Dự án chưa có kho thì `None`; người đó chưa có token thì `GitTokenMissing`.
- `GitHost.whoami() -> GitIdentity(username, scopes: list[str] | None, expires_at: datetime | None)`.
- `GitHostError.status: int | None`.
- Bỏ `KB_GIT_TOKEN`, `KB_GIT_BASE_URL`, `KB_GIT_BASE_BRANCH`, `KB_GIT_CREDENTIAL_ENV`, `KB_GIT_HOST`, `KB_GIT_PROJECT`.

| API | Quyền | Ghi chú |
|---|---|---|
| `GET /api/git-servers` | Đã đăng nhập | |
| `POST /api/git-servers`, `DELETE …/{id}` | Quản trị hệ thống | Không có API sửa địa chỉ: đổi địa chỉ là gửi token của mọi người sang nơi khác. Xóa khi còn dự án dùng thì 409 |
| `GET /api/me/git-tokens` | Đã đăng nhập | `{server_id, username, hint, expires_at}`, không bao giờ trả token |
| `PUT /api/me/git-tokens/{server_id}`, `DELETE …` | Đã đăng nhập | Gọi `whoami` để kiểm trước khi lưu, tối đa 10 lần mỗi phút |
| `PUT /api/projects/{id}/git` | `project.configure` | `{git_server_id, git_project, git_base_branch}` |

- [ ] Viết test:
  - Token được mã hóa trong DB, không có trong phản hồi, log, nhật ký và thông báo lỗi. Không API nào cho người khác xem, kể cả quản trị hệ thống.
  - Token sai hoặc hết hạn thì 422 kèm cách sửa, và token cũ vẫn giữ. Token GitLab chỉ có quyền đọc hoặc chỉ có `write_repository` cũng 422. Token giới hạn theo repo được nhận; thiếu quyền thì GitLab trả 403 `insufficient_granular_scope` lúc dùng, và ứng dụng nói rõ thiếu quyền gì.
  - GitLab cũ không có `GET /personal_access_tokens/self` (404): vẫn lưu được nếu `GET /user` chạy, bỏ trống ngày hết hạn.
  - Hai người cùng dự án, mỗi người một token: `host_as` gửi đúng token của từng người.
  - Khóa tài khoản thì token Git của người đó bị xóa. Token không theo chuyển hướng HTTP sang địa chỉ khác.
  - Địa chỉ máy chủ phải là `https`, trừ `localhost` và `127.0.0.1`; bỏ dấu `/` cuối trước khi so trùng.
  - `Nhom/KB`, `nhom/kb.git` và `/nhom/kb/` trên cùng máy chủ là một repo nên dự án thứ hai nhận 409, thông báo không nêu tên dự án kia.
  - Dự án có kho mà người bấm chưa có token thì tạo lô, trả lời, chạy lại nhận 409 kèm `code: "git_token_required"`, vì hệ thống cần đọc mã đã có trong kho để cấp mã mới.
  - Migration: dự án cũ dùng GitHub hoặc GitLab được nối vào dòng `git_server` tương ứng (GitLab lấy `KB_GIT_BASE_URL` nếu lúc nâng cấp còn đặt).
- [ ] Chạy test, thấy lỗi. Viết code. Job mang `account_id`; worker mở token lúc chạy và từ chối nếu tài khoản đã khóa. Trước khi viết câu hướng dẫn tạo token, tra danh sách quyền theo từng API của token giới hạn: GitLab ở trang "Fine-grained permissions for REST API", GitHub ở trang fine-grained token. Trang API merge của cả hai không ghi quyền cần có.
- [ ] Bổ sung API mới vào `EXPECTED` của Việc 7. Commit `feat(git): token Git cá nhân và cấu hình kho theo dự án`.

### Việc 10. Mở MR và merge bằng tài khoản của người bấm

**File:** sửa `githost/base.py`, `githost/gitlab.py`, `githost/github.py`, `services/mr.py`, `api/routes_submissions.py`, `api/schemas.py`, `worker/runner.py`, `db/models.py`, `tests/fakehost.py`, `tests/test_githost.py`; tạo một migration, `tests/test_merge.py`.

**Cung cấp cho việc sau:**

- `GitHost.merge_review(number: int, sha: str) -> str` trả mã commit sau merge. GitLab: `PUT /projects/:id/merge_requests/:iid/merge` với `sha`, `should_remove_source_branch`. GitHub: `PUT /repos/{owner}/{repo}/pulls/{n}/merge` với `sha`.
- `mr.merge(session, submission_id, account) -> Submission`.
- Cột `submission.mr_sha`, `mr_error`, `merged_by_id`, `merged_at`.
- `POST /api/submissions/{id}/merge`, quyền `kb.approve`, trả `SubmissionOut` có thêm `mr_error`, `merged_by_name`, `merged_at`.

- [ ] Viết test:
  - BA, Tech lead, Dev leader merge được, kể cả MR do chính mình mở; các vai trò khác và quản trị hệ thống không có vai trò đó nhận 403, và không có lời gọi nào tới Git.
  - Có người đẩy thêm commit vào nhánh sau khi mở MR: Git trả 409, ứng dụng báo "Nội dung trên Git đã khác bản đã kiểm" kèm link, lô giữ nguyên trạng thái.
  - GitLab trả 401, 403, 404, 405, 422: mỗi mã một câu tiếng Việt nói người dùng cần làm gì. Với 405 và 422, đọc thêm `detailed_merge_status` để nói rõ là xung đột, thiếu phê duyệt hay pipeline chưa xong; giá trị lạ hoặc GitLab cũ không có trường này thì dùng câu chung. Với 401, gọi `whoami` để phân biệt token hỏng với tài khoản không được merge.
  - Lần gọi đầu bị ngắt sau khi Git đã merge: ứng dụng đọc lại trạng thái, thấy đã merge thì ghi là merge thành công.
  - Hai người bấm merge cùng lúc: một lần merge, một dòng nhật ký; người sau thấy lô đã merge.
  - Mở MR lỗi thì `mr_error` có lý do và bấm lại được, kể cả khi nhánh đã tạo ở lần trước.
  - Dự án còn MR đang mở thì không đổi được máy chủ, repo hay nhánh gốc (409), nếu không số MR cũ có thể trỏ nhầm sang MR của repo mới.
  - MR mở trước khi nâng cấp không có `mr_sha` thì không merge từ ứng dụng, chỉ dẫn sang Git.
  - Mô tả MR ghi tên và mã của người đề xuất; nhật ký ghi người merge.
- [ ] Chạy test, thấy lỗi. Viết code. Merge gọi thẳng trong API để người bấm thấy kết quả ngay; mở MR vẫn qua worker vì phải ghi nhiều file.
- [ ] Bổ sung vào `EXPECTED`. Commit `feat(git): merge vào kho ngay trong ứng dụng`.

### Việc 11. Web: đăng nhập và đổi mật khẩu

**File:** sửa `components/AuthGate.tsx`, `components/Nav.tsx`, `lib/api.ts`; tạo `components/auth/LoginForm.tsx`, `components/auth/PasswordForm.tsx`, `app/account/page.tsx`, `lib/session.ts`, `tests/session.test.ts`.

**Cung cấp cho việc sau:** `useMe(): Me` gồm `code, name, is_admin, must_change_password, ai_mode`; `lib/api.ts` báo `AuthGate` khi gặp 401.

- [ ] Viết test cho `lib/session.ts`: 401 đưa về đăng nhập; 403 kèm `password_change_required` đưa về màn đổi mật khẩu; 403 thường và 404 giữ nguyên trang.
- [ ] Làm giao diện bằng các thành phần có sẵn trong `components/ui`. Ô nhập có nhãn, `autocomplete="username"`, `current-password`, `new-password`; lỗi đọc được bằng trình đọc màn hình; form giữ mã nhân viên khi sai mật khẩu.
- [ ] Chạy `make web`.
- [ ] Commit `feat(web): đăng nhập bằng mã nhân viên và đổi mật khẩu`.

### Việc 12. Web: trang quản trị hệ thống

**File:** tạo `app/settings/accounts/page.tsx`, `app/settings/git-servers/page.tsx`, `components/git/ServerList.tsx`, `components/accounts/AccountTable.tsx`, `components/accounts/AccountDialog.tsx`, `components/accounts/TemporaryPassword.tsx`; sửa `components/Nav.tsx`.

- [ ] Danh sách có tìm theo mã hoặc tên, trạng thái, nút tạo, đặt lại mật khẩu, khóa hoặc mở khóa, đặt làm quản trị. Khóa và đặt lại mật khẩu phải xác nhận, nêu rõ người đó sẽ bị đăng xuất ngay.
- [ ] Mật khẩu tạm hiện một lần kèm nút sao chép và câu "Đóng cửa sổ này là không xem lại được".
- [ ] Mục **Máy chủ Git**: danh sách, thêm, xóa. Chỗ thêm ghi rõ địa chỉ không sửa được sau khi lưu.
- [ ] Menu chỉ hiện "Quản trị" cho quản trị hệ thống; người khác mở thẳng địa chỉ thì thấy thông báo thiếu quyền.
- [ ] Chạy `make web`. Commit `feat(web): quản trị tài khoản và máy chủ Git`.

### Việc 13. Web: thành viên, cấu hình dự án, ẩn nút theo quyền

**File:** tạo `app/projects/[id]/members/page.tsx`, `components/members/MemberTable.tsx`, `components/members/RoleGuide.tsx`, `components/ProjectSettings.tsx`, `lib/permissions.ts`, `tests/permissions.test.ts`; sửa `app/page.tsx`, `app/projects/[id]/page.tsx`, `app/submissions/[id]/page.tsx`, `components/Upload.tsx`, `components/Questions.tsx`, `components/ReviewPanel.tsx`, `components/GitSettings.tsx`.

- [ ] Viết test cho `can(project, permission)` và `reasonFor(permission)` (câu giải thích ai làm được).
- [ ] Trang Thành viên: tìm người rồi thêm, chọn vai trò bằng ô chọn, gỡ khỏi dự án có xác nhận; tab "Quyền của vai trò" chỉ xem, dữ liệu từ `GET /api/roles`.
- [ ] Trang dự án và trang lô chỉ hiện nút người đó làm được. Form tạo dự án chỉ quản trị hệ thống thấy; người chưa thuộc dự án nào thấy "Bạn chưa được thêm vào dự án nào. Nhờ quản trị dự án thêm mã nhân viên của bạn."
- [ ] Cấu hình kho của dự án: chọn máy chủ Git, repo, nhánh gốc. Bỏ câu nhắc `KB_GIT_TOKEN`.
- [ ] Nút "Mở MR để BA duyệt trên Git" đổi thành "Mở MR đề xuất", kèm chú thích ai được duyệt. Khi `ai_mode` là `none` thì nút "Chuẩn hóa" bị khóa kèm lý do.
- [ ] Chạy `make web`. Commit `feat(web): quản lý thành viên và hiện nút theo quyền`.

### Việc 14. Web: tài khoản Git của tôi và nút merge

**File:** tạo `components/git/MyTokens.tsx`, `components/MergeDialog.tsx`; sửa `app/account/page.tsx`, `components/ReviewPanel.tsx`, `lib/permissions.ts`, `tests/permissions.test.ts`.

- [ ] Trang tài khoản có mục **Tài khoản Git**: mỗi máy chủ một dòng gồm tên người dùng Git, bốn ký tự cuối của token, ngày hết hạn (báo trước 14 ngày). Có link tới trang tạo token của GitLab và ghi quyền cần chọn, ưu tiên token giới hạn theo repo. Ô nhập token kiểu mật khẩu, không điền lại.
- [ ] Trang lô: người có quyền duyệt thấy nút **Duyệt và merge**. Hộp xác nhận nêu số mục sẽ vào kho, repo, nhánh gốc và "Merge bằng tài khoản Git: <tên>". Người khác thấy "Chờ BA, Tech lead hoặc Dev leader duyệt".
- [ ] Chưa có token thì nút dẫn sang trang nhập token rồi quay lại đúng lô. `mr_error` hiện ngay trên trang lô.
- [ ] Viết test cho phần chọn trạng thái nút trong `lib/permissions.ts`: thiếu quyền, thiếu token, chờ mở MR, sẵn sàng merge, đã merge.
- [ ] Chạy `make web`. Commit `feat(web): token Git cá nhân và nút duyệt, merge`.

### Việc 15. Thử trọn luồng, tài liệu, kiểm cuối

**File:** sửa `frontend/e2e/backend.sh`, `frontend/e2e/flow.spec.ts`, `frontend/playwright.config.ts`, `deploy/docker-compose.yml`, `deploy/.env.example`, `docs/ops.md`, `docs/security.md`, `docs/data-model.md`, `docs/architecture.md`, `docs/ba-guide.md`, `README.md`; tạo `frontend/e2e/login.setup.ts`, `frontend/e2e/access.spec.ts`, `docs/adr/0019-app-accounts-and-project-roles.md` (thay ADR-0016 và một phần ADR-0013), `docs/adr/0020-personal-git-tokens-no-shared-ai.md` (thay ADR-0015 và một phần ADR-0010, ADR-0014).

- [ ] E2E chạy ở chế độ `password`, `KB_COOKIE_SECURE=false` vì chạy qua http: `backend.sh` gọi `kb create-admin`, bước chuẩn bị đăng nhập và đổi mật khẩu qua giao diện thật.
- [ ] Kịch bản mới: quản trị tạo hai tài khoản và một dự án, thêm người thứ nhất làm BA; BA tải tài liệu và tạo lô; người thứ hai mở đúng địa chỉ dự án, lô thì thấy "Không tìm thấy"; đổi người thứ hai thành Viewer thì xem được nhưng không có nút tải; khóa BA thì trang đang mở của BA về màn đăng nhập.
- [ ] Kịch bản merge với GitLab giả (`frontend/e2e/gitlab.py`, một máy chủ HTTP nhỏ): lưu token cá nhân, mở MR, Dev không thấy nút merge, BA merge được và lô chuyển "Đã vào kho".
- [ ] Thử tay một lần với GitLab thật bằng repo thử và token do bạn tự nhập. Không có thì ghi rõ là chưa thử.
- [ ] Các trang mới đạt kiểm tra trợ năng axe và không tràn ngang ở 320 và 375 px.
- [ ] `docs/ops.md` ghi rõ: ứng dụng phải đứng sau proxy tự đặt `X-Forwarded-For`, nếu không giới hạn theo địa chỉ mạng bị giả mạo được.
- [ ] `docs/ops.md` có mục nâng cấp: đổi `KB_AUTH_MODE=oauth` thành `password`, chạy migration, `kb create-admin`, `kb link-user`, thêm thành viên cho dự án cũ, mỗi người nhập token Git, bỏ `KB_GIT_*`. Thêm mục quyền cần có trên GitLab và cách giới hạn ai được merge vào nhánh gốc.
- [ ] Chạy `make check cov security openapi web e2e`, thử nâng migration trên bản sao DB đang có, dựng Docker và tự thao tác bằng ba tài khoản khác vai trò.
- [ ] Chạy review bảo mật trên toàn bộ thay đổi của nhánh, sửa lỗi thật.
- [ ] Commit `test(e2e): đăng nhập và phân quyền trọn luồng` và `docs: tài khoản và phân quyền theo dự án`.

## Xong khi

- Người ngoài dự án nhận 404 ở mọi API của dự án và lô, kể cả luồng tiến độ.
- Thêm một API mà quên khai quyền thì test báo lỗi.
- Quản trị tạo tài khoản, dự án, thành viên và máy chủ Git hoàn toàn trên giao diện; chỉ quản trị đầu tiên cần một lệnh.
- BA merge được một lô vào kho ngay trong ứng dụng, và Git ghi đúng tên người đó.
- Không còn đăng nhập GitHub, cấu hình AI chung hay token Git chung trong code, cấu hình và tài liệu vận hành.
