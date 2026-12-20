# MediaGo HTTP API 客户端开发指南

> 适用版本：**MediaGo v2.49.2**
> 协议基准：HTTP/1.1 + JSON (UTF-8) + Server-Sent Events (SSE) + HLS/MPEG-TS
> 文档定位：面向第三方独立客户端（iOS / Android / Desktop / TV / Web / CLI）的完整接口契约、请求体格式、响应结构与端到端调用指南。

## 1. 快速上手与全局约定

### 1.1 基础地址与编码规范

- **Base URL**：`http://<host>:<port>`（默认端口 `8080`，例如 `http://192.168.1.10:8080`）。
- **请求体编码**：除文件上传（`multipart/form-data`）外，所有写接口均使用 `Content-Type: application/json; charset=utf-8`。
- **严格 JSON 校验**：登录、页面锁、历史记录、收藏、DLNA 投屏、聚合播放等核心写接口在服务端启用了 `json.Decoder.DisallowUnknownFields()`，**传入未定义的多余字段会直接返回 `400 Bad Request`**，请严格按本文档给出的字段名构造 JSON。
- **查询参数白名单**：部分核心接口（如 `/api/search`、`/api/tvbox/player`、`/api/tvbox/aggregate/play/{id}`）校验 Query Key 白名单，传入未知查询参数会返回 `400 Bad Request`（`"未知查询参数"`）。

### 1.2 统一错误格式与 HTTP 状态码

所有 API 错误均返回统一 JSON 对象：

``json
{
  "error": "用户名或密码错误"
}
``

| HTTP 状态码 | 含义 | 客户端推荐处理 |
| :--- | :--- | :--- |
| `200 OK` | 请求成功 | 解析 JSON 或媒体流 |
| `204 No Content` | CORS 预检或无内容成功响应 | 无需解析 Body |
| `400 Bad Request` | JSON 语法错、包含未知字段、缺失必填项或查询参数非法 | 检查请求体与参数拼写 |
| `401 Unauthorized` | 未登录、Session 过期或登录凭据错误 | 跳转登录流程并刷新 Cookie |
| `403 Forbidden` | 无权限（非管理员、无成人权限、未解锁许可特性或跨站同源拦截） | 检查用户角色与请求头 |
| `404 Not Found` | 资源或会话 ID 不存在 | 刷新列表或重新探测 |
| `405 Method Not Allowed` | HTTP 方法错误（响应头含 `Allow`） | 核对 GET/POST/PUT/DELETE |
| `409 Conflict` | 状态冲突（如 DLNA 尚未扫描设备、任务运行中） | 先执行前置步骤 |
| `410 Gone` | 临时会话过期（如聚合版本会话 `version_id` 超时） | 重新发起探测 |
| `429 Too Many Requests` | 触发频控（登录失败 1 分钟内超 8 次） | 提示稍后重试 |
| `503 Service Unavailable` | 内部代理或依赖引擎尚未就绪 | 指数退避重试 |

### 1.3 同源校验（Same-Origin）与原生客户端注意事项

所有状态变更接口（`POST` / `PUT` / `DELETE`）均校验 `sameOriginMutationAllowed(r)`：
- 若请求携带 `Sec-Fetch-Site` 请求头，且值不为 `same-origin` 或 `none`，返回 `403`。
- 若请求携带 `Origin` 请求头，且与当前服务端 `Host` / 协议不一致，返回 `403`。
- **原生客户端（iOS/Android/Desktop/CLI）开发提示**：只要**不主动附加 `Origin` 和 `Sec-Fetch-Site` 请求头**，即可直接通过同源校验，无需额外处理 CSRF Token。

## 2. 认证、会话与页面密码锁

MediaGo 使用 **HttpOnly Cookie** 维持会话：
- **Cookie 名称**：`mediago_access`
- **属性**：`Path=/; HttpOnly; SameSite=Lax; Max-Age=604800`（7 天有效；HTTPS 下自动附加 `Secure`）
- **客户端实现要求**：启用标准 Cookie Jar（如 `curl -c cookies.txt -b cookies.txt`、OkHttp `CookieJar`、`URLSession` 默认存储或 `axios` `withCredentials: true`）。

### 2.1 第一步：探测服务端登录状态与初始化配置

在启动客户端或进入登录页前，先调用 `GET /api/access/login`（免登录白名单接口）：

``bash
curl -s http://192.168.1.10:8080/api/access/login
``

**响应示例（已登录）**：

``json
{
  "configured": true,
  "authenticated": true,
  "multi_user": true,
  "dlna_renderer_enabled": true,
  "enabled_extensions": ["music", "audiobook", "anime", "clouddrive", "private_media", "douban", "analytics", "ai_concierge", "mcp", "downloader", "cast"],
  "av_explore_unlocked": true,
  "canvas_config": {},
  "page_locks": {
    "settings_configured": false,
    "settings_sig": "",
    "av_configured": true,
    "av_sig": "a1b2c3d4",
    "timeout_seconds": 60,
    "updated_at": "2026-12-14T10:00:00Z"
  },
  "user": {
    "id": "u_admin",
    "username": "admin",
    "role": "admin",
    "avatar": "",
    "allow_adult": true,
    "allowed_modules": ["cinema", "music", "anime", "live", "cast", "search", "aggregate_play", "av", "favorites", "history", "settings"],
    "must_change_password": false,
    "license_tier": "vip",
    "licensed_features": ["normal_subscription_watch", "multi_user", "av_aggregate"]
  }
}
``

- 当 `configured: false` 时，服务端未设置访问密码，直接允许访问全部普通接口。
- 当 `configured: true` 且 `authenticated: false` 时，客户端需引导用户登录；若 `multi_user: true` 显示“用户名 + 密码”输入框，若 `multi_user: false` 仅需输入“访问密码”。

### 2.2 第二步：执行登录

- **接口**：`POST /api/access/login`
- **请求体限制**：最大 `4096` 字节，启用 `DisallowUnknownFields()`。
- **失败限流**：同一 IP 每分钟最多失败 `8` 次，超过返回 `429`。

**请求体 JSON（多用户模式）**：

``json
{
  "username": "admin",
  "password": "your_password_here"
}
``

**请求体 JSON（单密码模式，`username` 可省略或传空串）**：

``json
{
  "password": "your_access_password"
}
``

**curl 示例（保存 Cookie 到文件）**：

``bash
curl -i -c cookies.txt \
  -X POST http://192.168.1.10:8080/api/access/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"your_password_here"}'
``

**成功响应（`200 OK` + `Set-Cookie: mediago_access=...`）**：

