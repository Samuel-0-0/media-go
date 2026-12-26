# MediaGo HTTP API 客户端开发指南

> 适用版本：**MediaGo v2.62.1**
> 机器可读契约：`docs/openapi.yaml`（OpenAPI 3.1.0，覆盖全部 **235** 条服务端路由并受 CI 门禁强校验）
> 协议基准：HTTP/1.1 + JSON (UTF-8) + Server-Sent Events (SSE) + HLS/MPEG-TS
> 在线交互调试：`GET /api/docs`（内置 Swagger UI 5，离线自动回退） · `GET /api/openapi.yaml`（二进制内嵌契约直出）

---

## 1. 快速上手与全局约定

### 1.1 鉴权与安全边界
- **管理与访问会话**：启用 `ACCESS_PASSWORD` 或多用户体系后，通过 `POST /api/access/login` 获取 `HttpOnly` Session Cookie；客户端请求需携带 Cookie。
- **同源写保护**：涉及配置修改、订阅导入、多仓探测、下载推送等写接口校验 `Origin`/`Referer` 同源策略，防止跨站请求伪造。
- **MCP 独立鉴权**：`GET/POST /api/mcp` 使用 `Authorization: Bearer <MCP_TOKEN>` 或 `X-MCP-Token`，详见 [`docs/MCP_GUIDE.md`](MCP_GUIDE.md)。
- **成人内容隔离**：未启用容器成人模式或非授权用户时，18+ 搜索与 `/api/jav/*` 接口自动返回空或拒绝访问。

### 1.2 错误响应与结构化业务失败约定
- 常规参数/权限/系统错误返回对应 HTTP 状态码（`400`/`401`/`403`/`404`/`500`）与 `{"error": "..."}`。
- **网盘站内解析（`POST /api/clouddrive/resolve`）**：可预期的业务级失败（未配置 Cookie/Token、天翼暂不支持站内直连、链接失效或提取码错误）返回 **`200 OK`** 结构化载荷，避免前端控制台噪音：
  ```json
  {
    "ok": false,
    "provider": "quark",
    "provider_label": "夸克网盘",
    "credential_ready": false,
    "need_credential": true,
    "error": "尚未配置夸克网盘 Cookie，请前往设置页配置后重试"
  }
  ```

---

## 2. 核心新增能力调用示例（v2.61–v2.62）

### 2.1 全网盘聚合搜索与站内目录解析
```bash
# 全网盘搜索（PanSou + Telegram 公开频道，按网盘类型分组）
curl -s "http://127.0.0.1:8080/api/clouddrive/search?kw=%E4%B8%89%E4%BD%93"

# 站内解析单条分享链接（返回真实 file_name / size / size_text / quality_tag / play_token）
curl -s -X POST "http://127.0.0.1:8080/api/clouddrive/resolve" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://pan.quark.cn/s/xxxxxxxx","passcode":"Ab12"}'
```

### 2.2 并发磁力聚合搜索与一键推送下载器
```bash
# 并发检索全部启用的磁力订阅源（自动解析 4K/原盘/HDR/杜比视界/HEVC 与文件体积）
curl -s "http://127.0.0.1:8080/api/tvbox/magnet/search?kw=%E6%B5%81%E6%B5%AA%E5%9C%B0%E7%90%83"

# 推送磁力/种子至已配置的 qBittorrent 或 Transmission
curl -s -X POST "http://127.0.0.1:8080/api/tvbox/push-magnet" \
  -H "Content-Type: application/json" \
  -d '{"magnet":"magnet:?xt=urn:btih:...","title":"流浪地球2 4K"}'
```

### 2.3 TVBox 多仓探测（`storeHouse` / `urls`）
```bash
curl -s -X POST "http://127.0.0.1:8080/api/tvbox/subscriptions/inspect-multirepo" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://example.com/storehouse.json"}'
```

---

## 3. 全量接口索引（共 235 条，与 `docs/openapi.yaml` 实时对齐）

