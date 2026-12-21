# Hololive 音乐作品 YouTube 播放量资料库

查 Hololive 成员的原创、翻唱、合作曲和 B 站 KTV 字幕。曲库覆盖 JP、DEV_IS、ID、EN，保留已毕业成员，不含 HOLOSTARS。晓组织单独收录。

总榜可按播放量或发布日期排序。点歌曲旁的版本数查看其他录音，也可在筛选里平铺全部版本。成员页将独唱和合作分开。点歌台可按成员、组合或 UP 主查找字幕，热门缺口可以跳回主榜。

## 前端架构与本地开发

项目约定见 [AGENTS.md](AGENTS.md)。主站位于 `web/`，使用 Vue 3、Vite、TypeScript、Pinia 和 Vitest。前端读取仓库中的静态文件，开发和构建共用 [文件白名单](web/staticDataWhitelist.ts)。以下命令从仓库根目录运行，自动化使用 Node.js 22 和 Python 3.12。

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

在仓库根目录运行 `python -m http.server 8000 --bind 127.0.0.1`，可从 [本机旧版入口](http://127.0.0.1:8000/) 对照查看。旧版也支持直接打开 `index.html`。

人工审核读取本地文件，纠错和求字幕打开 GitHub Issue。两个入口的[实现](web/src/data/repositories/)目前只支持这两种方式。

## 维护入口

| 想改的内容 | 从这里开始 | 核对结果 |
| --- | --- | --- |
| 排名、同曲折叠、成员榜 | [榜单规则](web/src/domain/ranking/) 和 [页面状态](web/src/stores/) | 选择升序和降序各查一次。折叠后按显示版本自己的播放量或日期排序 |
| KTV 缺口、待核验、隐藏 | [KTV 规则](web/src/domain/ktv/) 和 [点歌台状态](web/src/stores/ktv.ts) | 从缺口跳到主榜，切换标签和分部后再后退。核对结果与刷新后一致。待核验可以展示，只有已发布视频计入覆盖 |
| 点歌台、字幕版本弹窗 | [选人和搜索](web/src/components/ktv/KtvArtistPicker.vue)、[版本列表](web/src/components/ktv/useKtvVersions.ts)、[弹窗](web/src/components/ktv/KtvVersionModal.vue) | 对比单版、多版和待核验条目，隐藏后重开检查结果 |
| 频道补录 | [频道和歌单翻页](scripts/music_fetch/channels.py) → [补录](scripts/music_fetch/discovery.py) → [作品分类和主榜筛选](scripts/music_fetch/classification.py) | 普通上传、音乐徽章和歌单分别核对。公司名 COVER 不能作为翻唱依据，企划频道的语音宣传需要独立的音乐标记。重复视频按频道清单顺序逐字段取首个非空值，交换响应快慢后结果应相同 |
| 播放量和标题 | [请求](scripts/music_fetch/client.py)、[并发抓取](scripts/music_fetch/metadata.py)、[缓存](scripts/music_fetch/cache.py) | 分别验证主榜、频道和[晓组织](scripts/music_fetch/akatsuki.py)的首次抓取、临时失败和下一次恢复。刷新后保留已有英文名 |
| Wiki 署名 | [表格和模板](scripts/music_fetch/wiki_markup.py) → [歌曲记录](scripts/music_fetch/wiki_songs.py) → [按视频合并](scripts/music_fetch/wiki.py) | 核对跨行表格、合唱和多行演唱署名。检查 JP、EN 等分语种署名的续行，遇到混音或插画署名即止 |
| 成员和标题 | [成员名](scripts/music_fetch/members.py)、[YouTube](scripts/music_fetch/youtube_parse.py)、[歌名别名](scripts/music_fetch/aliases.py) | 检查独立艺名、完整账号和中日文相邻情况。保留 Left、Afterglow 等词中的 ft。无引号的「原曲：歌名 / 原唱」优先取歌名 |
| 站外歌曲核对 | [审核脚本](scripts/audit_non_holo_songs.py) → [待核对清单](scripts/suspect_non_holo_songs.json) | 运行 `python scripts/audit_non_holo_songs.py`。清单只列疑点，按视频核实后再决定是否改署名 |
| 歌曲归属、版本分组 | [抓取](scripts/fetch_hololive_music.py) → [清洗](clean_and_audit.py) | 两步共用 [人工修正表](scripts/song_overrides.py)。检查 `data/songs.json` 和 `data/songs.js` 是否一致 |
| KTV 审核、曲目绑定 | [人工覆写](data/ktv_overrides.json) → [审核](scripts/ktv_audit.py) → [覆盖计算](scripts/build_ktv_coverage.py) | 核对 `assets/ktv_videos.js`、`assets/ktv_coverage.js` 和 `scripts/ktv_review_queue.json`。自动更新保留人工覆写 |
| KTV 同版和他版 | [曲名和歌手](scripts/ktv_text.py) → [待审与已发布共用匹配](scripts/ktv_matching.py) | 人工绑定优先，只有他版的绑定也要保留。[未关联候选](scripts/ktv_candidates.py)只供人工复核，不计入覆盖 |

### 更新数据

日常刷新与每周任务共用 `npm run refresh:music`，依次抓取、清洗并离线重算 KTV。它会联网遍历频道，使用有效缓存并重写曲库。先保留本地改动，在干净工作区运行，结束后执行 `python scripts/validate_catalog.py`。

响应缺字段、播放量缺失或请求失败时，先沿用上次有效数据。没有本地缓存时，只从原曲库恢复同一视频。新时长为空时保留该视频的上次有效时长。待重试的详情不会被列表里的估算播放量覆盖。下次遇到这些视频会重试，旧的 `truly_unavailable` 记录也会重查。只有当前视频明确返回 `UNPLAYABLE` 时才短暂停查，默认 24 小时。`--refresh-views` 可提前重查。

如需忽略播放量缓存，可按下列步骤手动刷新。只有 KTV 审核或译名变动时，从第三条开始即可。

```bash
python scripts/fetch_hololive_music.py --workers 24 --refresh-views
python clean_and_audit.py
python fetch_bili_ktv.py --skip-spaces
python scripts/validate_catalog.py
```

`--skip-spaces` 单独使用时只读本地来源，重新计算审核结果、覆盖表和待审队列。要从 B 站抓取新视频时使用 `python fetch_bili_ktv.py --discover-top`。需要未关联候选报告时单独运行 `python scripts/ktv_audit.py`。

在线同步时，所有来源都失败会停止任务，保留视频、覆盖表和待审队列。只要取得有效投稿列表或正常搜索结果，即使没有新增字幕也会继续核对本地数据。

只检查现有文件可运行 `python scripts/validate_catalog.py`。自动刷新后加 `--against-head` 与当前提交比较。如果原来收录且仍在人工修正表中的歌曲消失，先按报错的视频 ID 复核来源和修正记录。

### 验证和发布

数据校验通过后，运行上方的类型检查、测试和构建。两条自动更新流程都使用 [同一组发布前检查](.github/actions/check-site/action.yml)。刷新期间若主分支已有新提交，保留新提交，在最新版本重新运行刷新。

[旧版对照测试](web/src/domain/baselineParity.test.ts) 从 `docs/baseline/legacy-inputs.json.gz` 读取当时的六份输入，与同目录的 `legacy-snapshot.json` 核对。日常数据更新保留这两个文件。只有主动重建旧版基准时才运行 `npm run baseline:capture`，届时需同时复核两份文件和固定样例。

推送到 `main` 会启动 Pages 部署。手动运行主站部署工作流也会抓取播放量并可能写回 `main`。本地检查无需触发工作流。

## GitHub Pages 部署与旧版入口

[部署流程](.github/workflows/update-and-deploy.yml)把 `web/dist/` 发布到站点首页。页脚的旧版链接打开同一站点的 `legacy/`。两版共用曲库，切换页面无法撤销数据更新。

首次部署时，在仓库的 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**。