``json
{
  "configured": true,
  "authenticated": true,
  "user": {
    "id": "u_admin",
    "username": "admin",
    "role": "admin",
    "allow_adult": true,
    "allowed_modules": ["cinema", "music", "anime", "live", "cast", "search", "aggregate_play", "av", "favorites", "history", "settings"],
    "must_change_password": false
  }
}
``

**失败响应（`401 Unauthorized`）**：

``json
{
  "error": "用户名或密码错误"
}
``

### 2.3 第三步：退出登录

- **接口**：`POST /api/access/logout`
- **请求体**：无需请求体。

``bash
curl -b cookies.txt -c cookies.txt -X POST http://192.168.1.10:8080/api/access/logout
``

**响应（`200 OK`，同时清除 `mediago_access` Cookie）**：

``json
{
  "authenticated": false
}
``

### 2.4 页面密码锁与元数据默认来源设置

- **获取锁状态与元数据默认配置**：`GET /api/access/lock`

**响应示例**：

``json
{
  "settings_configured": false,
  "settings_sig": "",
  "av_configured": true,
  "av_sig": "a1b2c3d4",
  "timeout_seconds": 60,
  "updated_at": "2026-12-14T10:00:00Z",
  "detail_meta_provider": "douban",
  "person_meta_provider": "douban",
  "adult_detail_meta_provider": "source"
}
``

> `detail_meta_provider`、`adult_detail_meta_provider` 可选值为 `douban` / `tmdb` / `source`；`person_meta_provider` 可选值为 `douban` / `tmdb`。

- **校验页面锁密码**：`POST /api/access/lock`

``json
{
  "action": "verify",
  "scope": "av",
  "password": "my_lock_password"
}
``

- **更新页面锁配置（仅管理员）**：`POST` / `PUT` `/api/access/lock`

``json
{
  "action": "update",
  "settings_action": "keep",
  "av_action": "set",
  "av_password": "new_lock_password"
}
``

> `settings_action` 与 `av_action` 支持 `keep`（保持不变）、`set`（设置新密码）、`clear`（清除密码锁）。

### 2.5 免登录白名单接口

以下路径在未携带 `mediago_access` Cookie 时仍可访问：
- `GET /api/health`、`GET /api/version`、`GET /api/access/login`、`POST /api/access/login`、`POST /api/access/logout`
- 公开分享访问：`/api/shares/public/*`、`/s/*`
- 令牌授权的直播导出与投屏推送：`/api/tvbox/live-export`（需 Token）、`/api/cast/push`（支持 `CAST_PUSH_TOKEN`）、`/api/mcp`（独立 `MCP_TOKEN` 鉴权）

## 3. 用户、偏好与多端状态同步

### 3.1 修改当前用户密码

- **接口**：`POST /api/users/me/password`

``json
{
  "old_password": "old_password",
  "new_password": "new_strong_password"
}
``

### 3.2 多端播放与界面状态同步

- **获取状态**：`GET /api/user/state`
- **更新状态**：`POST /api/user/state`（合并或保存跳过片头/片尾 `skip_global`、`series_skip`、倍速 `series_speed`、主题配置等）

``json
{
  "skip_global": { "intro": 90, "outro": 120 },
  "series_speed": { "src_01::vod_123": 1.25 }
}
``

### 3.3 用户管理（仅管理员）

| 方法与路径 | 说明 | 请求体示例 |
| :--- | :--- | :--- |
| `GET /api/users` | 获取全部用户列表 | 无 |
| `POST /api/users` | 创建新用户 | `{"username":"alice","password":"pwd","role":"user","allow_adult":false,"allowed_modules":["cinema","music","search"]}` |
| `PUT /api/users` | 更新用户权限或密码 | `{"id":"u_xxx","role":"user","allow_adult":false,"allowed_modules":["cinema","live"]}` |
| `DELETE /api/users?id={user_id}` | 删除用户及隔离数据 | 无 |
| `POST /api/users/reset-data` | 清空指定用户历史/收藏/累计时长 | `{"user_id":"u_xxx"}` |

## 4. 全站搜索与影视元数据

### 4.1 聚合搜索（普通 JSON & SSE 流式）

- **接口**：`GET /api/search`
- **严格参数白名单**（只允许以下 5 个参数，传其他参数直接 `400`）：

| 参数名 | 必填 | 取值规则 | 说明 |
| :--- | :--- | :--- | :--- |
| `q` | 是 | 非空字符串，长度 `<= 200` | 搜索关键词 |
| `stream` | 否 | 仅允许 `1` | 传 `1` 时返回流式 NDJSON 实时推送各源结果 |
| `live` | 否 | 仅允许 `1` | 传 `1` 时同时检索电视直播频道 |
| `adult` | 否 | 仅允许 `1` 或 `only` | `1` 包含成人源，`only` 仅搜成人源（需用户具备 `allow_adult` 权限） |
| `audiobook` | 否 | 仅允许 `1` 或 `only` | `1` 包含有声书源，`only` 仅搜在线有声书源（默认影视聚合搜索自动排除有声书源） |

**普通请求示例**：

``bash
curl -b cookies.txt "http://192.168.1.10:8080/api/search?q=%E7%B9%81%E8%8A%B1"
``

**SSE 流式请求示例**：

``bash
curl -N -b cookies.txt "http://192.168.1.10:8080/api/search?q=%E7%B9%81%E8%8A%B1&stream=1"
``

SSE 事件类型包括 `start`、`result`（每个数据源返回即推送）、`done`。

### 4.2 豆瓣与 TMDB 影视及影人元数据

| 方法与路径 | 查询参数 | 用途 |
| :--- | :--- | :--- |
| `GET /api/douban` | `kind`（`movie`/`tv`/`anime`/`variety`）, `category`, `page`, `limit` | 获取豆瓣推荐片单与分类浏览 |
| `GET /api/douban/detail` | `id`（豆瓣条目 ID）或 `title`（片名）+ `year` | 获取影视剧情简介、评分、剧照与演职员表 |
| `GET /api/douban/person` | `id`（豆瓣影人 ID）或 `name`（影人姓名） | 获取豆瓣影人简介、头像与代表作 |
| `GET /api/tmdb/search` | `q`, `type`（`movie`/`tv`/`multi`）, `year` | TMDB 关键词检索 |
| `GET /api/tmdb/detail` | `id`, `type`（`movie`/`tv`） | TMDB 影视详情、分季信息与演职员 |
| `GET /api/tmdb/person` | `id` 或 `name` | TMDB 影人详情与作品年表 |
| `GET /api/lists/trending` | 无 | 获取热门趋势榜单 |
| `GET /api/lists/upcoming` | 无 | 获取即将上映/开播片单 |
| `GET /api/image` | `url`（URL 编码的图片地址） | 服务端图片代理（解决防盗链与跨域） |

