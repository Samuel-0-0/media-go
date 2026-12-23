<div align="center">

<img src="logo.png" alt="MediaGo Logo" width="96" height="96" />

# MediaGo

**把全家的影视、直播、动漫、音乐、有声书与网盘，装进一个私享影音空间**

*开箱即用 · 8 国语言 · 离线秒开 · 跨端同步 · 越用越懂你*

<p>
  <a href="https://github.com/Samuel-0-0/media-go/releases"><img src="https://img.shields.io/badge/Version-v2.62.36-f59e0b?style=for-the-badge" alt="Version" /></a>
  <a href="https://github.com/Samuel-0-0/media-go/pkgs/container/media-go"><img src="https://img.shields.io/badge/GHCR-amd64%20%7C%20arm64-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="GHCR Docker Image" /></a>
  <img src="https://img.shields.io/badge/i18n-8%20Languages-06b6d4?style=for-the-badge" alt="8 Languages" />
  <img src="https://img.shields.io/badge/多端适配-桌面%20%7C%20手机%20%7C%20PWA%20%7C%20车机-10b981?style=for-the-badge" alt="Multi-Device" />
  <img src="https://img.shields.io/badge/AI-放映官%20%26%20MCP-8b5cf6?style=for-the-badge" alt="AI Ready" />
</p>

<p>
  <a href="#-为什么你会喜欢-mediago">核心亮点</a> •
  <a href="#-界面预览">界面预览</a> •
  <a href="#-全场景影音功能">功能一览</a> •
  <a href="#-专属体验加分项">特色体验</a> •
  <a href="#-快速开始">快速部署</a> •
  <a href="#-文档导航">更多文档</a>
</p>

</div>

---

## ✨ 为什么你会喜欢 MediaGo？

追剧要装三四个 App、找资源满屏广告水印、换台设备进度全丢、出门没网看不了……**MediaGo 专为解决这些家庭观影痛点而生**：

- **一站聚合，不再来回切换 App**：电影、剧集、豆瓣高分榜、电视直播、新番动漫、音乐、有声书与网盘/Emby/Jellyfin 私有库全部汇聚在同一套界面中，支持 **11 大功能模块按需热启停**。
- **高清流畅，自动避开广告水印**：多源聚合自动优选清晰线路，遇到带广告水印的片源自动降权避坑，看片时也能一键标源秒切其他干净线路。
- **提前缓存到本地，打开即秒播**：支持单集一键缓存与「整季批量缓存」，下次观看直接读取本地缓存，告别缓冲转圈。
- **全端覆盖 & 8 国语言**：电脑、平板、手机（支持 iOS PWA 添加到主屏幕）、DLNA 电视投屏、甚至特斯拉车机都能流畅使用，内置 **简体中文 / English / 日本語 / 한국어 / Русский / Français / Deutsch / Español** 全站无缝切换，观看进度、倍速和跳过片头片尾自动云端同步。
- **省心托管，零门槛运维**：支持 10 阶段定时自动测活去重、系统一键体检、企业微信/飞书异常提醒，以及全量配置一键备份与还原。

---

## 🖼️ 界面预览

| 无界影院首页与个性推荐 | 影视详情、多源聚合与整季缓存 |
| :---: | :---: |
| <img src="docs/screenshots/home.png" alt="无界影院首页与个性推荐" width="100%" /> | <img src="docs/screenshots/detail.png" alt="影视详情、多源聚合与整季缓存" width="100%" /> |
| **数据源中心与私有库接入** | **M3 动态主题、8 国语言与布局定制** |
| <img src="docs/screenshots/sources.png" alt="数据源中心与私有库接入" width="100%" /> | <img src="docs/screenshots/settings.png" alt="M3 动态主题、8 国语言与布局定制" width="100%" /> |

---

## 🎬 全场景影音功能

