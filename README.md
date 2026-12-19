# Hololive 音乐作品 YouTube 播放量资料库

面向全员可随时查阅的纯静态音乐排行榜资料库，覆盖 **Hololive 主要虚拟主播（JP · DEV_IS · ID · EN，含已毕业成员，不含 HOLOSTARS）** 的原创曲与翻唱曲。

## 核心功能
- **全部音乐总榜**：全部原创 + 翻唱作品按 YouTube 播放量从高到低排序。
- **原创曲总榜**：全部原创作品按播放量排序。
- **翻唱曲总榜**：全部翻唱作品按播放量排序。
- **成员个人榜**：每位 Hololive 女生组成员的个人单人音乐视频按播放量排序（支持切换全部 / 单人原创 / 单人翻唱）。
- **合作作品规则**：
  - 合作原创与合作翻唱统一标明 **「合作作品」** 标签，同单人曲一起计入总榜 / 原创总榜 / 翻唱总榜；
  - 合作作品**严格不计入**任何成员的单人榜单；
  - 成员个人页底部提供**默认关闭**的「查看她参与的合作曲」切换开关，按需独立展示。

## 本地预览
在项目根目录运行：
```bash
python -m http.server 8000
```
浏览器打开 `http://localhost:8000` 即可查阅。

## 本地手动更新最新播放量（免 API Key）
```bash
python scripts/fetch_hololive_music.py --workers 24 --refresh-views
```

## 3 步免费公开部署到 GitHub Pages（让其他人随时访问）
1. 在 GitHub 新建一个公开仓库（例如 `hololive-music-db`）。
2. 在本目录执行以下命令推送代码与最新数据（已忽略本地缓存 `data/yt_cache.json`）：
   ```bash
   git init
   git branch -M main
   git add .
   git commit -m "init: Hololive music YouTube views database"
   git remote add origin https://github.com/<你的用户名>/hololive-music-db.git
   git push -u origin main
   ```
3. 打开仓库的 **Settings → Pages → Build and deployment → Source**，选择 **GitHub Actions**。
   等待约 1 分钟部署完成后，即可获得类似 `https://<你的用户名>.github.io/hololive-music-db/` 的永久公开访问链接，且每周会自动刷新一次最新 YouTube 播放量。