### 3.1 TVBox 订阅、多仓、片库、磁力、直播与 EPG（38 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/tvbox/aggregate/` | `GET/POST` | tvbox Aggregate (/api/tvbox/aggregate/) |
| `/api/tvbox/cache/config` | `GET/POST` | tvbox Cache Config (/api/tvbox/cache/config) |
| `/api/tvbox/catalog` | `GET/POST` | tvbox Catalog (/api/tvbox/catalog) |
| `/api/tvbox/custom-sources` | `GET/POST/DELETE` | tvbox Custom Sources (/api/tvbox/custom-sources) |
| `/api/tvbox/diagnostic` | `GET` | tvbox Diagnostic (/api/tvbox/diagnostic) |
| `/api/tvbox/epg` | `GET` | tvbox EPG (/api/tvbox/epg) |
| `/api/tvbox/epg/channel` | `GET` | tvbox EPGChannel (/api/tvbox/epg/channel) |
| `/api/tvbox/epg/config` | `GET/POST` | tvbox EPGConfig (/api/tvbox/epg/config) |
| `/api/tvbox/epg/refresh` | `POST` | tvbox EPGRefresh (/api/tvbox/epg/refresh) |
| `/api/tvbox/export` | `GET` | tvbox Export (/api/tvbox/export) |
| `/api/tvbox/governance` | `GET/POST` | tvbox Governance (`paged=1`, orthogonal `domain`/`status`/`repo` filters, `domain_counts`, `force_full`, `clear_runs`/`delete_run`/`clear_live_logs`/`clear_deconstruct_logs`) |
| `/api/tvbox/hls-proxy` | `GET` | tvbox HLSProxy (/api/tvbox/hls-proxy) |
| `/api/tvbox/live-export` | `GET` | tvbox Live Playlist Export (/api/tvbox/live-export) |
| `/api/tvbox/live-export/` | `GET` | tvbox Live Playlist Export (/api/tvbox/live-export/) |
| `/api/tvbox/live/LiveStreams/Close` | `POST` | tvbox Close Live Stream (/api/tvbox/live/LiveStreams/Close) |
| `/api/tvbox/live/PlaybackInfo` | `POST` | tvbox Live Playback Info (/api/tvbox/live/PlaybackInfo) |
| `/api/tvbox/live/Videos/ActiveEncodings` | `POST` | tvbox Close Live Stream (/api/tvbox/live/Videos/ActiveEncodings) |
| `/api/tvbox/live/hls/` | `GET` | tvbox Live Hls (/api/tvbox/live/hls/) |
| `/api/tvbox/live/line-feedback` | `POST` | tvbox Live Line Feedback (/api/tvbox/live/line-feedback) |
| `/api/tvbox/live/merged` | `GET` | tvbox Live Merged (/api/tvbox/live/merged) |
| `/api/tvbox/live/probe` | `POST` | tvbox Live Probe (/api/tvbox/live/probe) |
| `/api/tvbox/live/stream` | `GET` | tvbox Live Stream (/api/tvbox/live/stream) |
| `/api/tvbox/live/stream/` | `GET` | tvbox Live Stream (/api/tvbox/live/stream/) |
| `/api/tvbox/magnet/search` | `GET` | tvbox Magnet Aggregate Search (/api/tvbox/magnet/search) |
| `/api/tvbox/media` | `GET` | tvbox Media (/api/tvbox/media) |
| `/api/tvbox/media/` | `GET` | tvbox Media (/api/tvbox/media/) |
| `/api/tvbox/parse` | `GET` | tvbox External Parse (/api/tvbox/parse) |
| `/api/tvbox/player` | `GET` | tvbox Player (/api/tvbox/player) |
| `/api/tvbox/push-magnet` | `POST` | tvbox Push Magnet (/api/tvbox/push-magnet) |
| `/api/tvbox/source-info` | `GET` | 查询源详情、持久化分类与自动识别成人分类（支持 `?source=<id>&fetch_cats=1` 按需实时拉取并落盘） |
| `/api/tvbox/sources` | `GET/POST/DELETE` | tvbox Sources (/api/tvbox/sources) |
| `/api/tvbox/subscriptions` | `GET/POST/DELETE` | tvbox Subscriptions (/api/tvbox/subscriptions) |
| `/api/tvbox/subscriptions/inspect-multirepo` | `POST` | tvbox Multi-Repo Inspect (/api/tvbox/subscriptions/inspect-multirepo) |
| `/api/tvbox/subtitle` | `GET` | tvbox Subtitle (/api/tvbox/subtitle) |
| `/api/tvbox/watermark/evidence/` | `GET` | tvbox Watermark Evidence (/api/tvbox/watermark/evidence/) |
| `/api/tvbox/watermark/mark` | `POST` | tvbox Watermark Mark (/api/tvbox/watermark/mark) |
| `/api/tvbox/watermark/probe` | `POST` | tvbox Watermark Probe (/api/tvbox/watermark/probe) |
| `/api/tvbox/watermark/reset-auto` | `POST` | tvbox Watermark Reset Auto (/api/tvbox/watermark/reset-auto) |