## 5. TVBox 点播与多源聚合加速播放

### 5.1 点播数据源、目录与单源播放

1. **获取数据源列表**：`GET /api/tvbox/sources`（支持 `?include_adult=1` 或 `?adult_only=1`）。
2. **浏览单源分类目录与单源搜索**：`GET /api/tvbox/catalog?source={source_id}&category={cat_id}&page=1&q={keyword}`（支持 `q` 或兼容别名 `search` 进行单源关键词检索）。
3. **获取剧集详情与选集列表**：`GET /api/tvbox/detail?source={source_id}&item={item_id}`。
4. **解析单集播放地址**：`GET /api/tvbox/player`
   - **严格参数白名单**：仅允许 `source`、`item`、`episode`、`refresh`（`refresh=1` 强制跳过缓存重新解析）。

``bash
curl -b cookies.txt \
  "http://192.168.1.10:8080/api/tvbox/player?source=src_01&item=1024&episode=ep_01"
``

**响应示例**：

``json
{
  "url": "/api/tvbox/media?u=aHR0cHM6Ly9...&k=...",
  "original_url": "https://cdn.example.com/vod/ep01/index.m3u8",
  "type": "hls",
  "cached": false,
  "subtitles": [
    {
      "name": "简体中文",
      "url": "/api/tvbox/media?u=...",
      "format": "vtt",
      "lang": "zh"
    }
  ]
}
``

> 推荐客户端优先使用服务端返回的代理地址 `url`（已自动处理 Referer/User-Agent 与 HLS 广告切片过滤），仅在直连调试时参考 `original_url`。

### 5.2 多源聚合加速播放（标准 4 步闭环）

MediaGo 的核心亮点是将多条同片源聚合成单一抗卡顿 HLS 会话，支持首帧秒开与后台线路热加入。

#### 步骤 1：跨源匹配同名剧集

- **接口**：`GET /api/tvbox/aggregate/match`（注意为 **GET** 请求）
- **查询参数**：
  - `q`（必填）：片名，长度 `<= 200`
  - `primary_source`（可选）：主源 ID
  - `primary_item`（可选）：主源剧集 ID
  - `adult`（可选）：`1` 表示允许聚合 18+ 源
  - `refresh`（可选）：`1` 表示跳过持久化缓存，强制重新扫描并触发后台全量补全
  - `mode`（可选）：`full` 表示同步等待全量深度扫描完成（默认快返并在后台异步补全，通过 SSE `aggregate_match_update` 推送增量）
- **响应新增元数据**：`match_key`、`cache_hit`、`complete`、`expanding`、`updated_at`
- **手动触发追剧全量刷新**：`POST /api/tvbox/aggregate/match/refresh-followed`

``bash
curl -b cookies.txt \
  "http://192.168.1.10:8080/api/tvbox/aggregate/match?q=%E7%B9%81%E8%8A%B1&primary_source=src_01&primary_item=1024"
``

#### 步骤 2：探测并归类画质/片源版本

- **接口**：`POST /api/tvbox/aggregate/versions`（支持可选 `probe_mode: "fast" | "full" | "deep"`、`force_refresh`、`snapshot_only`、`preferred_source_ids`；默认优先 0ms 返回 SQLite 版本快照 `from_snapshot: true`，并随源治理自动裁剪与通过 SSE `aggregate_version_update` 推送更新）
- **请求体限制**：最大 `1MB`，启用 `DisallowUnknownFields()`。

**请求体 JSON**：

``json
{
  "sources": [
    { "s": "src_01", "i": "1024" },
    { "s": "src_02", "i": "8891" }
  ],
  "episode_id": "ep_01",
  "episode_name": "第01集",
  "episode_line": "默认线路",
  "primary_source": "src_01",
  "primary_item": "1024",
  "title": "繁花",
  "include_adult": false
}
``

> 注意 `sources` 数组元素的键名是紧凑字段 `"s"`（`source_id`）与 `"i"`（`item_id`）。

**响应示例**：

``json
{
  "versions": [
    {
      "id": "v_9f8e7d6c5b4a",
      "label": "版本 1 · 1080P · 2 条线路",
      "duration": 2742.5,
      "width": 1920,
      "height": 1080,
      "sources": [
        {
          "source_id": "src_01",
          "item_id": "1024",
          "source_name": "线路A",
          "url": "https://cdn-a.example.com/1.m3u8",
          "latency_ms": 120,
          "throughput_bps": 4500000
        }
      ]
    }
  ],
  "unavailable": ["线路C"]
}
``

#### 步骤 3：启动聚合播放会话

- **接口**：`POST /api/tvbox/aggregate/play/{version_id}`
- **可选查询参数**：`?source={source_id}`（仅允许单源锁定，不可附加其他 Query 参数）

``bash
curl -b cookies.txt -X POST \
  "http://192.168.1.10:8080/api/tvbox/aggregate/play/v_9f8e7d6c5b4a"
``

**响应示例**：

``json
{
  "url": "/api/tvbox/aggregate/tok_abcdef123456/master.m3u8",
  "type": "hls",
  "sources": 2,
  "active_sources": [
    { "source_id": "src_01", "source_name": "线路A" }
  ],
  "probing": true
}
``

将 `url` 拼上 Base URL 后交给播放器（AVPlayer / ExoPlayer / hls.js / mpv）即可直接播放。

#### 步骤 4：停止并释放聚合会话

离开播放器或切换剧集时调用，立即释放后端拉流与后台探测协程：

- **接口**：`POST /api/tvbox/aggregate/stop/{token}`

``bash
curl -b cookies.txt -X POST \
  "http://192.168.1.10:8080/api/tvbox/aggregate/stop/tok_abcdef123456"
``

## 6. 电视直播（Live TV）与 EPG 节目单

### 6.1 获取合并后的直播频道列表

- **接口**：`GET /api/tvbox/live/merged`
- 返回已完成多源测速优选、归类去重的频道分组及每个频道的候选线路列表（含 `source_id`、`url`、`headers`、测速延迟等）。

### 6.2 创建或加入共享直播会话（PlaybackInfo）

- **接口**：`POST /api/tvbox/live/PlaybackInfo`（支持 CORS `*`）
- 后端会自动复用同一频道的共享转码/切片会话，多端同时观看同一频道只消耗一路上游连接。

