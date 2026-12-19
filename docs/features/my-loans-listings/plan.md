# 实施计划 — My Loans & My Listings

**功能规格**　[fiche.md](fiche.md)

**状态**　已实施，本地验证通过，待独立审查

**分支**　`feature/my-loans-listings`，起点为账户功能 `b8a8531`。

## 1. 实施范围

US-01 至 US-07。收益快照和节省金额延后，原因见规格第 6 节。

## 2. 已定决策

用户确认按推荐方案执行。看板直接取消和确认归还，评价沿用详情。下架后网站公开列表仅请求可用物品，保留详情、已有预约和现有 API 查询能力。只可删除从未有预约的物品。统计使用已存状态，不按日期推断。当前价格不用于计算历史金额。

新增独立的只读接口，保留 GET /reservations 的既有响应与排序。Pydantic 验证角色、状态和分页，JWT 决定本人。静态路径先于动态编号匹配。成功读取或更新 200，删除 204。无认证 401、越权 403、缺失 404、业务冲突 409、无效输入 422。网页提交成功后 303 跳转至本地页面。

## 3. 实施步骤

每步单独提交，用第 4 节的测试核对结果。以下命令均从仓库根目录执行。

### 步骤 1 — 保护历史

在 `backend/app/services/item.py` 和 `repositories/item.py` 复用预约创建所用的物品行锁，先验证所有者，再检查预约是否存在。任意状态都阻止删除。覆盖 AC-06.1 至 06.3，包括并发和评价保留。

```bash
docker compose run --rm backend pytest tests/test_items.py -v
```

### 步骤 2 — 双角色历史

在 `backend/app/{schemas,services,repositories}/reservation.py`、`routers/reservations.py` 提供 GET /reservations/history。先按角色和可选 statut 过滤，再按编号倒序分页。联表取物品标题、对方昵称和评价标记。覆盖 US-01 至 US-03。

```bash
docker compose run --rm backend pytest tests/test_loan_history.py tests/test_reservations.py tests/test_avis.py -v
```

### 步骤 3 — 本人物品与统计

在后端 item 和 reservation 对应的四层增加 GET /items/mine 和 GET /reservations/stats。个人物品列表返回全量总数、可用数和当前页，状态统计按角色聚合。核对 OpenAPI 的认证声明。覆盖 US-04、US-05、US-07 及 AC-01.2。

```bash
docker compose run --rm backend pytest tests/test_dashboard.py tests/test_auth.py -v
```

### 步骤 4 — My Loans

修改 `frontend/app/api_client.py`、`main.py`、`routers/loans.py`、`templates/base.html`、`templates/loans/history.html`、共享模板及 `static/style.css`。支持角色切换、筛选、计数、翻页、取消、物主确认、详情评价链接及错误反馈。覆盖 US-01 至 US-03 和 US-07。

```bash
docker compose run --rm frontend python -m unittest discover -s tests -p test_loans.py -v
```

### 步骤 5 — My Listings

修改前端 API 客户端、`routers/items.py`、导航、`templates/items/` 和样式。预填编辑并复用创建表单，单独切换可用性，确认页提交删除。未登录跳转、越权拒绝、冲突提示、校验回填均须验证。覆盖 US-04 至 US-07 及 AC-01.2。

```bash
docker compose run --rm frontend python -m unittest discover -s tests -p test_listings.py -v
```

### 步骤 6 — 回归及审阅

检查变更与验收表，更新 README 和 [审阅记录](../../../REVIEW-my-loans-listings.md)，记录实际验证和限制，提交 PR 供审查。保留用户的合并决定。

验收时发现网站公开列表只显示前 20 件。为满足 AC-05.4，在 `frontend/app/api_client.py`、`routers/items.py`、`templates/items/list.html` 增加公开列表翻页，并在 `frontend/tests/test_listings.py` 覆盖重新上架的物品位于第 2 页的情况。

```bash
docker compose up -d --build
docker compose run --rm backend pytest
docker compose run --rm frontend python -m unittest discover -s tests -v
docker compose run --rm backend alembic check
git diff --check b8a8531
```

## 4. 验收标准与测试的对应关系

下表列出 20 项验收标准的主要自动化测试，实际执行结果见审阅文档。

| 验收标准 | 测试 | 步骤 |
|---|---|---|
| AC-01.1 | `test_ac_01_1_borrower_history` | 2, 4 |
| AC-01.2 | `test_ac_01_2_anonymous_401` | 2–5 |
| AC-02.1 | `test_ac_02_1_owner_history` | 2, 4 |
| AC-02.2 | `test_ac_02_2_complete_forbidden` | 2, 4 |
| AC-02.3 | `test_ac_02_3_owner_complete` | 2, 4 |
| AC-02.4 | `test_ac_02_4_cancel_once` | 2, 4 |
| AC-03.1 | `test_ac_03_1_status_pagination` | 2, 4 |
| AC-03.2 | `test_ac_03_2_invalid_filter_422` | 2, 4 |
| AC-04.1 | `test_ac_04_1_my_listings` | 3, 5 |
| AC-04.2 | `test_ac_04_2_exclude_other_items` | 3, 5 |
| AC-05.1 | `test_ac_05_1_edit_listing` | 3, 5 |
| AC-05.2 | `test_ac_05_2_edit_forbidden` | 3, 5 |
| AC-05.3 | `test_ac_05_3_unlist_blocks_booking` | 3, 5 |
| AC-05.4 | `test_ac_05_4_relist_item` | 3, 5 |
| AC-05.5 | `test_ac_05_5_invalid_edit` | 3, 5 |
| AC-06.1 | `test_ac_06_1_delete_unused_item` | 1, 5 |
| AC-06.2 | `test_ac_06_2_preserve_history_409` | 1, 5 |
| AC-06.3 | `test_ac_06_3_delete_forbidden` | 1, 5 |
| AC-07.1 | `test_ac_07_1_completed_count` | 3–5 |
| AC-07.2 | `test_ac_07_2_private_stats` | 3 |

## 5. 迁移与回滚

无数据库变更，无需 downgrade。撤回时先回退前端，再撤回新增只读接口，保留步骤 1 的删除保护。下架可通过重新上架恢复，已确认的永久删除只能从备份恢复。

## 6. 手动验收

1. 访客直接访问两个看板，确认跳转登录。用 A 创建两件物品并编辑价格。
2. B 预约第一件，A 和 B 在各自视角核对对方、日期、筛选与状态。
3. A 下架，确认网站公开列表隐藏，详情与原预约保留。重新上架，测试取消和完成两笔不同的预约。
4. B 进入已完成的记录评价，A 核对累计次数和不可删除提示。A 取消一次删除确认，再删除从未预约的第二件。
5. 用无关账户检查隔离，检查空状态、窄屏布局和翻页。记录哪些步骤已经实测。