### 3.2 网盘聚合搜索、站内解析与凭证管理（6 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/clouddrive/cache/clear` | `POST` | cloud Drive Clear Cache (/api/clouddrive/cache/clear) |
| `/api/clouddrive/drivers` | `GET` | cloud Drive Drivers (/api/clouddrive/drivers) |
| `/api/clouddrive/resolve` | `POST` | cloud Drive Resolve (/api/clouddrive/resolve) |
| `/api/clouddrive/search` | `GET` | cloud Drive Search (/api/clouddrive/search) |
| `/api/clouddrive/status` | `GET` | cloud Drive Status (/api/clouddrive/status) |
| `/api/clouddrive/verify` | `POST` | cloud Drive Verify (/api/clouddrive/verify) |

### 3.3 音乐库、歌单、订阅源与播放（19 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/canvas/audio` | `GET` | canvas Audio Stream (/api/canvas/audio) |
| `/api/canvas/config` | `GET` | canvas Config (/api/canvas/config) |
| `/api/canvas/video` | `GET` | canvas Video Stream (/api/canvas/video) |
| `/api/music/albums/detail` | `GET` | music Album Detail (/api/music/albums/detail) |
| `/api/music/artists` | `GET` | music Artists (/api/music/artists) |
| `/api/music/artists/detail` | `GET` | music Artist Detail (/api/music/artists/detail) |
| `/api/music/charts` | `GET` | music Charts (/api/music/charts) |
| `/api/music/library` | `GET/POST` | music Library (/api/music/library) |
| `/api/music/lyric` | `GET` | music Lyric (/api/music/lyric) |
| `/api/music/playlists/detail` | `GET` | music Playlist Detail (/api/music/playlists/detail) |
| `/api/music/playlists/import` | `POST` | music Playlist Import (/api/music/playlists/import) |
| `/api/music/playlists/search` | `GET` | music Playlist Search (/api/music/playlists/search) |
| `/api/music/playlists/square` | `GET` | music Playlist Square (/api/music/playlists/square) |
| `/api/music/playlists/sync` | `POST` | music Playlist Sync (/api/music/playlists/sync) |
| `/api/music/search` | `GET` | music Search (/api/music/search) |
| `/api/music/sources` | `GET/POST/DELETE` | music Sources (/api/music/sources) |
| `/api/music/sources/probe` | `POST` | music Sources Probe (/api/music/sources/probe) |
| `/api/music/sources/sync` | `POST` | music Sources Sync (/api/music/sources/sync) |
| `/api/music/sources/toggle` | `POST` | music Sources Toggle (/api/music/sources/toggle) |
| `/api/music/sources/upload` | `POST` | music Sources Upload (/api/music/sources/upload) |
| `/api/music/stream` | `GET` | music Stream (/api/music/stream) |
| `/api/music/url` | `POST` | music URL (/api/music/url) |

### 3.4 有声书、播客 RSS 与收听进度（10 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/audiobook/cache/clear` | `POST` | audiobook Clear Cache (/api/audiobook/cache/clear) |
| `/api/audiobook/from-clouddrive` | `POST` | audiobook From Cloud Drive (/api/audiobook/from-clouddrive) |
| `/api/audiobook/local` | `GET` | audiobook Local (/api/audiobook/local) |
| `/api/audiobook/local/cover` | `GET` | audiobook Local Cover (/api/audiobook/local/cover) |
| `/api/audiobook/local/stream` | `GET` | audiobook Local Stream (/api/audiobook/local/stream) |
| `/api/audiobook/progress` | `GET/POST` | audiobook Progress (/api/audiobook/progress) |
| `/api/audiobook/rss` | `GET/POST/DELETE` | audiobook RSS (/api/audiobook/rss) |
| `/api/audiobook/shelf` | `GET/POST/DELETE` | audiobook Shelf (/api/audiobook/shelf) |
| `/api/audiobook/status` | `GET` | audiobook Status (/api/audiobook/status) |
| `/api/audiobook/stream` | `GET` | audiobook Stream Proxy (/api/audiobook/stream) |

