# Changelog

All notable changes to **hololive-music-db** are documented in this file.

## [Unreleased] - Vue 3 架构重构（P0–P7）

### ✨ 架构升级与可维护性重构
- **Vue 3 + Vite + TypeScript + Pinia 组件化迁移**：在 `web/` 建立类型安全前端工程，按 `domain/`（纯函数与正则快照测试）、`stores/`（Pinia 状态管理）、`composables/`（`useHashRoute` / `useTheme` / `useLocalStorageRef`）与 `components/`（布局、总榜、成员、KTV、晓组织、舞台特性）分层解耦；全量零 `v-html`，所有外链统一携带 `rel="noopener noreferrer"`。
- **舞台特性去寄生重构**：完全移除旧版 `assets/stage_features.js` 的 `MutationObserver` DOM 监听，由 Pinia `stage` store 原生驱动「历史上的今天」、Top-3 聚光灯 Bento、播放量里程碑、成员合作常驻搭档、迷你舞台连播 Dock 与随机抽歌弹窗。
- **KTV 方案 A 待核验展示与三层隐藏边界**：默认启用 `pendingPolicy = "show"`，外部 UP 主 `pending` 条目（63 条）全部默认显示并明确标注「待核验」，同时完整保留 `data/ktv_overrides.json`（`rejected_bvids` / `approved_bvids`）、站长暂存与用户本地隐藏优先级，信任 UID 仅作标识与平手加权；「热门缺口」收归全屏点歌台（`KtvArtistPicker`）入口内，主列表切换栏保持精简。
- **仓储抽象预留**：新增 `ModerationRepository` 与 `SubtitleRequestRepository` 接口及静态适配器（`StaticFileModerationRepository`、`GithubIssueSubtitleRequestRepository`），为后续平滑切换 Cloudflare Workers + D1 或 Supabase 预留零侵入扩展点。
- **GitHub Pages 切换与部署加固**：根路径切换为 Vue 3 新版构建产物，保留 `/legacy/` 旧版应急回退入口并在新版页脚提供直达入口；补齐 `data/ktv_overrides.json` 构建产物发布并新增 `workflow_run` 自动部署触发（监听 `Sync Bilibili KTV Videos` 成功完成）。Python 抓取/审核管线与所有静态数据路径/格式完全解耦不变；旧版文件清理（P8）按计划暂缓。

## [v1.0.0] - 2026-12-21

### ✨ 核心新功能与架构升级

#### 1. KTV 防迷惑标题审核机制与人工覆写表
- 新增 [data/ktv_overrides.json](data/ktv_overrides.json) 人工覆写表，支持逐条 `bvid` 精确放行/剔除（`approved_bvids` / `rejected_bvids`）、`trusted_uploaders` 轻量加权与 `bvid_to_video_id` / `bvid_to_song_id` 精确绑定。
- 新增 [scripts/ktv_audit.py](scripts/ktv_audit.py) 三路分流审核流水线：在严格保留全部 **426 条**原始 KTV 记录的前提下打标分流（`published = 351` / `pending = 63` / `rejected = 12`），自动隔离全熟 3DLIVE 录播、4K 无损搬运与纯熟肉切片，输出按 UP 主分组且空白新歌置顶的待审队列 [scripts/ktv_review_queue.json](scripts/ktv_review_queue.json)。
- 新增零后端本地审核工具 [tools/ktv_review.html](tools/ktv_review.html)，支持大封面网格审阅、单条保留/剔除、整组标为信任 UP 主并一键导出 `ktv_overrides.json`。
- 在 [sync-bili-ktv.yml](.github/workflows/sync-bili-ktv.yml) 补齐并发锁、`git pull --rebase --autostash`、`ktv_coverage.js` 门禁及 `data/ktv_overrides.json` 防覆盖保护；拆分 `fetch_bili_ktv.py` 双通道风控计数器。

