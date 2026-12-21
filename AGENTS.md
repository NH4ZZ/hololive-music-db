# AGENTS.md

动手前先对齐目标与最小改动范围。本库为 Hololive 音乐静态站，GitHub Actions 定时刷新并发布 Pages。

## 项目地图
- [README 维护入口](README.md#维护入口) 按功能列出代码位置和验收方法
- [web/src/App.vue](web/src/App.vue) 是主站入口，根目录保留旧版。共享数据变化时检查两个入口
- `scripts/fetch_hololive_music.py` 采集分类，生成 `data/songs.json` 与 `data/songs.js`
- `clean_and_audit.py` 清洗审计
- `assets/app.js` 前端逻辑，`assets/song_translations.js` 译名
- `index.html` 静态入口

## 硬约束
- 勿把 `--limit` 当安全试跑；`clean_and_audit.py` 默认改写快照，不可当只读检查。
- 保持 `data/songs.json` 与 `data/songs.js` 同步，支持双击 `index.html` 离线运行。
- 以视频 ID 对账，临时抓取失败不判下架。
- 合作曲进总榜不进成员单人榜；晓组织、歌回、站外补档不进主榜。
- 保留日英原名查询与中文别名。
- 署名例外写入 [歌曲修正表](scripts/song_overrides.py)，保留来源。站外合唱者未列入成员表时也保留合作标记。独唱和合作分开折叠。
- 只预览清洗结果用 `python clean_and_audit.py --dry-run`。保留 KTV 人工覆写。

## 完成标准
- 前端改动实测双击 `index.html` 离线与 `python -m http.server 8000`，确认榜单与多语查询正常。
- 数据改动按视频 ID 核对差异与分类，确认双份数据一致且未误损快照。
- 运行 `python scripts/validate_catalog.py`，核对署名、KTV 绑定和待审队列。前端改动按 README 运行类型检查、测试和构建，手机检查长标题、弹窗和返回操作。
- 入口或数据规则变动时同步更新 README 对应行。普通改名、样式和数据刷新无需逐文件建档。