### 🎥 影视聚合与豆瓣精选
- **多源聚合看片**：支持导入常见影视订阅源与自建源，聚合搜索结果自动合并同一剧集的多个线路，优先为你挑出更清晰的 1080P 画质。
- **10 秒静音预览选版本**：在搜索结果和选源弹窗中可快速静音预览画面，一眼确认清晰度与字幕版本再一键切换。
- **豆瓣热门片单直达**：按电影、剧集、综艺浏览热门榜单、评分简介、预告片、演职员档案与高清剧照，看到想看的直接一键全站搜片。
- **广告水印智能避坑**：自动识别疑似带广告水印的片源并排到干净源之后（无替代源时仍保留兜底可播）；支持在播放页一键标记并切源，也可在源治理中心查看抽帧截图、复测或加入无水印白名单。

### ⚡ 离线预缓存（单集 & 整季）
- **单集随手存**：播放页工具栏一键加入离线缓存，后台静默完成下载。
- **整季一键批量缓存**：剧集详情页点击「缓存整季」，出差、坐飞机或晚高峰前提前存好整部剧。
- **再次打开零感知秒开**：已缓存剧集下次播放自动直读本地内容，拖动进度条丝滑无卡顿，并可在「设置 → 离线缓存」统一管理容量上限与清理。

### 📺 电视直播与电子节目单
- 支持导入 M3U / TXT 直播源及 `live2vod` / 体育动态直播源，支持 TVBox 多仓（`storeHouse` / `urls`）可视化探测勾选导入与一键测速优选。
- 完整支持节目单（EPG）展示，当前播什么、接下来播什么一目了然。

### 🌸 动漫追番 · 🎵 聚合音乐 · 🎧 有声书
- **动漫追番**：季度新番目录、国漫追更、更新提醒通知，并支持服务端下载与本地管理。
- **聚合音乐 & 漫画小说阅读**：支持全网曲库与 TVBox 音乐/MV/DJ 订阅源检索播放、全局悬浮迷你播放器，并新增 `/reading` 漫画条漫与小说章节阅读专区。
- **有声书**：章节清晰目录、定时关闭、倍速记忆与跨设备断点续听，睡前听书更惬意。

### ☁️ 网盘与私有片库 · 📚 我的片库
- **全网盘搜索、站内解析与磁力推送**：支持夸克 / UC / 阿里云盘 / 115 / 百度 / 天翼全网盘聚合搜索与卡片原位目录解析、TVBox 顶层 `drives[]`（AList v3 / WebDAV）原生挂载、并发磁力聚合搜索与一键推送下载器，以及 Emby / Jellyfin 私有服务器接入。
- **跨端进度与习惯同步**：收藏追剧、观看历史、每部剧专属的「跳过片头片尾」与倍速偏好自动云端同步。
- **一键分享给好友**：支持为喜欢的剧集生成只读分享链接（可设访问口令），好友点开即看。

---

## 🌟 专属体验加分项

### 📱 全设备自适应、8 国语言与 DLNA 投屏
- **桌面端 / 移动端 / iOS PWA**：同一套地址自动适配不同屏幕尺寸，支持画中画、快捷键与手势操作。
- **3 套首页布局自由切换**：在「系统设置 → 外观与语言」中可直接在根路径 `/` 切换「经典首页」「无界影院·片场流」「无界影院·漫射光画廊」，配合 M3 HCT 5 套预置色板、自定义主色与封面动态取色。
- **8 国语言全站原生支持**：覆盖界面、后台错误提示、观影看板、缓存说明、设备监控与 10 阶段源治理日志，实时切换无需刷新。
- **特斯拉车机专享模式**：针对车载大屏与触控习惯专项优化，驻车观影体验更顺手。
- **内置 DLNA 投屏接收**：手机或平板上的视频可直接一键投送到 MediaGo 所在的大屏设备。

### 🎭 Live2D 影院伴侣（AI 放映官）
- **自由更换 Live2D 角色**：支持加载外部 Live2D 骨骼模型，既可直接上传本地 `.zip` 模型包离线使用，也支持填入外部 `.model3.json` 地址，自由换成你喜欢的角色，自带自然眨眼、视线追踪、物理呼吸、表情联动与实时口型同步。
- **陪聊挑片与语音操控**：搭配 AI 对话与语音合成，不知道看什么时直接开口问她推荐影片，支持自然语言搜片、跳转页面与语音控制播放。