**请求体 JSON**：

``json
{
  "source_id": "live_src_01",
  "url": "http://iptv.example.com/cctv1.m3u8",
  "headers": {
    "User-Agent": "okhttp/4.12.0"
  },
  "force_transcode": false,
  "force_audio_transcode": false,
  "allow_hevc": true,
  "allow_av1": false,
  "allow_ac3": false,
  "previous_play_session_id": "",
  "previous_live_stream_id": ""
}
``

> 换台时传入上一次返回的 `previous_play_session_id` 和 `previous_live_stream_id`，服务端会自动原子关闭旧会话，避免连接泄漏。

**成功响应核心字段**：
- `ok`: `true`
- `hls_url`: `/api/tvbox/live/hls/{liveStreamId}/live.m3u8?playSessionId={playSessionId}`
- `direct_ts_url`: 原始 MPEG-TS 直出地址（若上游为裸 TS 流）
- `play_session_id` / `live_stream_id`: 换台或关闭会话时使用
- `stream_mode`: `hls-direct` / `remux` / `transcode` 等当前流模式
- `video_codec` / `audio_codec`: 探测到的音视频编码

### 6.3 关闭直播会话与获取 EPG

- **主动关闭会话**：`POST /api/tvbox/live/close`，请求体 `{"play_session_id": "...", "live_stream_id": "..."}`。
- **查询频道 EPG 节目单**：`GET /api/tvbox/live/epg?channel=CCTV1`。
- **导出 M3U 播放列表**：`GET /api/tvbox/live-export?token={export_token}`（可供 PotPlayer、TiviMate、APT 等外部播放器订阅）。

## 7. 音乐检索、选源播放与歌词

### 7.1 搜索歌曲与榜单

- **搜索**：`GET /api/music/search?q=晴天&source=all&page=1`
- **榜单列表**：`GET /api/music/charts`
- **榜单歌曲**：`GET /api/music/chart?source=qq&id=26`
- **歌词**：`GET /api/music/lyric?source=qq&songmid=0039MnYb0qxYhV`

### 7.2 解析可播放音频流地址

- **接口**：`POST /api/music/url`

**请求体 JSON**：

``json
{
  "track": {
    "id": "qq:0039MnYb0qxYhV",
    "songmid": "0039MnYb0qxYhV",
    "hash": "",
    "copyrightId": "",
    "source": "qq",
    "source_name": "QQ音乐",
    "name": "晴天",
    "singer": "周杰伦",
    "albumName": "叶惠美",
    "albumId": "000MkMni19ClKG",
    "interval": "04:29",
    "duration_sec": 269,
    "img": "https://...",
    "qualities": ["128k", "320k", "flac"]
  },
  "quality": "320k",
  "source_id": ""
}
``

**响应示例**：

``json
{
  "ok": true,
  "cached": false,
  "stream_url": "/api/music/stream?id=...",
  "download_url": "/api/music/stream?id=...&download=1",
  "filename": "周杰伦 - 晴天.mp3",
  "quality": "320k",
  "source_id": "music_src_01",
  "source_name": "默认音源"
}
``

## 8. 观看历史、收藏与外部分享

### 8.1 观看历史（严格按用户隔离）

- **获取历史**：`GET /api/history`（默认排除成人记录；`?scope=all` 包含全部，`?scope=adult` 仅返回成人记录；响应格式 `{"items": [...]}`）。
- **上报/更新播放进度**：`POST /api/history`
  - **请求体限制**：最大 `32KB`，启用 `DisallowUnknownFields()`。
  - **说明**：`最近观看` 严格排除电视直播（IPTV）；上报 `watch_delta`（本次增量观看秒数）会自动累加到独立的用户累计观看时长统计中。

**请求体 JSON（`PlaybackHistoryEntry` 完整字段）**：

``json
{
  "id": "src_01::1024",
  "kind": "tvbox",
  "category": "剧集",
  "source_id": "src_01",
  "source_kind": "vod",
  "source_name": "线路A",
  "season": "",
  "item_id": "1024",
  "episode_id": "ep_01",
  "title": "繁花",
  "episode_title": "第01集",
  "line": "默认线路",
  "poster": "https://...",
  "url": "",
  "current_time": 612.5,
  "duration": 2742.0,
  "watched_seconds": 612.5,
  "watch_delta": 15.0,
  "updated_at": "2026-12-14T12:30:00Z"
}
``

- **删除单条历史**：`DELETE /api/history?id={entry_id}`（不会清除用户累计观看时长）。

### 8.2 收藏夹

- **列表**：`GET /api/favorites`（可选 `?scope=all|adult`，返回 `{"ids": ["src_01::1024", ...]}`）。
- **添加收藏**：`POST /api/favorites`（`DisallowUnknownFields()`），请求体 `{"id": "src_01::1024"}`，返回 `{"id": "src_01::1024", "favorited": true}`。
- **取消收藏**：`DELETE /api/favorites?id=src_01::1024`，返回 `{"id": "src_01::1024", "favorited": false}`。

### 8.3 影片公开分享链接

- **创建分享**：`POST /api/shares`，请求体包含 `source_id`、`item_id`、`title`、`poster`、`expires_in_hours`、`password`（可选）、`aggregate_sources`（可选）。
- **访客校验并读取分享**：`GET /api/shares/public/{token}` 与 `POST /api/shares/public/{token}/verify`（密码校验）。

## 9. 投屏控制（DLNA 与自研 Cast Receiver）

### 9.1 局域网 DLNA 投屏

1. **扫描设备**：`GET /api/dlna/devices`（传 `?refresh=1` 触发主动 SSDP 发现）。
2. **推送播放**：`POST /api/dlna/play`（最大 `16KB`，启用 `DisallowUnknownFields()`）。

``json
{
  "device_id": "uuid:12345678-aaaa-bbbb-cccc-1234567890ab",
  "url": "http://192.168.1.10:8080/api/tvbox/media?u=...",
  "title": "繁花 第01集",
  "content_type": "application/vnd.apple.mpegurl",
  "artist": "",
  "artwork": "http://192.168.1.10:8080/api/image?url=..."
}
``

3. **播控操作**：`POST /api/dlna/control`（暂停、继续、Seek、停止、调节音量）。

### 9.2 MediaGo Cast Receiver（跨设备投屏接收端）

- **推送媒体到接收端**：`POST /api/cast/push`（支持登录态 Cookie 或 `CAST_PUSH_TOKEN`）：

