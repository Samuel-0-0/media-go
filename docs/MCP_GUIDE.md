# MediaGo MCP 接口接入与 AI 工具使用指南

> 适用版本：**MediaGo v2.49.2**
> 协议标准：**Model Context Protocol (MCP) over Streamable HTTP (JSON-RPC 2.0)**，协议版本 `2024-11-05`
> 文档定位：供 AI Agent、大模型客户端（Claude Desktop / Cursor / Cherry Studio / Dify / 自定义 Agent）与开发者快速接入、鉴权并精准调用 MediaGo 全部 **52 个 MCP 工具**。

## 1. 服务端启用与安全鉴权

MediaGo 内置原生 MCP HTTP 服务端，无需额外启动 Sidecar 进程。

### 1.1 环境变量配置

在 Docker Compose 或宿主机环境变量中配置以下参数：

| 环境变量（兼容别名） | 默认值 | 说明 |
| :--- | :--- | :--- |
| `MCP_ENABLED`（或 `MEDIAGO_MCP_ENABLED`） | `0`（关闭） | 设为 `1` 或 `true` 启用 `/api/mcp` 接口；未启用时所有请求返回 `403 Forbidden` |
| `MCP_TOKEN`（或 `MEDIAGO_MCP_TOKEN`） | 空 | 鉴权令牌；配置后所有请求必须携带匹配令牌，缺失或不匹配返回 `401 Unauthorized` |
| `MCP_ALLOW_WRITE`（或 `MEDIAGO_MCP_ALLOW_WRITE`） | `0`（只读） | 设为 `1` 或 `true` 后才允许调用受写保护的管理/变更工具（11 个核心写工具） |

### 1.2 端点与请求头规范

- **Endpoint**：`http://<host>:<port>/api/mcp`
- **支持方法**：`POST`（JSON-RPC 调用）、`GET`（返回服务元信息/探活）、`OPTIONS`（CORS 预检，`Access-Control-Allow-Origin: *`）
- **最大请求体**：`256 KB`（`262144` 字节）
- **鉴权请求头**（二选一）：
  - `Authorization: Bearer <your_mcp_token>`
  - `X-MCP-Token: <your_mcp_token>`
- **Content-Type**：`application/json`

## 2. JSON-RPC 2.0 协议交互格式详解

### 2.1 初始化握手（`initialize`）

AI 客户端建立连接后应先发送 `initialize`：

**请求**：

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2024-11-05",
    "capabilities": {},
    "clientInfo": {
      "name": "my-ai-client",
      "version": "1.0.0"
    }
  }
}
```

**响应（`200 OK`）**：

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2024-11-05",
    "capabilities": {
      "tools": {
        "listChanged": false
      }
    },
    "serverInfo": {
      "name": "mediago",
      "version": "2.26.15"
    }
  }
}
```

随后客户端可发送初始化完成通知（无 `id`，服务端返回 `202 Accepted`）：

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

> 同样支持 `notifications/cancelled`（返回 `202 Accepted`）与心跳检测 `{"jsonrpc":"2.0","id":2,"method":"ping"}`（返回 `{"jsonrpc":"2.0","id":2,"result":{}}`）。

### 2.2 拉取工具列表（`tools/list`）

**请求**：

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

**响应（节选）**：

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "mediago_search_media",
        "description": "在全站聚合搜索影视剧集与电视直播频道。",
        "inputSchema": {
          "type": "object",
          "properties": {
            "query": { "type": "string", "description": "搜索关键词（片名、演员或频道名）" },
            "include_live": { "type": "boolean" },
            "include_adult": { "type": "boolean" },
            "limit": { "type": "integer" }
          },
          "required": ["query"]
        }
      }
    ]
  }
}
```

### 2.3 调用工具（`tools/call`）

**请求**：

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "mediago_search_media",
    "arguments": {
      "query": "繁花",
      "include_live": false,
      "limit": 20
    }
  }
}
```

