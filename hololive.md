# Hololive 音乐排行榜网站优化与修复建议

本文档汇总了针对当前项目数据层（`songs.json` / `songs.js` / `yt_cache.json`）与前端层（`app.js` / `style.css` / `member_profiles.js`）的问题排查结果与优化建议。

---

## 一、数据层修复与结构优化（高优先级）

### 1. 修复团体曲误判与空成员列表
部分团体/合作曲目被错误标记为单人曲或缺少成员信息，会直接影响单人播放量统计与按成员筛选的准确性：
* **ReGLOSS 团体曲**：`フィーリングラデーション`、`晴る`、`セブンティーン`、`スターマイン`、`アワータイムイエロー`、`不可幸力` 等曲目被标为 `isCollab: false` 且 `members: ["Otonose Kanade"]`。
* **EN 团体曲**：
  * Advent 的 `Team Tomodachi`、`Sirens`、`Genesis` 仅归属在 Nerissa 名下。
  * Justice 的 `RENEGADE` 仅归属在 Gigi 名下。
  * Myth 的翻唱曲 `Take Me Home, Country Roads` 被标为 `type: "original"` 且 `soloMember: "Watson Amelia"`。
* **空成员列表**：`シュガーラッシュ / miComet`、`Plasmagic Seasons!`、`Shiny Smily Story (2022 ver.)`、`サマータイムレコード / holoX`、`P.E.T.` 等合作曲的 `members` 为 `[]`，导致按成员筛选时无法检索到。

### 2. 清理 Wiki 解析残留与字段错位
* **成员出道日脏数据**：`FUWAMOCO` 的 `debut` 字段残留了 Wiki 表格语法（`"rowspan=\"2\" style=\"vertical-align:middle;\" | 2023-07-30"`），需清洗为纯日期字符串。
* **`ytTitle` 错位**：部分曲目的 `ytTitle` 与实际视频不匹配（如宝钟玛琳的 `Unison` 配成了 `マリン出航！！`、鹰岭琉依的 `オーバード` 配成了 `ばかばっか`、preYdator 的 `QUEEN` 配成了 `モニタリング`）。
* **Wiki 语法残留**：部分标题（如 `キラメキライダー☆`）的 `ytTitle` 仍包含 `[[...|...]]` 链接语法，需在抓取脚本中做正则清洗。

### 3. 修复抓取兜底导致的“假日期”与时长缺失
* **时长为 `0`**：`yt_cache.json` 早期批次（`fetchedAt: 1797520196`～`1797520283`）抓到的曲目时长全为 `0`，导致 `ビビデバ`、`美少女無罪♡パイレーツ`、`Stellar Stellar` 等热门曲目在前端不显示时长。建议对 `duration === 0` 的缓存条目重新拉取。
* **模糊发布日期与估算播放量**：大量曲目的 `publishDate` 集中在 `12-18` / `12-19` 且 `views` 为整百/千万（如 `20000000`、`19000000`），属于抓取降级解析相对时间与缩写播放量的结果，会导致“按发布日期排序”时大量曲目扎堆。

### 4. 重复条目去重
同一首歌的 MV 版与 Topic 音频版/普通版同时入库（例如 Mori Calliope《Go-Getters》、Gawr Gura《REFLECT》、沙花叉克洛伊《P.E.T.》）。建议在数据构建脚本中按“清洗后曲名 + 成员”做去重或主次版本合并。

### 5. 数据体积与搜索字段优化
* **精简冗余字段**：`collabNote` 可由 `isCollab` + `type` 在前端动态推导；`soloMember` 在 `members.length === 1` 时可省略；`members` 中的长英文名可考虑映射为短 ID 或索引，减小 `songs.js` 首屏解析开销。
* **补充检索字段**：在构建脚本中生成去除 `【original anime MV】`、`【歌ってみた】` 等前缀的 `cleanTitle` 供展示与排序；为成员数据补充日文原名与常见昵称，提升搜索命中率。

