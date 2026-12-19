# 实施计划 — Account & Profile

**功能规格**　[fiche.md](fiche.md)

**状态**　已实施，本地验证通过，待独立审查

**分支**　`feature/account-profile`

## 1. 实施范围

覆盖 US-01 固定账户身份与历史迁移、US-02 个人资料和唯一昵称、US-03 修改密码并退出所有设备。保留邮箱登录和现有资源 URL。范围外事项见规格第 5 节。

## 2. 已定决策

- 用户确认注册时生成不可变 UUIDv7，作为用户表主键。物品、借用和评价归属始终依据用户 ID，页面用当前昵称展示身份。
- 用户确认昵称可随时修改，全站唯一，比较前去首尾空格、忽略大小写，展示保留大小写。历史重名由最早注册者保留，其余加唯一后缀并记录清单。
- 用户确认改密后本人所有设备重新登录。

**实现细节**　保留字段名 `users.id` 和 JSON 的 `id`，改为 PostgreSQL UUID 和 JSON UUID 字符串。昵称沿用 `display_name`，去首尾空格后校验 1–80 字符，以 Python `casefold()` 生成独立的 `display_name_key`，用非空文本列和具名唯一约束保证并发唯一。旧昵称在改名提交后释放。自动后缀从 `-2` 开始。改密要求当前密码正确、新密码不同且为 12–128 个字符，前端要求二次确认。

## 3. 实施步骤

功能分支按以下步骤提交。实际验证记录见 [账户管理审阅记录](../../../REVIEW-account-profile.md)。各步在独立环境验证，迁移脚本审查前不要启动会自动升级数据库的后端入口。

### 步骤 1 — 准备身份生成和重名分配规则

**文件**　`backend/requirements.txt`、`backend/app/core/identity.py`、`backend/tests/test_identity.py`、`backend/tests/test_migrations.py`。

