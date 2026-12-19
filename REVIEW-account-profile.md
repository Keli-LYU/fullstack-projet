# GearShare 账户管理实施与自查记录

**分支**　`feature/account-profile`，基于 `main` 的 `b0f2fec`

**日期**　2026-12-19

**状态**　已完成本地自查和验证。尚未发布 PR、进行独立审查或合并。

## 1. 需求与迭代

- 首次请求要求先根据课程和仓库规范规划昵称、改密功能。初稿建议复用现有昵称并允许重名。
- 用户明确要求永久 UUIDv7 主键、全局唯一且可变的展示名、改密后所有设备重新登录。这改变了数据库迁移和授权测试范围。
- 用户补充昵称去首尾空格、忽略大小写判重，同时保留展示大小写。历史重名按最早注册优先，其他人自动分配唯一后缀并记录。
- 用户确认实施计划后，在独立分支按[规格](docs/features/account-profile/fiche.md)和[计划](docs/features/account-profile/plan.md)分步实现。未收集真实用户满意度或可用性调查结果。

## 2. 自查发现与修正

| 检查位置 | 发现 | 处理与验证 |
|---|---|---|
| `backend/app/core/security.py` 与 `api/deps.py` | 原有解码逻辑只接受数字主体，改密只改哈希会让旧 JWT 继续生效 | 校验 UUIDv7 和账户版本，签发独立的令牌 ID。两次实际登录取得不同令牌后，改密使两者同时失效 |
| `backend/app/repositories/user.py` | 认证已将用户载入 ORM 会话，等待锁后仍可能拿到旧对象 | 行锁读取时强制刷新，服务比较加锁前的版本。两个事务已读取同一旧版本时，只有一个改密成功 |
| `backend/alembic/versions/` | 按顺序为重名者直接加后缀，可能抢占原有昵称。只比较昵称文本也无法识别用户曾主动改回系统分配名 | 先保留全部原名。触发器在昵称实际变更时标记主动编辑。测试覆盖已有后缀、Unicode、时间相同、空时间、超长后缀截断及降级 |
| `backend/tests/conftest.py` 与 `alembic/env.py` | `create_all` 不会改造已有测试表，无法证明旧版数据库能升级 | 普通测试用独立临时库，迁移测试注入专用引擎并实际运行 Alembic。测试数据库用户需具备建库权限 |
| `frontend/app/routers/auth.py` | 旧注册表单把每次 409 都解释为邮箱重复 | 分别呈现英文邮箱与昵称冲突提示，未知冲突使用通用提示。前端测试同时验证错误时不回填密码 |
| `backend/app/models/` | Ruff 报告关联类型的前向引用缺少声明 | 补入仅类型检查时导入的模型名称，避免运行时循环导入。保留原有价格校验的 ValueError，使非法布尔值继续返回 422 |

## 3. 实测结果

验证使用独立的 Compose 项目 `gearshare-account-check`、PostgreSQL 17、Python 3.12 和合成数据。没有连接原项目的业务数据卷。

| 检查 | 结果 |
|---|---|
| 改动前基线 | 后端 226 通过，前端 17 通过 |
| 构建和启动 | `docker compose -p gearshare-account-check up -d --build --wait` 成功 |
| 后端 | 284 通过。4 条原有警告来自 Starlette 依赖弃用及测试刻意使用短密钥的场景 |
| 前端 | 25 通过 |
| 迁移 | 4 个迁移测试通过，包含空库、旧数据往返、空白旧名中止、映射不一致拒绝升级。`alembic check` 无差异 |
| 静态检查 | 变更 Python 文件的 Ruff 检查通过。全仓库 Python 的 E9 和 F 规则通过。`git diff --check` 通过 |
| 追踪 | 核对规格、计划和 Python 测试定义，17 条验收标准都有同名测试 |

Safari 无痕窗口中从账户页跳转登录，完成临时注册、登录返回、修改昵称、修改密码和核对登录页提示。多设备场景使用三个独立 HTTP Cookie 会话，走实际前端、API 和数据库。A 在两处登录，B 预约 A 的物品，B 无权代替 A 完成借用。A 完成后 B 留下五星评价。改名后评分与归属保留。改密后 A 的两个旧会话均失效，B 保持登录，A 的旧密码被拒绝、新密码可登录。

<a id="rollout"></a>
## 4. 上线与回滚

1. 升级前暂停写入，保留完整、已核验的数据库备份。在副本上估算锁表时间，检查历史重名数量。后端入口会自动升级。要先验证脚本可用 `docker compose run --rm --entrypoint pytest backend tests/test_migrations.py -v` 绕过入口。该命令只在独立测试库执行迁移。
2. `7d48cb62a3fe` 建立昵称唯一键。纯空白旧名会中止迁移并列出待处理的旧 ID。`d3acdf6f792a` 切换用户主键和两个外键。客户端需按字符串处理用户 ID，所有用户需重新登录。
3. 用受限数据库连接核对改名清单。真实清单及身份映射不得提交到 Git。清单仅记录自动调整的名称，后续主动改名由标记区分。

   ```sql
   SELECT legacy_id, user_id, original_name, assigned_name, reason, manually_changed
   FROM account_migration.name_changes
   ORDER BY legacy_id;
   ```

4. 回退前停止应用写入并备份当前数据和清单。使用本分支镜像执行 `docker compose run --rm --entrypoint alembic backend downgrade 41ec7fbba9d2`，确认数据后切回旧代码。重新启动认证服务前轮换环境 JWT 密钥，旧版本没有会话版本检查。
5. 降级会恢复整数主外键和序列，保留新增用户及已修改的密码哈希，移除改名清单。特意保留私有表 `account_migration.user_id_map`，包含旧 ID、UUID 和邮箱，保证同库重新升级时复用原 UUID。再次升级会核对映射，冲突时应恢复已核验的备份。跨库恢复需连同该 schema 一起备份和还原。

## 5. PR 审查重点

- 验证其他账户不能通过指定用户 ID、认领旧昵称或复用旧登录取得物品和预约的权限。
- 在独立副本核对迁移后的记录总数、外键、评分和重名处理，确认回滚后新注册用户仍可正常登录。
- 核对真实数据规模下的停写窗口、映射与清单访问权限和保留期限。这些尚未在真实环境测量。