---

## 二、前端交互与体验优化（中优先级）

### 1. 修复浏览器“后退”键体验
* **现状**：`app.js` 的 `syncUrlHash()` 使用 `history.replaceState`，切换 Tab 或进入成员详情页不会写入浏览器历史，用户按返回键会直接离开网站。
* **建议**：在用户主动切换 Tab、打开成员详情、切换单人/合作专页时改用 `history.pushState`；仅在 `restoreFromHash()` 响应 `hashchange` 时跳过写入。

### 2. 优化“显示全部”按钮的渲染策略
* **现状**：点击 `showAllBtn` 会一次性渲染全部 3,159 条 `.song-row` DOM 节点，容易造成短暂卡顿。
* **建议**：当剩余条目大于 500 首时隐藏“显示全部”按钮，仅保留分页加载，或使用 `IntersectionObserver` 在列表底部实现滚动自动加载。

### 3. 随机抽歌弹窗支持“按当前列表抽取”
* **现状**：顶栏骰子按钮固定从全库 `state.data.songs` 中随机抽歌。
* **建议**：在弹窗顶部增加一个轻量切换选项（`全库随机` / `当前筛选范围`），方便用户在浏览某位成员或特定榜单时定向抽歌。

### 4. 将 `member_profiles.js` 的音乐风格接入成员搜索
* **现状**：`member_profiles.js` 中为 77 位成员编写了详细的 `musicStyle`，但仅用于详情页展示。
* **建议**：在 `renderMemberDirectory()` 的搜索匹配字符串 `hay` 中拼入 `profileInfo.musicStyle`，支持用户直接通过“摇滚”、“爵士”、“City Pop”、“烟嗓”等风格关键词筛选成员。

---

## 三、前端性能与代码细节打磨（低优先级）

### 1. 搜索防抖 + 预构建搜索索引
* **搜索防抖**：为 5 个搜索框增加 `150ms` 防抖（`debounce`），并结合 `compositionstart` / `compositionend` 事件，避免中文输入法拼写过程中频繁触发全量过滤与重绘。
* **预构建索引**：在 `init()` 数据加载完成后，为每首歌预先生成全小写的 `_searchKey`（拼接 `title`、`ytTitle`、`channel` 及所有参与成员的中英文名），检索时直接执行 `song._searchKey.includes(kw)`。

### 2. 消除弹窗打开时的页面横向抖动
* **现状**：`openRandomSongModal()` 设置 `document.body.style.overflow = "hidden"`，在 Windows 浏览器下隐藏滚动条会导致页面整体右移抖动。
* **建议**：在 `style.css` 中为 `html` 添加 `scrollbar-gutter: stable;`。

### 3. 清理历史残留样式与前端容错
* **清理无效 CSS**：检查并移除 `style.css` 中已不再使用的旧版合作开关样式（`.toggle-switch`、`.toggle-slider`、`.collab-section` 等）。
* **前端容错**：在数据源彻底清洗前，可在 `renderMemberDetail()` 渲染 `m.debut` 时做一次简单正则兜底，过滤掉 Wiki 表格语法残留。

---

## 四、推荐执行顺序（Checklist）

- [ ] **P0（数据准确性）**：修复团体曲误判、补全空 `members`、清洗 `FUWAMOCO` 的 `debut` 与 Wiki 语法残留。
- [ ] **P1（数据完整性）**：重抓 `duration: 0` 与扎堆在 `12-18/12-19` 的模糊日期条目，处理重复视频。
- [ ] **P2（核心交互）**：`replaceState` 改为 `pushState`、搜索加防抖与 `_searchKey` 预索引、限制“显示全部”一次性渲染量。
- [ ] **P3（体验锦上添花）**：成员搜索接入 `musicStyle`、随机抽歌支持按当前列表抽取、添加 `scrollbar-gutter: stable;` 并清理残留 CSS。