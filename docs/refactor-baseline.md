# 前端重构基线（P0）

> 分支：`feat/vue3-refactor`　基线提交：`cf73e4b`（v1.0.0）　采集时间：2026-12-21
> 本文件记录 **Vue 3 重构前旧版前端**（`index.html` + `assets/app.js` + `assets/stage_features.js`）的可观测行为与对外契约。P1–P7 各阶段以此为对照验收标准；P7 切换上线前须逐项复核。

## 0. 如何复现 / 更新基线

```bash
node docs/baseline/capture-baseline.mjs   # 零依赖；需本机 Chrome/Edge（或 CHROME_PATH）
```

- 脚本在本进程内起只读静态服务器，用无头 Chrome **真实运行旧版页面**，按 20 个 hash 场景抓取渲染后 DOM，输出机器可读快照 [legacy-snapshot.json](baseline/legacy-snapshot.json)（含每个列表前 30 项顺序、排名号、同曲版本数、KTV 徽章文本）。
- 采集使用全新浏览器配置（`localStorage` 为空），记录的是**无本地隐藏、无站长暂存、非站长模式下的基线值**。
- **运行环境说明**：脚本依赖本机 Chrome / Edge（按默认安装路径自动探测，也可通过环境变量 `CHROME_PATH` 显式指定）。在无浏览器环境或常规 CI 中默认不运行本脚本；若后续在 GitHub Actions 中纳入回归对比，需显式安装 Chromium 并传入 `CHROME_PATH`（或在无浏览器时跳过）。
- **数据会随管线更新漂移**（`sync-bili-ktv.yml` 每 12h 提交）。新旧版对比必须基于**同一数据快照**；若分支 rebase 到更新的 main，先在旧版上重跑本脚本刷新基线，再对比新版。

## 1. 数据快照（直接读取管线产物）

| 项 | 值 |
|---|---|
| `songs.json` updatedAt | 2026-12-20T17:54:15Z（`songs.js` 与 `songs.json` 内容一致 ✅） |
| 曲目 / 原创 / 翻唱 / 合作 / 单人 | 3,534 / 1,743 / 1,791 / 908 / 2,626 |
| 成员 | 77；总播放 7,271,274,048 |
| 版本类型 | mv 3,324 · live 80 · short 83 · topic 47；非主版本 79 |
| 晓组织 | 148 首（原创 20 / 翻唱 128），10 人 |
| `ktv_videos.js` updatedAt | 2026-12-20T16:10:51Z；原始 426 条，UP 主 51 位，站长 UID `399214913` |
| KTV 审核分布 | published/core_whitelist **253** · published/trusted_uploader **98** · pending/pending_review **63**（38 位外部 UP） · rejected/tier3_non_ktv **12** |
| `ktv_coverage.js` | bySong 516 条；全库 exact **331** / other **185** / missing **3,018**（仅计 published） |
| `ktv_overrides.json` | approved 0 · rejected 0 · trusted_uploaders 1（`510429025` HanayumeCh） |

## 2. 渲染基线（旧版真实运行结果）

**所有场景下 Tab 计数一致**：总榜 3,534 · 原创 1,743 · 翻唱 1,791 · 合作 908 · 成员 77 · KTV **351** · 晓组织 148；顶栏总播放 `72.71 亿`（见快照 `statViews`）。