### 3.5 豆瓣片单、榜单与影片匹配（9 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/douban/catalog` | `GET` | douban Catalog (/api/douban/catalog) |
| `/api/douban/hero` | `GET` | douban Hero (/api/douban/hero) |
| `/api/douban/match` | `GET` | douban Match (/api/douban/match) |
| `/api/douban/probe` | `GET` | douban Probe (/api/douban/probe) |
| `/api/douban/subject` | `GET` | douban Subject (/api/douban/subject) |
| `/api/douban/video` | `GET` | douban Video (/api/douban/video) |
| `/api/tmdb/match` | `GET` | tmdb Match (/api/tmdb/match) |
| `/api/upcoming/catalog` | `GET` | upcoming Catalog (/api/upcoming/catalog) |
| `/api/upcoming/watchlist` | `GET/POST/DELETE` | upcoming Watchlist (/api/upcoming/watchlist) |

### 3.6 番剧、Bangumi 与 Mikan 追番（12 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/anime` | `GET` | anime (/api/anime) |
| `/api/anime/stills` | `GET` | anime Stills (/api/anime/stills) |
| `/api/bangumi` | `GET` | bangumi (/api/bangumi) |
| `/api/bangumi/bindings` | `GET/POST/DELETE` | bangumi Bindings (/api/bangumi/bindings) |
| `/api/crawl` | `POST` | crawl (/api/crawl) |
| `/api/mikan/auto-match` | `POST` | mikan Auto Match (/api/mikan/auto-match) |
| `/api/mikan/bindings` | `GET/POST/DELETE` | mikan Bindings (/api/mikan/bindings) |
| `/api/mikan/candidates` | `GET` | mikan Candidates (/api/mikan/candidates) |
| `/api/mikan/filters` | `GET, POST` | 按番剧读写 Mikan 独立过滤规则（`anime_id` + `subgroup` / `keywords` / `exclude_keywords`），保存后自动重筛 RSS |
| `/api/mikan/items` | `GET/POST` | mikan Items (/api/mikan/items) |
| `/api/mikan/refresh` | `POST` | mikan Refresh (/api/mikan/refresh) |
| `/api/seasons/` | `GET` | season (/api/seasons/) |
| `/api/subscriptions` | `GET/POST/DELETE` | subscriptions (/api/subscriptions) |

### 3.7 私有媒体服务器（Emby / Jellyfin / Plex）（11 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/mediaserver/hls/` | `GET` | media Server HLSProxy (/api/mediaserver/hls/) |
| `/api/mediaserver/home` | `GET` | media Server Home (/api/mediaserver/home) |
| `/api/mediaserver/image/` | `GET` | media Server Image Proxy (/api/mediaserver/image/) |
| `/api/mediaserver/instances` | `GET/POST/DELETE` | media Server Instances (/api/mediaserver/instances) |
| `/api/mediaserver/item` | `GET` | media Server Item Detail (/api/mediaserver/item) |
| `/api/mediaserver/items` | `GET` | media Server Items (/api/mediaserver/items) |
| `/api/mediaserver/playback` | `POST` | media Server Playback (/api/mediaserver/playback) |
| `/api/mediaserver/progress` | `POST` | media Server Progress (/api/mediaserver/progress) |
| `/api/mediaserver/stream/` | `GET` | media Server Stream Proxy (/api/mediaserver/stream/) |
| `/api/mediaserver/subtitle/` | `GET` | media Server Subtitle Proxy (/api/mediaserver/subtitle/) |
| `/api/mediaserver/test` | `POST` | media Server Test (/api/mediaserver/test) |