#### 2. YouTube 日文原生标题 / 双语别名池与 `video_id` 锚定匹配
- 改造 [scripts/fetch_hololive_music.py](scripts/fetch_hololive_music.py) 强制锁定日文 locale（`hl=ja` / `gl=JP` / `Accept-Language: ja`），新增 `--backfill-ja` 与 `--reclean-desc` 清洗模式，全库 **3,534 首**曲目均补全 `title_ja`（其中 **180 首**由英文/罗马音本地化标题修正回官方日文原生标题，原英文/罗马音标题保留在 `title_en`），结合视频简介开头双语歌名高精度清洗出 **1,111 首**曲目共 **1,135 条**纯净 `aliases` 并拦截历史跨曲 `ytTitle` 冲突。
- 改造 [scripts/build_ktv_coverage.py](scripts/build_ktv_coverage.py)：将 77 位成员统一归一化为内部 `member_id`，联合比对 `title_ja`、`title_en`、`aliases` 及人工覆写表；重算 [assets/ktv_coverage.js](assets/ktv_coverage.js) 后 **13 条**原本库外 KTV 视频成功归位主曲库（精确匹配 `303 → 316`，全库精确覆盖 `318 → 331`），并对剩余库外曲输出本地假名转罗马音候选配对清单 [scripts/unlinked_ktv_candidates.json](scripts/unlinked_ktv_candidates.json)（仅候选不盲绑）。

#### 3. 全屏点歌台艺人选择界面、本地头像托管与 KTV 双层隐藏/剔除 UI
- 重构 KTV 栏目入口：顶部曲库覆盖率 5 档进度条默认折叠为单行摘要条，废除首屏 80+ 密集胶囊墙，改为紧凑「选择演唱者 / 团体」按钮 + 「全部曲目 / 按来源 UP 主 / 热门缺口」分段切换。
- 全新全屏「点歌台 · 选择演唱者 / 团体」界面：顶栏主行左置放大的一级分段大 Tab（`全部 / 个人主播 / 组合 / 团体`），右置搜索框与同高「仅看有 KTV」开关胶囊（移动端自动折为两行）；次行放分部与在籍状态筛选并在切至「组合 / 团体」时自动隐藏；支持 `localStorage` 记忆 Tab 与开关状态，并适度降低无 KTV 收录卡片视觉权重。
- 补全并本地托管 **93 张**成员与团体头像/Logo 至 `assets/avatars/`（含全员 77 位成员、10 位晓组织与品牌/团体 Logo），离线 `file://` 可用且零外链裂图；修正 **HoLOGSS** 团体成员映射与拼图头像（星街彗星 / 宝钟玛琳 / 大神澪 / 戌神沁音 / 猫又小粥）。
- 升级统一 KTV 版本选择弹层（单条 16:9 垂直大海报 / 多条左右分栏大图预览，默认按播放量降序，语种/填词标签按低频例外克制展示，底部新增预填 `bvid` 的「报错 / 非 KTV」GitHub Issue 模板入口）。
- 新增零后端「KTV 双层隐藏 / 全站剔除 UI」：
  - 普通用户可在 `.ktv-card` 与弹层底部点击「对我隐藏」（写入 `localStorage` 的 `ktv_user_hidden_bvids`），存在隐藏项时顶部显示「已隐藏 N 条 · 恢复」；
  - 站长通过 `?admin=1` 或 `Ctrl+Shift+M` 开启管理模式，显示「全站剔除」按钮与右下角悬浮条（支持「撤销上一条」、「导出 `ktv_overrides.json`」、「复制 `rejected_bvids`」及直达 GitHub 编辑页）；页面渲染自动合并过滤 `data/ktv_overrides.json` ∪ 暂存剔除项 ∪ 本地隐藏项。

### 🐛 Bug 修复与数据治理
- **主曲库非 Hololive 误入根治**：在 [scripts/fetch_hololive_music.py](scripts/fetch_hololive_music.py) 新增 `extract_strict_holo_members()` 废除单名子串模糊匹配，定点移除已确认误入的外部音源 `YOASOBI - Yasashii Suisei / THE FIRST TAKE`，并新增全库巡检脚本 [scripts/audit_non_holo_songs.py](scripts/audit_non_holo_songs.py) 导出疑似清单 [scripts/suspect_non_holo_songs.json](scripts/suspect_non_holo_songs.json)。
- **保留全版本不删条**：废除 [clean_and_audit.py](clean_and_audit.py) 的 `--dedup` 删条逻辑，改为同曲多版本分组打标（`versionGroup` / `versionKind` / `isPrimaryVersion`）并在前端支持默认折叠、展开与平铺切换；同步适配 [assets/stage_features.js](assets/stage_features.js) 保持连播队列与里程碑正常。
- **前端修复**：修复 `renderAkatsukiView()` 未定义 `opts.hideKtvBadge` 导致的 `ReferenceError`；主榜搜索索引全面兼容 `title_ja`、`title_en` 与 `aliases`。