| 场景 | hash | 结果 |
|---|---|---|
| 默认（无 hash） | — | 落在 `all`；找到 3,455 首（另折叠 79 个同曲版本），首屏 100 行，"再看 100 首" |
| 总榜 | `#tab=all` | 同上；Top3：`8ZP5eqm4JqM`(+1 版本，他版 KTV) / `KfZR9jVP6tw` / `N029UUlH1Dc` |
| 原创 | `#tab=original` | 1,682 首（折叠 61） |
| 翻唱 | `#tab=cover` | 1,783 首（折叠 8） |
| 合作 | `#tab=collab` | 897 首（折叠 11） |
| KTV 未做 | `#tab=all&ktv=missing` | 2,954 首（折叠 64） |
| KTV 仅他版 | `#tab=all&ktv=other` | 184 首（折叠 1） |
| KTV 已有同版 | `#tab=all&ktv=exact` | 321 首（折叠 10） |
| 播放 ≥10M | `#tab=all&minViews=10000000` | 123 首（折叠 1） |
| 未做 + ≥10M | `#tab=all&ktv=missing&minViews=10000000` | 81 首，无分页 |
| 翻唱 + 同版 | `#tab=cover&ktv=exact` | 83 首 |
| 成员目录 | `#tab=members` | 77 张成员卡 |
| 成员单人 | `#tab=members&member=Sakura+Miko` | 单人 51 首；合作入口 38 |
| 成员合作 | `…&memberView=collab` | 合作 38 首 |
| 成员单人（含折叠） | `#tab=members&member=Hoshimachi+Suisei` | "107 首（+3 版本）"，模式计数 110 / 合作 62 |
| 旧式链接（无 tab） | `#member=Usada+Pekora` | 自动进入成员页，单人 10 首 / 合作 30 |
| KTV 专区 | `#tab=ktv` | 351 个卡片；统计"收录 UP 主 51 · KTV 字幕作品 351 · 累计播放 17.5 万"；默认按最新发布 |
| KTV 按演唱者 | `#tab=ktv&ktvPerformer=member%3ASakura+Miko` | 16 个 |
| 晓组织 | `#tab=akatsuki` | 148 首 |
| 非法 tab | `#tab=doesnotexist` | 回退到 `all` |

一致性自检：`exact 321+10 = 331`、`other 184+1 = 185`、`missing 2,954+64 = 3,018`，与覆盖率数据吻合。

> [!NOTE]
> 旧版"收录 UP 主 51"统计的是 `uploaders` 全量（含只有 pending 视频的外部 UP），而卡片只显示 351 条 published。P6 启用"pending 默认显示并标待核验"后，按当前快照估算 KTV 可见数为 **351 + 63 = 414**（前提是 63 条 pending 与现有 rejected / 去重规则无重叠，实际以 P6 跑完后的快照对账为准；rejected 12 条仍不显示），这是**有意的行为变更**，不视为回归。

## 3. 必须保持的对外契约

### 3.1 URL hash（已分享链接须继续可用）

`#` 后为 `URLSearchParams` 格式；`replaceState` 写入，切 tab/成员时 `pushState`；监听 `hashchange`。

| 参数 | 取值 | 写入条件 |
|---|---|---|
| `tab` | `all` `original` `cover` `collab` `members` `ktv` `akatsuki`；非法值回退 `all` | 总是 |
| `member` | 成员 id（如 `Sakura Miko`）；存在即强制 `tab=members` | 成员详情 |
| `memberView` | `collab`（缺省为 solo） | 成员合作页 |
| `ktv` | `exact` `other` `missing` | 总榜四个 tab |
| `minViews` | 正整数 | 总榜四个 tab |
| `ktvPerformer` | `member:<id>` / `unit:<groupId>` | KTV tab |
| `akatsukiMember` | 晓组织成员 id | 晓组织 tab |

查询串：`?admin=1` 进入站长模式。**站长模式开关本身不写入 `localStorage` / `sessionStorage`**（仅在当前内存状态生效；刷新后仅当 URL 仍带 `?admin=1` 才保持开启，不过已暂存的 `ktv_admin_staged_rejected_bvids` 会保留在 `localStorage`）。

### 3.2 localStorage 键（改名即丢失用户数据）

| 键 | 内容 |
|---|---|
| `holo_music_theme` | `light` / `dark`（缺省跟随 `prefers-color-scheme`） |
| `holo_music_view` | `grid` / 其他视为 list |
| `holo_ktv_picker_section` | `all` / `members` / `units` |
| `holo_ktv_picker_only_ktv` | `"1"` / `"0"` |
| `ktv_user_hidden_bvids` | JSON 数组，访客本地隐藏 |
| `ktv_admin_staged_rejected_bvids` | JSON 数组，站长暂存剔除 |

### 3.3 交互与 KTV 隐藏/剔除合并契约