### 3.8 AI 管家（LLM / TTS / Canvas 2D 伴侣皮肤、长期记忆与实时多模态）（23 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/concierge/chat` | `POST` | concierge Chat (/api/concierge/chat，支持 `media_context`、`screen_frame` 视觉抽帧与 `watch_along` 陪看模式) |
- `POST /api/concierge/dance-choreography`：AI 增强音乐伴舞编排接口（按歌曲名+歌手分析曲风与情绪，基于白名单动作库返回顺序舞谱 JSON，服务端持久化缓存；传 `{"action":"clear"}` 清空缓存）。
- `POST /api/concierge/generate-motion`：AI 文字造动作接口（根据自然语言描述生成经过角度限幅与校验的 VRM 1.0 骨骼关键帧 Motion Spec JSON，前端实时编译为标准 `.vrma` 试演、下载或上传保存）。
- `POST /api/concierge/mascot/rename`：重命名本地已导入的 3D VRM 模型（管理员权限，传 `{"id":"...","name":"新名称"}`）。
| `/api/concierge/config` | `GET/POST` | concierge Config (/api/concierge/config) |
| `/api/concierge/live/config` | `GET` | concierge Live Multimodal Config (/api/concierge/live/config，查询 Gemini Live / OpenAI Realtime 全双工会话能力) |
| `/api/concierge/mascot/builtin/` | `GET` | 读取内置开源 3D VRM 伴侣角色模型（双马尾琉璃 `AvatarSample_B.vrm`）（优先本地 `mascot-models/` 或 `/data/mascot-models/`，缺失时自动经镜像拉取并持久化缓存至 `/data/mascot-models/`） |
| `/api/concierge/mascot/delete` | `POST` | concierge Mascot Skin Delete (/api/concierge/mascot/delete) |
| `/api/concierge/mascot/files/` | `GET` | concierge Mascot Skin Files (/api/concierge/mascot/files/) |
| `/api/concierge/mascot/skins` | `GET` | 列出已上传的自定义 3D 伴侣模型与动作（含 kind: vrm/vrma/zip 与访问路径） |
| `/api/concierge/mascot/upload` | `POST` | 上传自定义 3D 伴侣角色 (.vrm)、舞蹈动作 (.vrma) 或模型压缩包 (.zip)，上限 40MB，校验 GLB 魔数 |
| `/api/concierge/memories` | `GET/POST` | concierge Memories List/Save (/api/concierge/memories) |
| `/api/concierge/memories/delete` | `POST` | concierge Memories Delete (/api/concierge/memories/delete) |
| `/api/concierge/models` | `POST` | concierge List Models (/api/concierge/models) |
| `/api/concierge/openai-oauth/complete` | `POST` | concierge Open AIOAuth Complete (/api/concierge/openai-oauth/complete) |
| `/api/concierge/openai-oauth/logout` | `POST` | concierge Open AIOAuth Logout (/api/concierge/openai-oauth/logout) |
| `/api/concierge/openai-oauth/poll` | `POST` | concierge Open AIOAuth Poll (/api/concierge/openai-oauth/poll) |
| `/api/concierge/openai-oauth/start` | `POST` | concierge Open AIOAuth Start (/api/concierge/openai-oauth/start) |
| `/api/concierge/openai-oauth/status` | `GET` | concierge Open AIOAuth Status (/api/concierge/openai-oauth/status) |
| `/api/concierge/relay` | `GET/POST` | concierge Relay (/api/concierge/relay) |
| `/api/concierge/relay/probe` | `POST` | concierge Relay Probe (/api/concierge/relay/probe) |
| `/api/concierge/relay/reset` | `POST` | concierge Relay Reset (/api/concierge/relay/reset) |
| `/api/concierge/relay/test` | `POST` | concierge Relay Test (/api/concierge/relay/test) |
| `/api/concierge/status` | `GET` | concierge Status (/api/concierge/status) |
| `/api/concierge/test-llm` | `POST` | concierge Test LLM (/api/concierge/test-llm) |
| `/api/concierge/test-tts` | `POST` | concierge Test TTS (/api/concierge/test-tts) |
| `/api/concierge/tts` | `POST` | concierge TTS (/api/concierge/tts) |