``json
{
  "url": "https://cdn.example.com/video.m3u8",
  "title": "演示视频",
  "source": "ios-client",
  "token": "optional_cast_push_token",
  "headers": {
    "Referer": "https://example.com/"
  }
}
``

- **遥控接收端**：`POST /api/cast/control`

``json
{
  "action": "seek",
  "position_sec": 120.5,
  "volume": 80,
  "muted": false
}
``

- **接收端上报播放状态**：`POST /api/cast/report`

``json
{
  "seq": 42,
  "transport_state": "PLAYING",
  "position_sec": 125.0,
  "duration_sec": 2700.0,
  "volume": 80,
  "muted": false
}
``

- **订阅实时投屏指令流**：`GET /api/cast/stream`（SSE）。

## 10. AI 管家（Concierge）与语音合成

- **检测服务状态**：`GET /api/concierge/status`
- **发起多轮对话**：`POST /api/concierge/chat`（最大 `64KB`；支持可选 `client_time`、`tz_offset_min` 透传客户端本地时间与时区；推荐/闲聊意图自动拦截误触发的 `action:search`，按品类严格过滤卡片并额外返回 `search_suggestions: string[]` 供前端渲染「去搜《片名》」快捷胶囊）

**请求体 JSON**：

``json
{
  "message": "帮我推荐几部高分悬疑剧",
  "persona_name": "小媒",
  "persona_prompt": "",
  "current_hero_title": "繁花",
  "current_theme": "dark",
  "history": [
    { "role": "user", "content": "你好" },
    { "role": "assistant", "content": "你好！今天想看点什么？" }
  ]
}
``

**响应 JSON**：

``json
{
  "reply": "为你挑选了 3 部高分悬疑剧，可以直接点击卡片播放：",
  "pose": "happy",
  "emotion": "excited",
  "cards": [
    {
      "title": "漫长的季节",
      "poster": "https://...",
      "rating": "9.4",
      "douban_id": "35588177",
      "source_id": "src_01",
      "item_id": "2048",
      "reason": "豆瓣 9.4 分国产悬疑口碑神作"
    }
  ],
  "action": {
    "type": "search",
    "value": "漫长的季节"
  },
  "used_llm": true
}
``

- **文本转语音（TTS）**：`POST /api/concierge/tts`

``json
{
  "text": "为你找到这部高分悬疑剧",
  "voice": "zh-CN-XiaoxiaoNeural",
  "speed": 1.0,
  "pitch": 1.0
}
``

- **读取 / 保存外部 AI 与语音引擎配置（管理员）**：`GET / POST /api/concierge/config`
  - 返回 `llm`（含按厂商独立分桶存储的脱敏指纹 `api_key_masked` 与 `provider_keys: Record<provider, maskedKey>`，切换厂商不串用且绝不回传明文）、`tts` 当前生效配置、`presets` 预设列表与 `openai_oauth` 账号授权状态；自动按厂商协议路由：
    - `openai_codex`：OpenAI ChatGPT / Codex OAuth 账号授权协议（`POST https://chatgpt.com/backend-api/codex/responses`，使用 OAuth Access Token + `ChatGPT-Account-Id` + SSE 流式解析，免 OpenAI Platform API Key，默认模型 `gpt-6.1-sol`）。
    - `gemini_interactions`：Google Gemini Interactions API（`POST /v1beta/interactions`，`x-goog-api-key` 鉴权，默认模型 `gemini-4-hydrogen`）。
    - `openai_responses`：OpenAI Responses API（`POST /v1/responses`，默认模型 `gpt-6-luna`）。
    - `openai_chat`：OpenAI Chat Completions 兼容接口（智谱、魔搭、硅基流动、Groq、OpenRouter、Ollama、DeepSeek、阿里云百炼及自定义接口；自动适配 `gpt-5*`/`gpt-6*`/`o1*`/`o3*`/`o4*` 的 `max_completion_tokens` 以及 DeepSeek 的 `thinking: {"type":"disabled"}`）。
- **测试 LLM 连通性（管理员）**：`POST /api/concierge/test-llm`（返回 `ok`、`latency_ms`、`model`、`protocol`、`reply`）。
- **拉取在线模型列表（管理员）**：`POST /api/concierge/models`（自动兼容 OpenAI `/models`、Codex `/models` 的 `models[].slug` 与 Gemini `/v1beta/models` 并去除 `models/` 前缀）。
- **OpenAI ChatGPT / Codex OAuth 账号授权（管理员）**：
  - `GET /api/concierge/openai-oauth/status`：查询当前 OAuth 授权状态（`connected`、`email`、`plan_type`、`account_id_masked`、`expires_at`、`expired`）。
  - `POST /api/concierge/openai-oauth/start`：启动 OAuth 授权会话，支持 `{"mode":"device"}`（默认，返回 `session_id`、`user_code`、`verification_url`、`interval`）与 `{"mode":"pkce"}`（返回 `session_id`、`auth_url`、`redirect_uri`）。
  - `POST /api/concierge/openai-oauth/poll`：轮询设备码授权状态（请求体 `{"session_id":"..."}`，返回 `status: "pending" | "connected" | "expired"`）。
  - `POST /api/concierge/openai-oauth/complete`：提交 PKCE 回调链接完成授权（请求体 `{"session_id":"...","callback_url":"http://localhost:1455/auth/callback?code=...&state=..."}`）。
  - `POST /api/concierge/openai-oauth/logout`：退出授权并从本地 SQLite 删除持久化令牌（以上 OAuth 接口均支持可选 `slot` 参数绑定到接力池指定通道，实现多 ChatGPT 账号接力）。
- **多模型 / 多账号 AI 接力池（管理员）**：
  - `GET /api/concierge/relay` / `POST /api/concierge/relay`：读取或保存接力池配置（`enabled`、`strategy: "priority" | "round_robin"`、`channels` 优先级列表及每通道实时状态、剩余额度百分比/次数、恢复倒计时与今日调用数）。
  - `POST /api/concierge/relay/test`：测试单条接力通道连通性并即时捕获 L1 响应头配额快照（Codex 5h/7d 窗口、`x-ratelimit-*`）。
  - `POST /api/concierge/relay/probe`：刷新所有已启用通道的额度与冷却状态（OpenRouter 主动查 `/api/v1/key`、Codex 检查 OAuth 状态、自动恢复已过冷却期的通道）。
  - `POST /api/concierge/relay/reset`：手动重置指定 `channel_id`（或全部通道）的冷却/错误状态。