- `Ctrl/⌘ + Shift + M`：切换站长模式（纯内存态，刷新不保留）；`Esc`：关闭弹层/浮层/点歌台。
- 搜索建议：`↑/↓` 选择、`Enter` 应用、`Esc` 关闭；输入 150ms 防抖。
- KTV 卡片：无修饰键点击 → 打开版本选择弹窗；带修饰键 → 浏览器默认行为（新标签打开 B 站）。
- **KTV 三层隐藏/剔除合并规则**（旧版 `getHiddenKtvBvidSet()`）：前端统一合并 `data/ktv_overrides.json` 的 `rejected_bvids` ∪ `ktv_admin_staged_rejected_bvids` ∪ `ktv_user_hidden_bvids`，同时作用于 KTV 列表、Tab 计数、`getSongKtvInfo()`（总榜/成员 KTV 徽章与筛选）及版本弹窗剩余项。
- **站长导出 `ktv_overrides.json` 去重保序规则**：先遍历已有 `overrides.rejected_bvids`，再追加 `ktv_admin_staged_rejected_bvids`，每条做 `String(id).trim()`，过滤空串并用 `Set` 去重，**保留首次出现顺序**；其余字段固定保底为数组/对象（`approved_bvids`、`trusted_uploaders`、`notes`），输出格式为 `JSON.stringify(payload, null, 2) + "\n"`。
- 报错入口：`https://github.com/NH4ZZ/hololive-music-db/issues/new?template=ktv-report.md&labels=ktv-review&title=…&body=…`。
- 分页：每页 100；剩余 ≤500 时显示"展开全部"。

### 3.4 数据加载契约（管线侧不得因重构而变）

| 全局变量 | 文件 | 备注 |
|---|---|---|
| `__HOLO_MUSIC_DATA__` | `data/songs.js`（备用 `data/songs.json`） | 管线产物 |
| `__HOLO_KTV_DATA__` | `assets/ktv_videos.js` | 管线产物，门禁按此正则解析 |
| `__HOLO_KTV_COVERAGE__` | `assets/ktv_coverage.js` | 管线产物 |
| `__HOLO_MEMBER_PROFILES__` / `__HOLO_SONG_ZH__` / `__HOLO_ARCHIVED_SONGS__` / `__HOLO_AVATARS__` | `assets/*.js` | 手工字典；`song_translations.js` 被 `clean_and_audit.py` 读取，**路径与格式不可变** |
| — | `data/ktv_overrides.json` | 运行时 `fetch`（线上当前 404，见 §4） |

## 4. 已知问题（基线中保留，按计划在指定阶段处理）

| 问题 | 处理阶段 | 状态 / 核查说明 |
|---|---|---|
| 部署产物未包含 `data/ktv_overrides.json`，线上 fetch 404 被静默吞掉 | P1 | 已在 `update-and-deploy.yml`（旧版 `_site/data/`）与 `web/staticDataWhitelist.ts`（`/next/data/`）双轨补齐，本地产物实测存在 |
| `GITHUB_TOKEN` 推送的 KTV 同步提交不触发部署 | P1 | 已在 `update-and-deploy.yml` 新增 `workflow_run`（监听 `Sync Bilibili KTV Videos` `completed` 且 `conclusion == 'success'`），跳过 YouTube 刷新步仅构建部署；`concurrency: { group: "pages", cancel-in-progress: false }` 保障串行排队不中断；待合并 `main` 后线上实测 |
| 外部 UP 的 pending 视频（63 条）被前端完全隐藏 | P6 | ✅ 已改为方案 A 默认显示并标「待核验」（351 + 63 = 414，43 位可见 UP 主），信任 UID 仅作标识与平手加权 |
| `buildMergedKtvOverridesPayload()` 硬编码 `trusted_uploaders` 兜底 | P6 | ✅ 已移除硬编码，覆写层未加载时顶部与站长条均告警提示并仅导出已加载基线 + 暂存 |
| `stage_features.js` 依赖 `MutationObserver` + DOM 结构 | P5 | ✅ 已改为 Pinia `stage` store 驱动组件（零 `MutationObserver`、零 `v-html`） |
| 「热门缺口」位于 KTV 主切换栏 | P4 | ✅ 已从主列表右侧切换栏移出，保留在点歌台（`KtvArtistPicker`）分区栏与 `KtvGapsPanel` 视图内 |