### 3.9 投屏接收端与 DLNA 局域网投屏（11 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/cast/control` | `POST` | cast Control (/api/cast/control) |
| `/api/cast/events` | `GET` | cast Events (/api/cast/events) |
| `/api/cast/push` | `POST` | cast Push (/api/cast/push) |
| `/api/cast/report` | `POST` | cast Report (/api/cast/report) |
| `/api/cast/state` | `GET` | cast State (/api/cast/state) |
| `/api/cast/stream` | `GET` | cast Stream (/api/cast/stream) |
| `/api/cast/stream/` | `GET` | cast Stream (/api/cast/stream/) |
| `/api/dlna/devices` | `GET` | dlna Devices (/api/dlna/devices) |
| `/api/dlna/music-queue` | `GET/POST` | dlna Music Queue (/api/dlna/music-queue) |
| `/api/dlna/music-queue/control` | `POST` | dlna Music Queue Control (/api/dlna/music-queue/control) |
| `/api/dlna/play` | `POST` | dlna Play (/api/dlna/play) |

### 3.10 服务端离线预缓存与下载任务（7 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/downloads` | `GET/POST/DELETE` | downloads (/api/downloads) |
| `/api/downloads/organize` | `POST` | organize Downloads (/api/downloads/organize) |
| `/api/offline/lookup` | `GET` | offline Lookup (/api/offline/lookup) |
| `/api/offline/play/` | `GET` | offline Play (/api/offline/play/) |
| `/api/offline/tasks` | `GET/POST/DELETE` | offline Tasks (/api/offline/tasks) |
| `/api/offline/tasks/` | `GET/POST/DELETE` | offline Task Action (/api/offline/tasks/) |
| `/api/offline/tasks/batch` | `POST` | offline Tasks Batch (/api/offline/tasks/batch) |

### 3.11 用户账号、鉴权、收藏、历史与分享（19 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/access-logs` | `GET` | access Logs (/api/access-logs) |
| `/api/access/lock` | `GET/POST` | page Lock (/api/access/lock) |
| `/api/access/login` | `GET/POST` | access Login (/api/access/login) |
| `/api/access/logout` | `POST` | access Logout (/api/access/logout) |
| `/api/access/profile` | `GET/POST/DELETE` | access Profile (/api/access/profile) |
| `/api/favorites` | `GET/POST/DELETE` | favorites (/api/favorites) |
| `/api/favorites/anime` | `GET` | favorite Anime (/api/favorites/anime) |
| `/api/favorites/preferences` | `GET/POST` | media Preferences (/api/favorites/preferences) |
| `/api/history` | `GET/POST/DELETE` | history (/api/history) |
| `/api/share/` | `GET/POST/DELETE` | share API (`/api/share/:token`, `catalog?source=<source_id>` returning `active_source_id`, `player`, `versions`, `progress`, `unlock`) |
| `/api/shares` | `GET/POST/DELETE` | shares (/api/shares) |
| `/api/shares/` | `GET/POST/DELETE` | share Management (/api/shares/) |
| `/api/user/state` | `GET/POST` | user State (/api/user/state) |
| `/api/users` | `GET/POST/DELETE` | users (/api/users) |
| `/api/users/` | `GET/POST/DELETE` | users (/api/users/) |
| `/api/users/avatar` | `GET/POST/DELETE` | user Avatar (/api/users/avatar) |
| `/api/users/avatar/` | `GET/POST/DELETE` | user Avatar (/api/users/avatar/) |
| `/api/users/reset-data` | `POST` | users Reset Data (/api/users/reset-data) |
| `/api/users/stats` | `GET` | users Stats (/api/users/stats) |

### 3.12 观影统计、影人偏好与推荐引擎（13 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/analytics/adult` | `GET` | analytics Adult (/api/analytics/adult) |
| `/api/analytics/ai-profile/refresh` | `POST` | analytics AIProfile Refresh (/api/analytics/ai-profile/refresh) |
| `/api/analytics/feedback` | `POST` | analytics Feedback (/api/analytics/feedback) |
| `/api/analytics/overview` | `GET` | analytics Overview (/api/analytics/overview) |
| `/api/analytics/recommendations` | `GET` | analytics Recommendations (/api/analytics/recommendations) |
| `/api/analytics/taste-memories` | `GET/POST/DELETE` | analytics Taste Memories (/api/analytics/taste-memories) |
| `/api/analytics/train` | `POST` | analytics Train (/api/analytics/train) |
| `/api/analytics/vibe-search` | `POST` | analytics Vibe Search (/api/analytics/vibe-search) |
| `/api/cover` | `GET` | cover (/api/cover) |
| `/api/media/detail-binding` | `GET/POST` | media Detail Binding (/api/media/detail-binding) |
| `/api/person/detail` | `GET` | person Detail (/api/person/detail) |
| `/api/person/preferences` | `GET/POST` | person Preferences (/api/person/preferences) |
| `/api/search` | `GET` | search (/api/search) |