- **测试外部 TTS 合成（管理员）**：`POST /api/concierge/test-tts`（支持阿里云百炼 `qwen-audio-3.1-tts-flash`、百度语音与 OpenAI 兼容 `/v1/audio/speech`）。

## 11. 管理员系统、数据源治理与实时事件流

> 以下接口均要求管理员身份（`role === "admin"`）。

### 11.1 数据源治理统一动作接口

- **获取治理状态与统计**：`GET /api/tvbox/governance`
  - 分页查询模式：`GET /api/tvbox/governance?paged=1&status=all|healthy|slow|degraded|dead|adult&q=<关键词>&page=1&limit=100`
  - 返回 `total`、`counts`（含 `all`、`healthy`、`slow`、`degraded`、`dead`、`adult`）及 `items`（每项包含 `source_id`、`subscription_id`、`source_name`、`normalized_api`、`status`、`latency_ms`、`fail_streak`、`reason`、`adult_flagged`、`adult_override`、`whitelisted`、`blacklisted`）。
- **执行治理操作**：`POST /api/tvbox/governance`，通过请求体中的 `action` 字段分发，支持全部 17 种动作：

| `action` 值 | 说明 |
| :--- | :--- |
| `ingest_urls` | 批量导入订阅 URL / 多仓地址 |
| `full_govern` | 触发全流程一键治理（多仓解构 → 静态去重 → 测活 → 镜像去重 → 直播优选） |
| `run_stage` | 单独运行指定治理阶段 |
| `check_connectivity` | 批量检测点播源连通性 |
| `dedup` | 执行多级去重（L1 同址、L2 同指纹、L3 直播、L4 衰减停用与同库镜像） |
| `isolate_adult` | 执行成人源深度识别与隔离 |
| `set_adult` | 手动标记/取消标记指定源的成人属性（持久化 `adult_override` 为 `adult`/`normal`，优先级高于自动元数据识别） |
| `optimize_live` | 直播源测速、多线路优选与频道分类入库 |
| `restore_auto_disabled` | 批量恢复被自动停用的数据源 |
| `cancel_task` | 中止当前运行中的治理任务 |
| `save_schedule` | 保存定时治理计划 |
| `run_schedule_now` | 立即执行一次定时治理计划 |
| `add_parser` | 添加自定义解析器 |
| `create_export_token` | 生成直播 M3U 导出令牌 |
| `toggle_export_token` | 启用或停用指定导出令牌 |
| `delete_export_token` | 删除指定导出令牌 |
| `prune_expired_tokens` | 清理已过期的导出令牌 |

### 11.2 全局实时事件总线（SSE）与诊断日志

- **订阅全局 SSE 事件**：`GET /api/events`（推送数据源治理进度、告警更新、配置变更等事件）。
- **查看实时日志**：`GET /api/debug/logs?module=all&level=INFO&limit=200`
- **导出完整日志压缩包**：`GET /api/debug/logs/export`（返回 ZIP 归档文件）。
- **系统缓存查询、策略与清理**：`GET /api/cache`（返回各模块占用与配额）、`POST /api/cache`（保存策略 / `prune_all` / `prune_kind`）、`DELETE /api/cache?kind=<kind>`（支持 `tvbox`、`aggregate`、`spider_state`、`covers`、`music`、`audiobook`、`clouddrive`、`douban`、`upcoming`、`edge_tts`、`live2d`、`playback`、`epg`、`mikan`、`flaresolverr`、`access_logs`、`logs`、`all`）。
- **许可证状态与激活**：`GET /api/license/status`、`POST /api/license/activate`。

## 12. 附录：全量 HTTP API 路由速查索引

以下按业务域列出 MediaGo v2.28.2 注册的全部主要路由（共 185 条，均以 `/api/` 开头）：

| 业务模块 | 核心路由族 |
| :--- | :--- |
| 健康与版本 | `GET /api/health`, `GET /api/version`, `GET /api/events` |
| 认证与安全 | `GET/POST /api/access/login`, `POST /api/access/logout`, `GET/POST/PUT/DELETE /api/access/lock`, `/api/users/*`, `/api/license/*` |
| 搜索与榜单 | `GET /api/search`, `/api/douban`, `/api/douban/detail`, `/api/douban/person`, `/api/tmdb/*`, `/api/lists/*`, `GET /api/image` |
| TVBox 点播 | `/api/tvbox/sources`, `/api/tvbox/catalog`, `/api/tvbox/detail`, `/api/tvbox/player`, `/api/tvbox/media/*`, `/api/tvbox/subscriptions/*`, `/api/tvbox/spiders/*` |
| 多源聚合播放 | `GET /api/tvbox/aggregate/match`, `POST /api/tvbox/aggregate/match/refresh-followed`, `POST /api/tvbox/aggregate/versions`, `POST /api/tvbox/aggregate/play/{id}`, `POST /api/tvbox/aggregate/stop/{token}`, `/api/tvbox/aggregate/{token}/*` |
| 电视直播 | `/api/tvbox/live/merged`, `POST /api/tvbox/live/PlaybackInfo`, `POST /api/tvbox/live/close`, `/api/tvbox/live/hls/*`, `/api/tvbox/live/epg`, `/api/tvbox/live-export` |
| 数据源治理 | `GET/POST /api/tvbox/governance`, `/api/tvbox/governance/alerts`, `/api/tvbox/governance/health` |
| 音乐与有声书 | `/api/music/*`（16 条）, `/api/audiobook/*`（10 条） |
| 网盘与私有媒体库 | `/api/clouddrive/*`（5 条，含 `/api/clouddrive/drivers`）, `/api/mediaserver/*`（11 条） |
| 个人中心 | `/api/history`, `/api/favorites`, `/api/user/state`, `/api/preferences`, `/api/upcoming-watchlist`, `/api/shares/*` |
| 投屏与遥控 | `/api/dlna/devices`, `POST /api/dlna/play`, `POST /api/dlna/control`, `/api/cast/push`, `/api/cast/control`, `/api/cast/report`, `/api/cast/stream` |
| AI 管家与 MCP | `/api/concierge/status`, `POST /api/concierge/chat`, `POST /api/concierge/tts`, `GET/POST/OPTIONS /api/mcp` |
| 系统运维与分析 | `/api/settings`, `/api/analytics/*`, `/api/cache/clear`, `/api/storage/overview`, `/api/debug/logs`, `/api/debug/logs/export`, `/api/system/ops/*` |

### 私有媒体库独立浏览、播放协商与安全代理（v2.26.15+）

