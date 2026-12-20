---
name: KTV 字幕报错 / 非 KTV 反馈
about: 反馈某条 B 站视频并非 KTV 字幕、挂错歌曲或链接失效
title: "[KTV纠错] "
labels: ktv-review
assignees: ''
---

## 问题视频信息
- **BV 号**：
- **视频标题**：
- **B 站链接**：

## 问题类型（可勾选或补充说明）
- [ ] 非 KTV 字幕（如整场录播、纯中字熟肉、4K MV 搬运、反应/杂谈切片等）
- [ ] 关联歌曲或演唱者错误
- [ ] 视频已失效 / 无法观看
- [ ] 其他说明：

> 维护者处理参考：核实后在 `data/ktv_overrides.json` 的 `rejected_bvids`（或 `approved_bvids` / `notes`）中记录对应 BV 号，然后运行 `python scripts/ktv_audit.py` 同步更新即可。