### 📊 观影报告 · 🛠️ 源治理 · 🩺 省心运维
- **观影数据分析**：直观统计你的累计观看时长、90 天活跃热力图、7×24 习惯矩阵、内容偏好分布与本地个性化推荐模型，支持多用户独立空间与管理员总览。
- **可视化数据源中心**：订阅导入、10 阶段全量治理流水线、自动去重、定时健康巡检、水印源筛选一站搞定，失效源自动清理不再碍眼。
- **系统体检与消息通知**：内置系统一键体检与定时巡检，发现磁盘不足、源异常等问题自动推送到企业微信或飞书；支持全量配置一键备份还原与版本在线热更新。
- **原生 AI 工具接入 (MCP)**：内置 **60 个 MCP 工具**（含全网盘搜索/解析、磁力搜索/推送、多仓探测与分域源查询），可接入 Claude Desktop、Cursor、Cherry Studio 等 AI 客户端，用一句话让 AI 帮你搜片、查源状态或安排离线缓存。

---

## 🚀 快速开始

官方多架构镜像（`linux/amd64`、`linux/arm64`）已自动发布至 GitHub Container Registry：
`ghcr.io/samuel-0-0/media-go:latest`

### 方式一：Docker Compose 一键部署（推荐）

下载仓库中的 `docker-compose.yml` 并启动：

```bash
curl -fsSL https://raw.githubusercontent.com/Samuel-0-0/media-go/main/docker-compose.yml -o docker-compose.yml
docker compose up -d
```

日后升级到最新版本：

```bash
docker compose pull && docker compose up -d
```

### 方式二：Docker Run 直接启动

```bash
docker run -d \
  --name media-go \
  --restart unless-stopped \
  -p 80:80 \
  -p 443:443 \
  -e TZ=Asia/Shanghai \
  -v $(pwd)/data:/data \
  ghcr.io/samuel-0-0/media-go:latest
```

启动后即可直接通过浏览器访问：
- **普通访问**：`http://<你的设备IP>/`（适合日常访问与局域网投屏）
- **加密访问**：`https://<你的设备IP>/`（首次启动自动生成局域网安全证书，无需手动配置）

> 💡 **首次使用提示**：首次打开页面按向导设置管理员密码即可开始使用；若日后忘记密码，可在容器内执行 `docker exec -it media-go clear-lock` 清除锁定后重新设置。

---

## ⚙️ 常用配置说明

| 配置项 | 默认值 | 用途说明 |
| :--- | :--- | :--- |
| `HTTP_PORT` / `HTTPS_PORT` | `80` / `443` | 网页访问端口（填 `0` 可关闭 HTTPS） |
| `TZ` | `Asia/Shanghai` | 显示与定时任务的系统时区 |

---

## 📖 文档导航

- 🐳 [Docker 部署与多架构构建](docs/Docker.md)
- ⚙️ [环境变量与配置说明](docs/Configuration.md)
- 🏗️ [项目架构与模块化指南](docs/Architecture.md)
- 🤖 [AI 客户端 (MCP) 接入指南](docs/MCP_GUIDE.md)
- 🌐 [官方宣传页与在线 OpenAPI 3.1.0 门户 (GitHub Pages)](https://samuel-0-0.github.io/media-go/)
- 💻 [开发者文档与 API 指南](docs/API_GUIDE.md)
- 🛠️ [本地开发与打包维护](docs/Development.md)
- 🧪 [测试与质量门禁指南](docs/Testing.md)

---

<div align="center">

仓库地址：[github.com/Samuel-0-0/media-go](https://github.com/Samuel-0-0/media-go) · 当前版本：**v2.62.36**

**如果 MediaGo 让你的日常观影更轻松省心，欢迎点一颗 ⭐ Star 支持！**

</div>