> 权限说明：私有媒体库页面（`/private-media`）及浏览/播放/代理接口（`/api/mediaserver/home|items|item|playback|progress|image/*|stream/*|hls/*|subtitle/*`）受 `private_media` 用户模块权限控制，可在「设置 → 用户与安全」中按用户独立勾选；播放进度仅同步回 Emby/Jellyfin 服务端，不写入 MediaGo 本地 `/api/history`。

- `GET /api/mediaserver/home?id={instId}`：获取私有媒体库首页聚合数据（`views` 分类库、`resume` 继续观看、`next_up` 下一集、`latest` 各库最新入库），所有图片 URL 均走 MediaGo 安全代理。
- `GET /api/mediaserver/items?id={instId}&parent_id=...&search=...&genre=...&year=...&sort=...&filter=...&page=1&limit=36`：分页浏览、筛选与排序私有媒体库片单（支持 `unplayed` / `played` / `4k` / `favorites` 及 `date` / `rating` / `premiere` / `name` / `random` 排序）。
- `GET /api/mediaserver/item?id={instId}&item_id={itemId}`：获取影片/剧集完整详情（含分辨率/HDR/音频徽章、多版本 `media_sources`、所有视频/音频/字幕轨道清单、章节 `chapters`、演职员、季/集列表）。
- `POST /api/mediaserver/playback`：根据浏览器编解码能力与用户选择的版本、音轨、声道数（2.0/5.1）、字幕（VTT/ASS/PGS 烧录）与码率上限，自动协商 `direct`（原画直连）/ `remux`（无损封装转流）/ `transcode`（服务端转码）并返回安全代理流地址。
- `POST /api/mediaserver/progress`：回传播放进度（`start` / `progress` / `stop`）或切换已看状态（`played` / `unplayed`）至 Emby / Jellyfin。
- `GET /api/mediaserver/image/{instId}/{itemId}`、`GET /api/mediaserver/stream/{instId}/{itemId}`、`GET /api/mediaserver/hls/{instId}/{itemId}/{path}`、`GET /api/mediaserver/subtitle/{instId}/{itemId}/{sourceId}/{index}.{ext}`：服务端鉴权转发媒体图片、Range 原画流、HLS 播放列表/分片及 VTT/ASS 字幕，前端零 API Key 暴露且兼容 HTTPS/外网访问。


---

## 路由器直连域名规则订阅（免登录）

- **`GET /direct-list.txt`**（别名：`GET /api/proxy/direct-list.txt`，同时支持 `HEAD`）
  - **用途**：以与 `Loyalsoldier/v2ray-rules-dat` (`direct-list.txt` / `proxy-list.txt`) 一致的纯文本格式输出已收集的直连根域名列表（`text/plain; charset=utf-8`，按字典序去重排序，每行一个根域名，自动剔除 GitHub / Cloudflare 等海外基础设施域名），可供 OpenClash、Clash/Mihomo、V2Ray/Xray、Surge、SmartDNS、MosDNS 直接作为远端规则链接订阅。


### v2.26.47 网盘独立页面与直连播放扩展
- **`GET /api/tvbox/sources`**：每个数据源对象包含 `is_clouddrive`、`is_audiobook`、`is_magnet`、`has_adult_categories`（`true` 表示纯成人源或含成人子分类的混合源）与 `style`（站点封面样式 `{"type":"rect","ratio":1.33}`）。解析层通过统一源画像遵循 `hide`/`indexs`/`changeable` 过滤占位源，并对混合源执行分类级切片而非整源隐藏。
- **`GET /api/tvbox/catalog`**：新增可选 `filters` 查询参数（JSON 对象字符串，如 `{"area":"大陆","year":"2025"}`），自动透传至 Type 3 Spider、Type 4（Base64 `ext`）及 MacCMS Type 0/1；响应新增顶层 `filters` 二级筛选菜单，片单项新增 `year`、`area`、`lang`、`actor`、`director`、`score`、`douban_id` 元数据字段。
- **`GET /api/tvbox/aggregate-match`**：新增可选 `year` 参数用于同名剧集年份容差防错配（差值 > 1 年自动剔除），并对 Type 0/1/3/4 全协议按物理上游指纹去重。
- **`POST /api/tvbox/push-magnet`**（需认证）：接收 `{ "magnet": "magnet:?xt=...", "title": "片名" }`，复用已配置的 qBittorrent（标签 `MediaGo`）或 Transmission 下载器推送磁力/种子任务；`GET /api/tvbox/player` 解析到 `magnet:`/`ed2k://`/`thunder://`/`.torrent` 链接时直接透传 `{ "url": "...", "type": "magnet", "is_magnet": true }`。
- **`GET /api/tvbox/player`**：非 HLS 的网盘/直连流响应新增：
  - `remux_url`：服务端轻量音频重封装地址（`/api/tvbox/media?...&remux=mp4`，视频流 `-c:v copy` 无损直通，仅将 TrueHD/DTS/AC3 等浏览器不兼容音轨转为 AAC 立体声）。
  - `qualities`：当 Spider/CatVodNode 返回多清晰度数组（`url`/`urls`）时，返回 `[{ "label": "原画 4K", "url": "...", "type": "mp4", "remux_url": "..." }]` 供播放器内一键切换。
- **`GET /api/tvbox/media`**：新增查询参数 `remux=mp4` 与可选 `ss=<秒数>`，开启按需 FFmpeg 音频兼容重封装流式输出（fMP4）。
- **`POST /api/clouddrive/resolve`（Mode B）**：针对非 HLS 的网盘分享直链，响应同步附带 `remux_url` 字段。

---

## 有声书模块（`/api/audiobook/*`）

