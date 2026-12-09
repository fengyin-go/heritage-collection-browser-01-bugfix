# 非遗传承协作台

传承人、保护单位和文旅主管协同登记非遗项目、跟踪传承活动、组织展演评估并管理传习基地。

这是一个前后端分离的管理平台：前端 Vue 3 + Vite + TypeScript，后端 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 项目登记 | `item_registry` | 非遗项目 | 项目名称、所属类别、保护级别 |
| 传承人管理 | `inheritor` | 传承人 | 姓名、传承项目、认定级别 |
| 传习活动 | `teaching_activity` | 活动记录 | 活动主题、主讲传承人、参训人数 |
| 展演组织 | `exhibition` | 展演计划 | 展演名称、参展项目、举办日期 |
| 传承评估 | `evaluation` | 评估记录 | 评估对象、评估指标、评估得分 |
| 技艺建档 | `skill_archive` | 建档记录 | 技艺名称、所属项目、记录形式 |
| 传习基地 | `workshop` | 基地 | 基地名称、依托单位、传习项目 |
| 扶持申报 | `grant_apply` | 申报单 | 申报项目、申报主体、申请金额 |
| 突发应对 | `event_emergency` | 应对记录 | 涉及项目、突发事件、发生时间 |
| 宣传报道 | `media_coverage` | 报道记录 | 报道主题、媒体名称、报道类型 |
| 交流访问 | `exchange_visit` | 访问记录 | 来访单位、交流主题、来访日期 |
| 文创开发 | `product_dev` | 文创产品 | 产品名称、设计来源、开发单位 |
| 学术研究 | `research` | 研究成果 | 研究课题、研究对象、研究人员 |
| 数字化采集 | `digitization` | 采集单 | 采集对象、数据类型、采集设备 |
| 民俗节庆 | `festival` | 节庆记录 | 节庆名称、举办地区、举办时段 |
| 青年培养 | `young_talent` | 学员 | 学员姓名、学习项目、指导教师 |
| 保护区域 | `site_protection` | 区域记录 | 区域名称、覆盖村寨、核心技艺 |
| 国际合作 | `internation` | 合作记录 | 合作方、合作主题、合作形式 |
| 社会捐赠 | `donation` | 捐赠记录 | 捐赠方、捐赠内容、评估价值 |
| 巡查记录 | `patrol_log` | 巡查记录 | 巡查区域、巡查项目、巡查日期 |

## 技艺建档 ↔ 数字化采集 归档关联（串单修复）

旧版 Flow 4 按「技艺名称 ↔ 采集对象」做子串模糊匹配，同前缀且名称仅末尾多
「续页」的另一张采集单会被同一笔归档同时改写存储位置。现改为**稳定编号精确关联**：

- 技艺建档记录带 `建档编号`（原建档号，如 `AR-81`），数字化采集单带 `采集编号`
  （采集原编号，如 `G-7`、`G-8`）；未显式填写时后端按主键兜底 `AR-<id>`/`G-<id>`。
- 技艺建档点击「审核归档」会弹出**归档核对**弹窗，必须显式选择本笔归档对应的那一张
  采集单；动作请求体扩展为 `POST /api/skill_archive/{id}/actions` 携带
  `collection_no` / `collection_id`（也支持 `collection_codes` 多单）。
- 关联登记在 `app/services/archive_link.py` 的线程安全注册表中，唯一键为
  `(archive_id, collection_id)`：同一原建档号重试只记一次（`created_links=0`、
  `reused_links=1`），并发两笔归档各自只写本笔所选采集，另一笔保持原状。
- 内容核对闸门：采集单 `资料核对 != 已核准`（如只校对标题的录音 G-8「待整理」）时，
  归档在状态流转前被拦截，不会写入「已归档至档案库」位置。可先归档已核准照片
  （AR-81 → G-7 照片先行，档案状态显示「部分入档（待补：G-8）」），也可让原档保持
  待补、等 G-8「完成内容核对」后按同一 AR-81 原号继续关联；G-7 不二次归档。
- 对账与借阅接口：`GET /api/archive-links`（可按 `archive_no`/`collection_no` 过滤）、
  `GET /api/archive-links/borrowable?only_available=true`（只返回已核准且建档已归档的
  真实可借资料；未核对录音与同名开头的其它档 AR-82/G-9 不参与）。
- 两个工作台页面都有「归档关联核对」面板，归档列表的 `建档编号/归档范围` 与采集工作台的
  `采集编号/原建档编号/存储位置` 逐行对得上。
- 种子数据已内置验收剧本：AR-71/AR-72 与同前缀续页对 G-11/G-12（并发+700ms 延迟），
  AR-81 + G-7（已核准照片）+ G-8（待整理录音），以及同名开头的 AR-82 + G-9。

Chromium 全场景核验脚本（Playwright + 系统 Chromium，含 700ms 延迟路由、双入口并发、
丢答复重试与 AR-81 完整剧本，36 项断言）：

```bash
# 先启动后端(8000)与前端(5173)，再：
/opt/s11-browser/bin/python /workspace/e2e/archive_scenario.py
```

后端回归：`cd backend && .venv/bin/python -m pytest tests/ -q`（含
`tests/test_archive_link.py` 并发、幂等、核对闸门与 HTTP 契约）。

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 每个模块仍保留独立`backend/app/services/<模块>.py`；纯前端保留
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