## 5. 阶段验收约定

- **P2 起**：domain 纯函数以本快照的数据跑出的计数与列表顺序必须与第 2 节一致（自动化对比 `legacy-snapshot.json`）。
- **P3–P5**：`/next/` 在相同 hash 下的计数、前 30 项顺序、排名号、版本数、KTV 徽章文本与快照一致；视觉以旧版为准。
- **P6**：除第 2 节 NOTE 所述的有意变更外，其余计数不变。
- **P7**：上线前在同一数据快照下复跑一次全量对比并附结果。

## 6. 冻结约束（贯穿 P2–P7）

- **技术栈与解耦**：Vue 3 + Vite + TypeScript + Pinia，Python 抓取/审核管线与既有静态数据路径、格式保持完全解耦。
- **外部 UP `pending` 策略**：默认显示并标「待核验」，信任 UID 仅作标识与排序加权，不做排他拦截。
- **「热门缺口」位置**：不删功能，从 KTV 主列表右侧切换栏移出，保留在点歌台相关入口或视图内（P4 实现时勿反向恢复到主列表）。
- **防漂移验收**：P2–P7 对比均基于同一份数据快照，P7 切换前在同一数据快照下重跑基线对照。
- **分支与发布门禁**：每次 `push` / 合并 `main` 前须先向站长汇报确认；P8 暂不执行。

## 7. P6 / P7 上线前全量复核与切换口径

> 复核基于与第 1 节完全相同的仓库数据快照（`songs.json` `2026-12-20T17:54:15Z`，`ktv_videos.js` `2026-12-20T16:10:51Z`，零数据漂移）。

- **双轨切换（P7）**：
  - GitHub Pages 根路径（`./`，即 `/` 或 `/hololive-music-db/`）切换为 **Vue 3 新版**构建产物（`web/dist/`，内置白名单 `data/*`、`assets/*` 与 `static/*`）。
  - 保留 **`/legacy/`** 作为旧版原生静态页应急回退入口（完整打包旧 `index.html`、`assets/`、`data/songs.json`、`data/songs.js` 与 `data/ktv_overrides.json`），并在新版页脚提供直达「旧版应急入口」链接。
  - 若线上需要回滚，可直接引导访客使用 `/legacy/`，或 `git revert` 切换提交后通过 `workflow_dispatch` 重新部署。
- **P6 方案 A 与覆盖率口径说明**：
  - KTV 专区默认启用 `pendingPolicy = "show"`（方案 A）：外部 UP 主 `pending` 条目（63 条）全部默认显示并明确标注「待核验」，总可见数从 351 变为 **414**（覆盖 43 位可见 UP 主；另有 8 位 UP 名下仅含 `rejected`；12 条 `rejected` 仍不可见）。
  - 覆写优先级保持：空标题 > 原始 `rejected` > `overrides.rejected_bvids` > 站长暂存剔除 > 用户本地隐藏 > `overrides.approved_bvids` > `pendingPolicy`。
  - **覆盖率差异（既定边界）**：`assets/ktv_coverage.js` 由 Python 管线生成且仅统计 `published`，因此 63 条 `pending` 在 KTV 专区可见并标「待核验」，但不会点亮总榜/成员页的「已有同版」徽章（不改动管线脚本）。
- **静态数据契约**：`data/songs.json`、`data/songs.js`、`data/ktv_overrides.json`、`assets/member_profiles.js`、`assets/song_translations.js`、`assets/ktv_videos.js`、`assets/ktv_coverage.js`、`assets/archived_songs.js`、`assets/member_avatars.js` 与 `assets/avatars/*` 路径及格式全程不变；全量零 `v-html`，外链统一带 `rel="noopener noreferrer"`。
- **「热门缺口」位置**：继续保留在点歌台（`KtvArtistPicker`）内，主列表右侧 `#ktvModeSwitch` 仅保留「全部曲目 / 按来源 UP 主」。
- **P8 暂缓状态**：旧版根入口文件（`index.html`、`assets/app.js`、`assets/stage_features.js`）与 `assets/style.css` 拆分**本次暂不执行**，待新版在根路径稳定运行一个周期后再经站长单独确认启动。