所有有声书接口与听书源日志均独立归档至 `audiobook.log`，且所有有声书来源均单源直连播放、不执行多源聚合。

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/api/audiobook/status` | 获取本地有声书目录、本地/播客/在线源数量、书架数及当前用户最近收听列表 |
| `GET` | `/api/audiobook/local` | 获取本地有声书目录扫描结果（`?refresh=1` 强制重扫，自动识别 M4B 内嵌章节与封面） |
| `GET` | `/api/audiobook/local/cover?id=...` | 读取本地有声书封面图 |
| `GET` | `/api/audiobook/local/stream?id=...&chapter=...` | 流式播放本地音频章节（支持 HTTP Range 拖拽） |
| `GET` | `/api/audiobook/rss` | 获取播客 RSS 订阅列表（`?refresh_id=...` 刷新指定播客） |
| `POST` | `/api/audiobook/rss` | 添加并解析标准 Podcast RSS / Atom XML 订阅（`{"url","title"}`） |
| `DELETE` | `/api/audiobook/rss?id=...` | 删除指定播客 RSS 订阅 |
| `GET` | `/api/audiobook/stream?url=...` | 有声书/播客音频流代理（支持 Range、Referer 与受信任本地守护进程回环端口） |
| `POST` | `/api/audiobook/from-clouddrive` | 解析网盘分享链接中的音频文件并作为有声书入架（`{"url","passcode","title","save_to_shelf"}`） |
| `GET/POST/DELETE` | `/api/audiobook/shelf` | 当前用户有声书架查询、收藏与移除 |
| `GET/POST` | `/api/audiobook/progress` | 当前用户每本书的章节级+秒级断点进度、倍速与片头/片尾跳过配置 |
| `POST` | `/api/audiobook/cache/clear` | 清理本地扫描缓存 |

---

## 附录：v2.28.30 数据源标记与混合源治理接口补充

- **`POST /api/tvbox/governance`（`action: "set_source_marks"`）**：手动标记数据源分级与指定成人分类。
  - 请求体：`{ "action": "set_source_marks", "source_id": "<id>", "subscription_id": "<sub_id>", "adult_override": "" | "normal" | "mixed" | "adult", "adult_categories": ["伦理片", "..."] }`
- **`GET /api/tvbox/source-info?source=<id>`**：新增返回 `adult_override`、`has_adult_categories`、`adult_categories` 与完整未过滤 `categories` 数组，供标记弹窗展示完整分类。
- **`GET /api/tvbox/governance?paged=1&status=mixed`**：支持 `status=mixed` 筛选混合源；`counts` 新增 `mixed` 计数；行对象新增 `has_adult_categories`、`adult_categories`、`is_magnet`、`is_placeholder`。

## 离线预缓存与系统运维接口（v2.29.0 新增）

- `GET /api/offline/tasks?status=`：获取服务端离线预缓存任务队列及磁盘配额统计（含 `source_name`、`active_source_count`、`speed_bps` 实时来源与下载速度、`quality`、`quality_degraded`、`quality_note` 固定分辨率降级标记与 `total_bytes` / `max_bytes` / `ready_count` / `active_count`）。
- `POST /api/offline/tasks`：创建或入队离线预缓存任务（支持 HLS 去广告解密固化、MP4 Range 分块断点续传，以及携带 `aggregate_spec` 启用多源聚合并发分片缓存）。
- `POST /api/offline/tasks/{id}/pause` | `resume` | `pin`：暂停、继续或切换固定保护状态（`pinned=true` 免受 LRU 自动淘汰）。
- `DELETE /api/offline/tasks/{id}`：取消任务并清理本地离线缓存目录。
- `GET /api/offline/tasks/{id}/download`：将已缓存完成的任务无损封装导出为单个标准 `.mp4` 文件下载到客户端本地（HLS 自动调用内置 FFmpeg `-c copy` 无损封装并缓存复用，支持 Range 断点续传与 RFC 5987 中文文件名）。
- `GET /api/offline/lookup?source_id=&item_id=&episode_id=&vod_key=`：查询指定剧集的离线缓存状态。
- `GET /api/offline/play/{id}/playlist.m3u8` | `seg/{name}` | `media.mp4`：本地离线流播放入口（支持 Range 拖拽，返回 `X-Offline-Cache: HIT`）。
- `GET /api/system/doctor`（管理员）：运行全站健康与依赖自检报告（SQLite WAL 完整性、磁盘剩余空间、FFmpeg/Python/Java/Chromium、DLNA 网络、离线缓存配额）。
- `GET /api/system/backup`（管理员）：执行 WAL checkpoint 后导出包含 `mediago.db`、核心配置及 `manifest.json`（SHA256）的全站备份 ZIP。
- `POST /api/system/backup/verify`（管理员）：上传备份 ZIP 校验 `manifest.json`、SHA256 与 SQLite 魔数头。
- `POST /api/system/restore`（管理员）：校验通过后原子替换恢复全站核心数据（恢复前自动保存 `.pre-restore.bak`）。
- `POST /api/offline/tasks/batch`：选集/整季批量加入服务端离线预缓存队列（支持直链直入、后台自动解析 T3/T4 分集，以及可选 `aggregate_sources` + `version_anchor` + `episode_line` 参数按选定版本执行多源并发分片缓存）。
- `GET / POST / DELETE /api/user/media-detail-binding`：查询、保存或清除影片详情页持久化绑定（支持 `preferred_source_*` 固定播放源、`preferred_version` 固定聚合版本锚点与 `scope=source|meta|version` 分项解绑）。
- `POST /api/system/doctor/alert-test`（管理员）：立即执行 Doctor 巡检并将报告强制推送至已配置的企微 / 飞书 Webhook。
- `GET /api/system/tasks`（管理员）：查询统一后台任务管理器中的运行中与历史任务快照（支持 `?kind=&active=1`）。
- `POST /api/system/tasks/cancel`（管理员）：按任务 ID 取消正在执行的受管后台任务（`{"id":"..."}`）。
- `GET /api/clouddrive/drivers`：返回已注册的网盘 Driver 元数据列表（ID、名称、域名、能力与配置状态）。
- `GET /api/providers`：返回统一媒体提供者注册表清单（支持 `?enabled=1` 仅列出当前已启用扩展对应的提供者，含 `kinds` 与 `capabilities`）。

### 视频广告水印源级治理（v2.29.2）

- `POST /api/tvbox/watermark/mark`：人工设置或修改数据源水印三态覆盖（`override`: `""` 自动探测 / `"watermark"` 确认含水印 / `"clean"` 无水印白名单）。
  - 请求体：`{"subscription_id": "sub_1", "source_id": "src_1", "override": "watermark", "reason": "播放页手动标记"}`
- `POST /api/tvbox/watermark/probe`：对指定数据源执行即时规则匹配或 FFmpeg 4 帧静态边缘水印探测，命中时生成红框证据缩略图并更新源状态。
  - 请求体：`{"subscription_id": "sub_1", "source_id": "src_1", "stream_url": ""}`（`stream_url` 留空时自动抓取该源样例流）
- `POST /api/tvbox/watermark/reset-auto`：批量清除所有自动规则/抽帧产生的水印标记（保留人工确认与无水印白名单），返回 `cleared_count`。
- `GET /api/tvbox/watermark/evidence/{source_id}`：返回对应数据源的红框标注 JPEG 抽帧证据图。
- 系统配置新增：`WATERMARK_RULE_KEYWORDS`（逗号分隔的水印源关键词扩展，默认内置保守规则库）。