**成功响应格式**：
MediaGo 将工具返回的结构化数据序列化为格式化 JSON 字符串，封装在 `result.content[0].text` 中：

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\n  \"query\": \"繁花\",\n  \"total\": 12,\n  \"items\": [...]\n}"
      }
    ]
  }
}
```

**业务/执行错误响应格式（`isError: true`）**：
当参数校验未通过、未开启 `MCP_ALLOW_WRITE=1` 或下游执行失败时，HTTP 状态仍为 `200 OK`，但 `result.isError` 为 `true`：

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "isError": true,
    "content": [
      {
        "type": "text",
        "text": "MCP 写操作未启用，请设置 MCP_ALLOW_WRITE=1"
      }
    ]
  }
}
```

**JSON-RPC 协议层错误码**：

| 错误码 | 含义 | 常见原因 |
| :--- | :--- | :--- |
| `-32700` | Parse error | 请求体不是合法 JSON |
| `-32601` | Method not found | 调用了不支持的 RPC `method` |
| `-32602` | Invalid params | `tools/call` 缺少 `name` 或调用了未注册的工具名 |

## 3. 主流 AI 客户端接入配置示例

### 3.1 Cursor / Windsurf / Cherry Studio（Streamable HTTP）

```json
{
  "mcpServers": {
    "mediago": {
      "url": "http://192.168.1.10:8080/api/mcp",
      "headers": {
        "Authorization": "Bearer your_mcp_token"
      }
    }
  }
}
```

### 3.2 Claude Desktop（通过 `mcp-remote` 桥接）

```json
{
  "mcpServers": {
    "mediago": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "http://192.168.1.10:8080/api/mcp",
        "--header",
        "Authorization: Bearer your_mcp_token"
      ]
    }
  }
}
```

### 3.3 快速 `curl` 连通性验证脚本

```bash
curl -s -X POST http://192.168.1.10:8080/api/mcp \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your_mcp_token" \
  -d '{
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {
      "name": "mediago_runtime_status",
      "arguments": {}
    }
  }'
```

## 4. 全量 44 个 MCP 工具详解

> **权限标记说明**：
> - `只读`：仅需 `MCP_ENABLED=1`。
> - `写(受控)`：受 `MCP_ALLOW_WRITE=1` 强校验保护（共 11 个工具）。
> - `写(业务)`：业务级状态变更工具，当前版本（v2.26.15）不强制校验 `MCP_ALLOW_WRITE`，部署时请妥善保管 `MCP_TOKEN`（共 5 个工具：`mediago_set_media_preference`、`mediago_reset_user_data`、`mediago_upcoming_watchlist` 的 `add`/`remove`、`mediago_analytics_train`、`mediago_governance_alerts` 的 `mark_read`）。

### 4.1 核心诊断、日志、配置与版本运维（12 个）