### 3.13 18+ 扩展源与下载器推送（仅成人模式开启时可用）（8 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/jav/catalog` | `GET` | jav Catalog (/api/jav/catalog) |
| `/api/jav/config` | `GET/POST` | jav Config (/api/jav/config) |
| `/api/jav/detail` | `GET` | jav Detail (/api/jav/detail) |
| `/api/jav/play` | `GET` | jav Play (/api/jav/play) |
| `/api/jav/push` | `POST` | jav Push (/api/jav/push) |
| `/api/jav/sources` | `GET` | jav Sources (/api/jav/sources) |
| `/api/jav/stream` | `GET` | jav Stream (/api/jav/stream) |
| `/api/jav/stream/` | `GET` | jav Stream (/api/jav/stream/) |

### 3.14 系统配置、存储治理、日志、授权、MCP 与 OpenAPI（36 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/api/cache` | `GET/POST/DELETE` | cache Management (/api/cache) |
| `/api/debug/client-log` | `POST` | debug Client Log (/api/debug/client-log) |
| `/api/debug/logs` | `GET` | debug Logs (/api/debug/logs) |
| `/api/debug/logs/export` | `GET` | debug Logs Export (/api/debug/logs/export) |
| `/api/docs` | `GET` | GET /api/docs (Interactive Swagger UI / Offline OpenAPI Explorer) |
| `/api/events` | `GET` | events SSE (/api/events) |
| `/api/flaresolverr/status` | `GET` | flare Solverr Status (/api/flaresolverr/status) |
| `/api/flaresolverr/v1` | `POST` | flare Solverr V1 (/api/flaresolverr/v1) |
| `/api/governance/alerts` | `GET/POST` | governance Alerts (/api/governance/alerts) |
| `/api/license/activate` | `POST` | license Activate (/api/license/activate) |
| `/api/license/deactivate` | `POST` | license Deactivate (/api/license/deactivate) |
| `/api/license/heartbeat` | `POST` | license Heartbeat (/api/license/heartbeat) |
| `/api/license/status` | `GET` | license Status (/api/license/status) |
| `/api/mcp` | `POST` | mcp (/api/mcp) |
| `/api/openapi.yaml` | `GET` | GET /api/openapi.yaml (OpenAPI 3.1.0 Specification) |
| `/api/providers` | `GET` | providers Manifest (/api/providers) |
| `/api/proxy/direct-list.txt` | `GET` | direct List (/api/proxy/direct-list.txt) |
| `/api/settings` | `GET/PUT` | handler (/api/settings) |
| `/api/settings/github-proxy/test` | `POST` | github Proxy Test (/api/settings/github-proxy/test) |
| `/api/source/` | `GET` | source (/api/source/) |
| `/api/sources` | `GET` | sources (/api/sources) |
| `/api/storage/optimize` | `POST` | storage Optimize (/api/storage/optimize) |
| `/api/storage/overview` | `GET` | storage Overview (/api/storage/overview) |
| `/api/system/backup` | `GET` | system Backup (/api/system/backup) |
| `/api/system/backup/verify` | `POST` | system Backup Verify (/api/system/backup/verify) |
| `/api/system/doctor` | `GET` | system Doctor (/api/system/doctor) |
| `/api/system/doctor/alert-test` | `POST` | system Doctor Alert Test (/api/system/doctor/alert-test) |
| `/api/system/restore` | `POST` | system Restore (/api/system/restore) |
| `/api/system/tasks` | `GET` | system Tasks (/api/system/tasks) |
| `/api/system/tasks/cancel` | `POST` | system Task Cancel (/api/system/tasks/cancel) |
| `/api/system/upgrade` | `POST` | system Upgrade (/api/system/upgrade) |
| `/api/system/upgrade/status` | `GET` | system Upgrade Status (/api/system/upgrade/status) |
| `/api/tls/cert` | `GET` | tls Cert Download (/api/tls/cert) |
| `/api/ui/config` | `GET` | ui Config (/api/ui/config) |
| `/api/version` | `GET` | version (/api/version) |
| `/api/version/check` | `GET` | version Check (/api/version/check) |

