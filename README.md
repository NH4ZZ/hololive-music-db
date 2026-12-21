# Hololive 音乐作品 YouTube 播放量资料库

面向全员可随时查阅的纯静态音乐排行榜与 B 站 KTV 字幕资料库，覆盖 **Hololive 主要虚拟主播（JP · DEV_IS · ID · EN，含已毕业成员，不含 HOLOSTARS）** 的原创曲与翻唱曲，以及晓组织与 Hololive KTV 字幕收录专区。

## 核心功能
- **全部 / 原创 / 翻唱 / 合作总榜**：按 YouTube 播放量 / 发布日期排序，支持同曲多版本默认折叠与平铺切换、KTV 字幕覆盖筛选、Markdown/CSV 歌单导出、Top-3 聚光灯、播放量里程碑与迷你舞台连播 Dock。
- **成员个人榜**：每位 Hololive 成员的单人原创 / 翻唱榜单、站外补档，以及独立合作曲专页与常驻合作搭档快捷筛选；合作作品严格不计入成员单人榜。
- **Hololive KTV 字幕专区**：全屏点歌台（含个人主播、组合/团体与**热门缺口**视图）、按来源 UP 主分组、统一版本选择弹窗、访客本地隐藏与站长覆写管理条。外部 UP 主 `pending` 条目默认显示并标「待核验」，信任 UID 仅作标识与平手加权。
- **晓组织独立模块**：独立收录与成员筛选视图。

## 前端架构与本地开发

前端位于 `web/`，采用 **Vue 3 + Vite + TypeScript + Pinia + Vitest**，与既有 Python 抓取/审核管线和仓库静态数据文件（`data/songs.json`、`data/ktv_overrides.json`、`assets/ktv_videos.js`、`assets/member_profiles.js` 等）完全解耦。

```bash
# 安装依赖
npm ci

# 启动开发服务器（自动桥接仓库根目录白名单 data/* 与 assets/*）
npm run dev

# 类型检查 / 单元测试（含与基线快照对账） / 生产构建
npm run typecheck
npm run test
npm run build
```

> 仍需本地直接预览旧版原生静态页时，可在项目根目录运行 `python -m http.server 8000` 并访问 `http://localhost:8000`（旧版文件暂保留用于 `/legacy/` 应急回退，P8 清理暂缓）。

### 未来实时后端扩展预留
- 人工覆写层（第 2 层）与纠错/求字幕入口均通过 `web/src/data/repositories/` 抽象（`ModerationRepository`、`SubtitleRequestRepository`），当前默认落地零后端静态适配器（`StaticFileModerationRepository`、`GithubIssueSubtitleRequestRepository`）。
- 后续接入 Cloudflare Workers + D1 或 Supabase 时，可通过 `VITE_MODERATION_BACKEND` / `VITE_SUBTITLE_REQUEST_BACKEND` 平滑切换，无需改动业务组件或 Python 管线。

## 本地手动更新最新播放量（免 API Key）
```bash
python scripts/fetch_hololive_music.py --workers 24 --refresh-views
```

## GitHub Pages 免费部署与应急回退
仓库通过 [.github/workflows/update-and-deploy.yml](.github/workflows/update-and-deploy.yml) 自动构建并部署至 GitHub Pages（支持 `push main`、每周日定时刷新、手动触发及 `Sync Bilibili KTV Videos` 完成后自动部署）：
- **根路径（`/` 或 `/hololive-music-db/`）**：部署 Vue 3 新版构建产物（`web/dist/`，内置显式白名单 `data/*` 与 `assets/*`）。
- **旧版应急入口（`/legacy/` 或 `/hololive-music-db/legacy/`）**：保留旧版原生静态页及完整数据文件（含 `data/ktv_overrides.json`），新版页脚提供直达链接，便于任何异常时一键回退。

首次部署步骤：
1. 在 GitHub 推送代码至公开仓库 `main` 分支（已忽略本地缓存 `data/yt_cache.json`）。
2. 打开仓库的 **Settings → Pages → Build and deployment → Source**，选择 **GitHub Actions**。
3. 等待工作流构建完成即可访问公开站点。