| 工具名 | 权限 | 输入参数（`*` 为必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_runtime_status` | 只读 | 无 | 获取运行时状态：版本、内存/Goroutine、UI 模式、兼容模式及源治理概要 |
| `mediago_query_logs` | 只读 | `module`（如 `tvbox`/`live`/`system`/`av`/`music`）, `keyword`, `limit`（默认 80，上限 300） | 按模块与关键词检索最新服务端日志 |
| `mediago_settings_snapshot` | 只读 | 无 | 获取当前非敏感运行时配置快照（自动脱敏所有密钥字段） |
| `mediago_update_setting` | 写(受控) | `key*`（如 `HTTP_PORT`、`AGGREGATE_AUTO_SWITCH_1080P`）, `value*` | 修改单个非敏感系统运行时配置，必要时触发平滑重启 |
| `mediago_list_api_routes` | 只读 | 无 | 列出 MediaGo 后端核心 `/api/*` 路由及用途 |
| `mediago_version_check` | 只读 | `force`（bool，默认 `false`） | 检测当前版本、远端最新版本、容器底座版本及热更新可行性 |
| `mediago_storage_overview` | 只读 | 无 | 获取全站存储与缓存总览（数据目录体积、文件数、SQLite 缓存命中率及分类策略） |
| `mediago_cache_prune` | 写(受控) | `kind`（`policy`/`catalog`/`covers`/`music`/`epg`/`anime`/`aggregate`/`play`，默认 `policy`）, `key`（可选子键） | 按策略裁剪全站缓存或定向清理某类缓存 |
| `mediago_optimize_sqlite` | 写(受控) | 无 | 执行 SQLite 数据库 `VACUUM` 整理与索引压缩以释放磁盘空间 |
| `mediago_list_access_devices` | 只读 | `date`（`YYYY-MM-DD`）, `q`（IP/系统/浏览器/GPU）, `limit`（默认 20，上限 100） | 查询最近访问设备与浏览器硬件能力监控记录 |
| `mediago_license_status` | 只读 | 无 | 查询当前授权许可证等级（Basic/Advanced/VIP）与已解锁功能模块 |
| `mediago_license_heartbeat` | 写(受控) | 无 | 立即向授权服务器同步一次许可证心跳 |

### 4.2 数据源治理、订阅与告警（5 个）

| 工具名 | 权限 | 输入参数（`*` 为必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_governance_inspect` | 只读 | `status`（`all`/`healthy`/`slow`/`degraded`/`dead`）, `q`（名称/API/错误）, `page`（从 1 开始）, `limit`（默认 30，上限 100） | 查询数据源治理汇总统计或分页检索源诊断详情 |
| `mediago_trigger_source_retest` | 写(受控) | `source_id*` | 触发单个数据源实时连通性重测 |
| `mediago_trigger_governance_action` | 写(受控) | `action*`（`connectivity`/`dedup`/`live_optimize`/`isolate_adult`/`restore_disabled`/`parser_health`）, `sub_id`（可选限定单仓）, `auto_disable`（bool，默认 `true`） | 执行数据源治理任务（测活、多级去重、直播优选、隔离成人源等） |
| `mediago_list_subscriptions` | 只读 | 无 | 列出所有已导入的 TVBox 订阅仓、自建源数量及各订阅源启用/禁用统计 |
| `mediago_import_subscriptions` | 写(受控) | `urls*`（每行一个 URL）, `name`, `auto_check`（默认 `true`）, `auto_dedup`（默认 `true`）, `auto_optimize_live`（默认 `false`） | 批量导入 TVBox 多仓/单仓/直播订阅 URL 并自动解构去重测活 |
| `mediago_governance_alerts` | 写(业务) | `action`（`list`/`mark_read`，默认 `list`）, `alert_id`（留空则全部标已读） | 查看数据源治理告警列表，或标记告警为已读 |

> 注：本组共 **6** 个工具（包含 `mediago_governance_alerts`）。

### 4.3 搜索、影人、推荐与即将上线片单（9 个）

| 工具名 | 权限 | 输入参数（`*` 为必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_search_media` | 只读 | `query*`, `include_live`（bool，默认 `true`）, `include_adult`（bool，默认 `false`）, `limit`（默认 30，上限 100） | 在全站聚合搜索影视剧集与电视直播频道 |
| `mediago_person_detail` | 只读 | `name*`（导演/演员姓名）, `role`（`director`/`actor`）, `tmdb_id`（int）, `force`（bool） | 查询导演或演员简介、头像、执导与参演代表作（TMDB + 豆瓣混合缓存） |
| `mediago_get_recommendations` | 只读 | `user_id`（留空默认）, `limit`（默认 16，最大 60）, `refresh`（bool） | 获取多路融合个性化推荐片单（含 RRF 召回、影人偏好、MMR 重排与推荐理由） |
| `mediago_list_media_preferences` | 只读 | `user_id`（默认 `admin`） | 列出指定用户显式标记为喜欢/讨厌的影视作品列表 |
| `mediago_set_media_preference` | 写(业务) | `title*`, `action*`（`like`/`dislike`/`delete`）, `user_id`, `category`, `douban_id`, `year` | 设置或移除对某部影视作品的显式喜好并刷新推荐缓存 |
| `mediago_list_person_preferences` | 只读 | `user_id` | 列出当前用户显式收藏的喜爱影人与不感兴趣影人列表 |
| `mediago_set_person_preference` | 写(受控) | `action*`（`like`/`dislike`/`delete`）, `name*`, `role`（`director`/`actor`/`both`）, `tmdb_id`, `douban_id`, `avatar`, `user_id` | 设置或移除对某位导演/演员的显式喜好并即时刷新个性化推荐 |
| `mediago_upcoming_catalog` | 只读 | `refresh`（bool，默认 `false`）, `limit`（默认 40） | 获取即将上线影视目录列表 |
| `mediago_upcoming_watchlist` | 写(业务) | `user_id`, `action`（`list`/`add`/`remove`，默认 `list`）, `title`, `id` | 查看、添加或移除指定用户的即将上线追更片单 |

### 4.4 用户数据、观影统计、追番与分享（8 个）

| 工具名 | 权限 | 输入参数（`*` 为必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_list_users` | 只读 | 无 | 列出多用户账号列表（自动脱敏密码哈希，返回角色、18+ 权限及可访问模块） |
| `mediago_list_favorites` | 只读 | `user_id`（默认 `admin`）, `limit`（默认 100） | 列出指定用户的收藏/追更条目 ID 列表 |
| `mediago_list_history` | 只读 | `user_id`（默认 `admin`）, `limit`（默认 50） | 列出指定用户的最近观看历史（不含电视直播条目，按时间倒序） |
| `mediago_reset_user_data` | 写(业务) | `user_id*`（目标用户 ID 或 `all`） | 重置指定用户（或全部用户）的收藏、历史、累计时长、偏好与推荐模型 |
| `mediago_analytics_overview` | 只读 | `user_id`（默认 `admin`）, `range`（`7d`/`30d`/`90d`/`all`，默认 `all`）, `tz_offset`（分钟，如北京 `480`） | 获取全维度观影统计与偏好分析（24h 节律、星期分布、品类占比、IDF 题材分布） |
| `mediago_analytics_train` | 写(业务) | `user_id`（默认 `admin`） | 立即重新训练指定用户的个性化推荐模型并刷新推荐缓存 |
| `mediago_list_anime_subscriptions` | 只读 | 无 | 列出当前已配置的动漫/Mikan 追番订阅列表 |
| `mediago_crawl_anime` | 写(受控) | `season`（日漫季度 `YYYYMM`，如 `202610`）, `year`（国漫年份 `YYYY`，如 `2026`） | 手动触发日漫季度目录或国漫年份目录抓取 |
| `mediago_list_shares` | 只读 | 无 | 列出当前系统内的外部分享链接列表（已脱敏密码哈希） |

> 注：本组共 **9** 个工具。

### 4.5 直播 EPG、音乐、网盘、媒体库、投屏与 AI 管家（8 个）

| 工具名 | 权限 | 输入参数（`*` 为必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_epg_config` | 只读 | 无 | 获取当前直播 EPG 配置、刷新间隔及本地缓存频道数 |
| `mediago_refresh_epg` | 写(受控) | `force`（bool，默认 `true`） | 立即刷新全站 EPG 电视节目单本地缓存 |
| `mediago_music_sources` | 只读 | 无 | 列出当前配置的音乐源及其启用与健康状态 |
| `mediago_clouddrive_status` | 只读 | 无 | 获取网盘/盘搜配置就绪状态（不含任何敏感 Cookie/Token） |
| `mediago_mediaserver_instances` | 只读 | 无 | 列出已配置的个人媒体服务器实例列表（不含 API Key/密码） |
| `mediago_dlna_devices` | 只读 | `discover`（bool，默认 `false`，是否主动短时扫描） | 列出局域网中已发现的 DLNA 投屏设备列表 |
| `mediago_cast_push` | 写(受控) | `url*`（HTTP/HTTPS 视频或 m3u8 直播流）, `title`, `source`（默认 `mcp`） | 向 MediaGo 投屏接收端（`/cast`）推送视频或直播直链并自动起播 |
| `mediago_concierge_status` | 只读 | 无 | 获取 AI 管家当前的 LLM 与 TTS 配置模式及就绪状态（不含密钥） |
| `mediago_audiobook_status` | 只读 | `user_id`（可选） | 获取有声书本地书库扫描数量、章节数、RSS 订阅数及用户书架/进度概览 |
| `mediago_audiobook_shelf` | 只读 | `user_id`（可选）, `limit`（默认 50） | 列出指定用户的有声书书架收藏与最新收听断点进度 |
| `mediago_cache_clear` | 写(受控) | `kind*`（18 种缓存类型含 `audiobook`/`clouddrive`/`douban`/`upcoming`/`edge_tts`/`all`）, `key`（可选） | 按模块显式清空缓存 |
| `mediago_upgrade_status` | 只读 | 无 | 查询系统在线热更新任务的当前状态与进度 |

> 全量校验：12 + 6 + 9 + 9 + 12 = **48 个工具**，与 `src/mcp.go`（6）+ `src/mcp_extra_tools.go`（24）+ `src/mcp_business_tools.go`（18）严格一致。

## 5. AI Agent 典型多步调用范式

### 场景 A：数据源健康巡检与一键去重测活

1. 调用 `mediago_runtime_status` 与 `mediago_governance_inspect`（`{"status": "dead", "limit": 30}`）排查失效源。
2. 调用 `mediago_governance_alerts`（`{"action": "list"}`）与 `mediago_query_logs`（`{"module": "tvbox", "limit": 80}`）定位具体报错原因。
3. 经用户确认后，调用 `mediago_trigger_governance_action`（`{"action": "dedup", "auto_disable": true}` 或 `{"action": "connectivity"}`）执行治理。

### 场景 B：个性化找片、查影人并调优推荐

1. 调用 `mediago_get_recommendations`（`{"limit": 16}`）拉取当前个性化推荐及理由。
2. 用户提到喜欢某位导演或演员时，调用 `mediago_person_detail`（`{"name": "辛爽", "role": "director"}`）获取代表作，再调用 `mediago_set_person_preference`（`{"action": "like", "name": "辛爽", "role": "director"}`）即时刷新推荐。
3. 调用 `mediago_search_media`（`{"query": "漫长的季节", "include_live": false}`）核对站内可播源。

### 场景 C：生成个人观影报告

1. 调用 `mediago_analytics_overview`（`{"range": "30d", "tz_offset": 480}`）获取过去 30 天观影节律、6 大品类占比与题材偏好。
2. 调用 `mediago_list_history`（`{"limit": 20}`）与 `mediago_list_favorites`（`{"limit": 50}`）补充近期在追剧集与收藏清单。
3. 汇总生成自然语言观影复盘与下一步追剧建议。

## v2.29.0 新增跨业务 MCP 工具

| 工具名称 | 读写属性 | 说明 |
| --- | --- | --- |
| `mediago_offline_cache_list` | 只读 | 列出服务端离线预缓存任务队列与磁盘配额统计（支持按 `status` 过滤） |
| `mediago_offline_cache_enqueue` | 写操作 | 将指定剧集或流媒体地址加入服务端离线预缓存队列（支持 `pinned` 保护） |
| `mediago_system_doctor` | 只读 | 运行系统全链路健康自检（SQLite WAL、磁盘空间、外部依赖、DLNA 网络与离线缓存配额） |
| `mediago_live_channels_search` | 只读 | 按关键词搜索已导入并合并的直播电视频道列表 |
