# AGENTS.md

动手前先对齐目标与最小改动范围。本库为 Hololive 音乐静态站，GitHub Actions 定时刷新并发布 Pages。

## 项目地图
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

## 完成标准
- 前端改动实测双击 `index.html` 离线与 `python -m http.server 8000`，确认榜单与多语查询正常。
- 数据改动按视频 ID 核对差异与分类，确认双份数据一致且未误损快照。