### 3.15 公开静态流、M3U/EPG 导出与健康探针（14 条）

| 路径 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/direct-list.txt` | `GET` | direct List (/direct-list.txt) |
| `/dlna/AVTransport.xml` | `GET` | dlna AVTransport XML (/dlna/AVTransport.xml) |
| `/dlna/ConnectionManager.xml` | `GET` | dlna Connection XML (/dlna/ConnectionManager.xml) |
| `/dlna/RenderingControl.xml` | `GET` | dlna Rendering XML (/dlna/RenderingControl.xml) |
| `/dlna/control/avtransport` | `POST` | dlna AVTransport Control (/dlna/control/avtransport) |
| `/dlna/control/connection` | `POST` | dlna Connection Control (/dlna/control/connection) |
| `/dlna/control/rendering` | `POST` | dlna Rendering Control (/dlna/control/rendering) |
| `/dlna/device.xml` | `GET` | dlna Device XML (/dlna/device.xml) |
| `/dlna/event/` | `GET/POST` | dlna Event Stub (/dlna/event/) |
| `/healthz` | `GET` | health (/healthz) |
| `/hls/` | `GET` | tvbox Live Stream (/hls/) |
| `/iptv.m3u` | `GET` | tvbox Live Playlist Export (/iptv.m3u) |
| `/iptv.txt` | `GET` | tvbox Live Playlist Export (/iptv.txt) |
| `/share/` | `GET` | share Page (/share/) |

### 多渠道通知中心与追番自动下载（v2.62.55+）

- `GET /api/notifications/config`（管理员）：获取多渠道通知中心配置（密钥字段已脱敏）、兼容旧版 Webhook 列表、分模块事件与内容策略及最近 50 条投递日志。
- `PUT /api/notifications/config`（管理员、同源）：保存多渠道通知配置并热生效。支持 `wecom_bot`、`wecom_app`、`telegram`、`bark`、`dingtalk`、`feishu`、`custom_webhook` 7 类渠道，以及 `anime`、`upcoming`、`governance`、`doctor`、`offline_cache` 5 大模块的独立事件开关、目标渠道路由与内容要素开关（`include_detail` / `include_image` / `include_link` / `include_fields` / `title_prefix` / `custom_template`）。（其中 `modules.doctor` 支持 `doctor_interval_hours` 巡检间隔 1–168 小时与 `doctor_alert_level` 告警级别 `warn`/`error`）
- `POST /api/notifications/test`（管理员、同源）：向指定 `channel_id` 或临时传入的 `channel` 配置发送测试通知并记录日志。
- `GET /api/notifications/logs` / `DELETE /api/notifications/logs`（管理员）：查询或清空最近 50 条通知投递日志。
- `POST /api/mikan/filters` & `POST /api/subscriptions`：新增可选布尔字段 `auto_download`，开启后当 Mikan RSS 检测到符合规则的新种子时将自动推送至已配置的 qBittorrent / Transmission 下载器，并触发 `anime.download_pushed` 结果通知。

- `GET /api/music/artists` & `GET /api/music/artists/detail`（v2.62.59+）：默认 `source=all` 自动并发聚合网易云（`wy`）与 QQ 音乐（`tx`）歌手并按归一化简繁名去重（附带 `alt_ids`），歌手详情同步合并双平台热门歌曲（挂载 `alternatives` 支持行内切源）与专辑列表；仍兼容显式传 `source=wy` 或 `source=tx`。
- `GET /api/music/search?source=all`（v2.62.56+）：全平台聚合搜歌自动按规范化歌名（保留版本词、清洗影视推广副标题）+ 归一化排序歌手 + 15 秒时长差保护合并跨源同一曲目，按平台优先级与元数据完整度返回主源，其余匹配源挂在 `alternatives` 数组中供前端行内切换。