- 在 Python 3.12 容器内验证并固定提供 [uuid6.uuid7()](https://pypi.org/project/uuid6/) 的依赖版本。每次注册独立生成 UUIDv7。统一昵称展示值和比较键的计算。
- 为迁移准备固定版本的分配逻辑。按 `created_at ASC NULLS LAST, id ASC` 决定优先级。同组首位保留原名。先预留所有组的原名键，再按顺序尝试 `-2`、`-3` 等，先为后缀留足长度再截断原名，每次重新检查规范化键，跳过已占用项。
- 用合成数据验证 `Alice`、` alice `、`ALICE`、已存在的 `Alice-2`、同一时间、空时间、Unicode 大小写和 80 字符边界。异常空白历史昵称在预检中单列，禁止静默丢弃账户。

**验证**　支撑 AC-01.1、AC-01.3、AC-01.5、AC-02.5。

```bash
docker compose build backend
docker compose run --rm --entrypoint pytest backend tests/test_identity.py
```

### 步骤 2 — 在整数主键仍可用时落实昵称唯一性

**文件**　新增 `backend/alembic/versions/7d48cb62a3fe_unique_display_name.py`，修改 `backend/app/models/user.py`、`schemas/user.py`、`repositories/user.py`、`services/auth.py`、`core/exceptions.py`、`frontend/app/routers/auth.py` 及注册和迁移测试。

- 从 `41ec7fbba9d2` 新建迁移，锁定写入后补齐比较键，按步骤 1 的固定规则处理旧昵称。写入内部改名清单，含旧用户 ID、原名、新名和调整原因，步骤 3 补齐 UUID。增加主动改名标记，步骤 4 中首次主动改名时同事务更新标记，区分后续改回自动分配名的情况。核对后再启用非空及唯一约束。迁移不能依赖未来可能变化的应用校验代码。
- 注册、测试工厂及 ORM 插入路径同步生成昵称键。注册服务按约束名分别处理邮箱与昵称冲突，统一返回 409，前端区分英文提示。不要把未知数据库错误误报为重名。
- 验证旧数据升级和回滚，以及并发注册同一规范化昵称时只有一个账户创建成功。

**验证**　覆盖 AC-01.3、AC-01.5。先执行第 5 节的独立迁移测试，再在干净测试库执行以下命令。

```bash
docker compose run --rm backend pytest tests/test_auth.py tests/test_identity.py
docker compose run --rm frontend python -m unittest discover -s tests -p test_auth.py -v
```

### 步骤 3 — 同步切换 UUID 主键、授权和 API 契约

**文件**　新增 `backend/alembic/versions/d3acdf6f792a_uuid_users.py`，同步 `backend/app/models/{user,item,reservation}.py`、对应 schemas、`core/security.py`、`api/deps.py`、`routers/auth.py`、评价服务及仓储、`backend/tests/` 和 `frontend/tests/test_avis.py`。

- 首次为每个旧用户生成一个 UUIDv7，回滚后重新部署时，由迁移读取保留在私有 schema 中的映射，核对旧 ID 和邮箱后复用原 UUID。保存旧整数与 UUID 的一一映射供回滚及改名核对。临时列按映射回填两个外键，逐行核对后切换主键和引用。恢复非空、索引及原删除行为，物主为 CASCADE，借用者为 NO ACTION。物品、预约、评价自身 ID 仍为整数。
- 用户表新增 `token_version`，非空，默认 0。登录签发的 JWT 使用 UUID 字符串作为 `sub` 并包含版本。每次登录生成独立的 `jti`，同一秒登录的会话也能区分。认证依赖检查签名、有效期、UUIDv7 格式、账户存在及版本一致性。旧整数令牌和缺版本令牌返回 401，首次部署需全员重新登录。
- `UserRead.id`、`OwnerRead.id`、`owner_id` 和 `borrower_id` 统一切换。注册和账户写操作拒绝身份字段。创建、查询、预约、取消、完成及评价继续以 `CurrentUser` 判断归属。核对模板 `viewer.id` 与两个外键的字符串比较。
- 替换固定用户数字的夹具及断言，区分 ORM UUID 与 JSON 字符串。保留原有无权操作和令牌异常测试，更新 JWT 声明集合断言。迁移和使用新身份的调用方同一提交交付，避免混用两种 ID 类型。

**验证**　覆盖 AC-01.1 至 AC-01.4，支撑 AC-02.2、AC-02.6 和 AC-03.1。执行第 5 节往返验证及以下回归。

```bash
docker compose run --rm backend pytest
docker compose run --rm backend alembic check
docker compose run --rm frontend python -m unittest discover -s tests -v
```

### 步骤 4 — 开放本人昵称修改

**文件**　`backend/app/{schemas/user,repositories/user,services/auth,routers/auth}.py`、`backend/tests/test_account.py`、`backend/tests/test_auth.py`、`backend/tests/test_items.py`。

- 复用 `GET /auth/me`。新增 `PATCH /auth/me`，只接受 `display_name`，Pydantic 拒绝额外字段。服务仅更新当前用户的展示名及比较键，成功返回 200 和 `UserRead`。本人同名或只改大小写允许保存。
- 缺少认证返回 401，昵称占用返回 409，无效输入返回 422。用两个独立事务验证改名与注册竞用同一昵称，失败方的资料保持原值。重新查询物品详情、预约和评价验证归属。

**验证**　覆盖 AC-01.4、AC-02.1 至 AC-02.6。

```bash
docker compose run --rm backend pytest tests/test_account.py tests/test_items.py tests/test_auth.py
```

### 步骤 5 — 实现改密和本人全设备退出

**文件**　`backend/app/{schemas/user,repositories/user,services/auth,routers/auth,core/exceptions}.py`、`backend/tests/test_account.py`、`backend/tests/test_auth.py`、`backend/tests/test_security.py`。

- 新增 `POST /auth/me/password`，仅接收 `current_password`、`new_password` 两个秘密字段。服务在事务内锁定并重新读取当前用户，核对会话版本，使用现有密码验证与哈希函数。写入新哈希并将版本加一，任一步失败均回滚。成功仅返回 200 和确认信息。
- 登录失效返回 401，已登录但当前密码错误返回 403，新旧相同返回 409，格式无效返回 422。更新 OpenAPI 受保护路由断言。用真实注册账户、两次登录及另一账户验证撤销范围，另测并发改密仅一次成功和错误响应不回显凭据。

**验证**　覆盖 AC-01.4、AC-03.1 至 AC-03.3、AC-03.5、AC-03.6。

```bash
docker compose run --rm backend pytest tests/test_account.py tests/test_security.py tests/test_auth.py
```

### 步骤 6 — 接入英文账户页并完成回归

**文件**　`frontend/app/api_client.py`、`routers/account.py`、`main.py`、`templates/base.html`、`templates/account/profile.html`、`templates/auth/connexion.html`、`static/style.css`、`frontend/tests/test_account.py`。

- 登录后显示 “Account”。`GET /account` 通过 API 读取本人昵称及只读邮箱。页面的 “Save changes” 和 “Change password” 分别提交到独立前端 POST 路由，不向用户展示 UUID。
- 确认密码不一致时本地拒绝。改名后 303 返回账户页。改密后清 Cookie，303 跳转至登录页，显示 “Password changed. Please sign in again.”。过期会话回登录页并保留账户页作为返回地址。所有错误用英文，禁止回填密码。
- 以 TestClient 和模拟 API 验证 Cookie、令牌转发、身份隔离、重定向及错误提示。按照第 6 节浏览器验收。记录实际测试、提示词迭代与审查结论，按 README 准备 PR 和独立审查。

**验证**　覆盖 AC-02.1 至 AC-02.6 和 AC-03.1 至 AC-03.6 的页面行为。

```bash
docker compose up -d --build
docker compose run --rm frontend python -m unittest discover -s tests -v
docker compose run --rm backend pytest
docker compose run --rm backend alembic check
git diff --check
```

## 4. 验收标准与测试的对应关系

下表 17 条验收标准均已绑定实际通过的测试。前端另行覆盖后端标准对应的页面反馈。

| 验收标准 | 对应测试 | 步骤 |
|---|---|---|
| AC-01.1 | `test_ac_01_1_registration_assigns_stable_uuid7` | 1、3 |
| AC-01.2 | `test_ac_01_2_migration_preserves_ownership_and_reviews` | 3 |
| AC-01.3 | `test_ac_01_3_migration_resolves_and_records_collisions` | 1–3 |
| AC-01.4 | `test_ac_01_4_reject_supplied_identity` | 3–5 |
| AC-01.5 | `test_ac_01_5_registration_rejects_taken_name` | 2 |
| AC-02.1 | `test_ac_02_1_view_own_account` | 4、6 |
| AC-02.2 | `test_ac_02_2_rename_preserves_ownership` | 4、6 |
| AC-02.3 | `test_ac_02_3_save_own_name_or_case_change` | 4、6 |
| AC-02.4 | `test_ac_02_4_only_one_user_claims_name` | 4、6 |
| AC-02.5 | `test_ac_02_5_reject_invalid_profile` | 4、6 |
| AC-02.6 | `test_ac_02_6_profile_requires_login` | 4、6 |
| AC-03.1 | `test_ac_03_1_change_revokes_only_own_sessions` | 3、5、6 |
| AC-03.2 | `test_ac_03_2_wrong_password_preserves_sessions` | 5、6 |
| AC-03.3 | `test_ac_03_3_reject_reused_or_invalid_password` | 5、6 |
| AC-03.4 | `test_ac_03_4_mismatch_stops_submission` | 6 |
| AC-03.5 | `test_ac_03_5_password_change_requires_login` | 5、6 |
| AC-03.6 | `test_ac_03_6_never_echo_passwords_or_hashes` | 5、6 |

## 5. 迁移与回滚

1. 仅追加修订。先审查升级与降级脚本。后端入口自动执行升级，普通 pytest 使用 `create_all`，两者都不能代替旧库迁移演练。使用独立临时 PostgreSQL 库，测试夹具须验证库名以 `_test` 结束且与应用库不同。切换模型后使用全新测试库，避免复用旧整数表。
2. 执行 `docker compose run --rm --entrypoint pytest backend tests/test_migrations.py -v`。测试内部使用 Alembic 先升至 `41ec7fbba9d2`，写入合成账户、重名、物品、预约和评价，再升级至 head。验证 UUID 版本、唯一性、外键、删除策略、历史关系、改名清单及计数。再新增账户和借用，模拟主动改名，降至旧版本并使用保留的映射重新升级，核对原 UUID、主动改名及新旧记录归属。另测空库从零启动。
3. 回滚前停止写入，保存身份映射、改名清单及一致性备份。按映射恢复原整数 ID，给升级后注册者分配未使用的整数并修正序列，重建两个外键及索引。撤销昵称唯一约束后，仅对未主动改名且仍保留自动分配名的账户恢复旧名，保留后续主动改名和已更新的密码哈希。
4. 回退旧版认证时轮换环境 JWT 密钥，避免仍在有效期内的旧整数令牌重新生效。完整降级会移除 UUID 和会话版本，重新上线时使用保留的映射复用既有 UUID。无法验证映射时停止切换并恢复已核验的备份。真实清单和备份不得提交到仓库。

## 6. 手动验收

1. 用两个浏览器登录账户 A，另开独立会话登录 B。A 发布物品，B 预约，完成一次借用并留下评价。
2. A 修改昵称，刷新旧物品页确认名称更新、原评分保留。确认 B 无法使用 A 的名称变体或管理 A 的物品。确认 A 只调整大小写成功。
3. 在注册页尝试占用相同昵称，核对英文反馈。分别测试空白昵称、错误当前密码、密码重复及确认不一致，检查原资料和登录仍有效。
4. A 成功改密后，两个旧会话再访问受保护页面均须登录。旧密码失败，新密码成功，B 仍可正常操作。匿名访问账户页应跳转登录。
