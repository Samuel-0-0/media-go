# MediaGo MCP 接口接入与 AI 工具使用指南

> 适用版本：**MediaGo v2.62.57**
> 协议基准：Model Context Protocol（JSON-RPC 2.0，Protocol `2024-11-05`）
> 服务端点：`GET / POST /api/mcp`
> 工具总数：**68 个**（覆盖运行时诊断、数据源治理、全网盘搜索/解析、磁力搜索/推送、多仓探测、分域源查询、挂载盘浏览、用户偏好/推荐、有声书/直播/音乐/下载、离线缓存与系统运维）

---

## 1. 开启与安全配置

MediaGo 的 MCP 服务端默认关闭，须在系统设置（或环境变量）中显式启用并配置鉴权令牌：

| 配置项（设置 / 环境变量） | 默认值 | 说明 |
| :--- | :--- | :--- |
| `MCP_ENABLED` / `MEDIAGO_MCP_ENABLED` | `0`（关闭） | 设为 `1` 开启 `/api/mcp` 端点 |
| `MCP_TOKEN` / `MEDIAGO_MCP_TOKEN` | 空 | 访问密钥；未配置时服务端拒绝所有远程调用 |
| `MCP_ALLOW_WRITE` / `MEDIAGO_MCP_ALLOW_WRITE` | `0`（只读） | 设为 `1` 后才允许调用受写保护的管理/变更类工具 |

鉴权请求头（二选一）：
- `Authorization: Bearer <MCP_TOKEN>`
- `X-MCP-Token: <MCP_TOKEN>`

### 1.1 客户端快速接入

#### Claude Desktop / Cursor / Cherry Studio（通过内置桥接脚本）

MediaGo 仓库内置了零依赖 Node.js stdio 桥接脚本 `scripts/mediago-mcp-bridge.mjs`：

```json
{
  "mcpServers": {
    "mediago": {
      "command": "node",
      "args": ["/path/to/media-go/scripts/mediago-mcp-bridge.mjs"],
      "env": {
        "MEDIAGO_MCP_URL": "http://127.0.0.1:8080/api/mcp",
        "MEDIAGO_MCP_TOKEN": "<YOUR_MCP_TOKEN>"
      }
    }
  }
}
```

#### HTTP Streamable / Direct JSON-RPC 客户端（Dify / 自定义 Agent / curl）

```bash
# 1. 元信息探活
curl -s http://127.0.0.1:8080/api/mcp \
  -H "Authorization: Bearer <YOUR_MCP_TOKEN>"

# 2. 拉取全部 60 个工具定义
curl -s -X POST http://127.0.0.1:8080/api/mcp \
  -H "Authorization: Bearer <YOUR_MCP_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'

# 3. 调用工具示例：全网盘搜索
curl -s -X POST http://127.0.0.1:8080/api/mcp \
  -H "Authorization: Bearer <YOUR_MCP_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"mediago_clouddrive_search","arguments":{"kw":"三体","provider":"quark","limit":10}}}'
```

---

## 2. 协议约定与错误码

- **支持方法**：`initialize`、`ping`、`tools/list`、`tools/call`、`notifications/initialized`、`notifications/cancelled`。
- **响应格式**：工具返回值序列化为缩进 JSON 字符串放在 `result.content[0].text`；执行异常时返回 `result.isError: true`。
- **标准 JSON-RPC 错误码**：
  - `-32700`：JSON-RPC 解析失败
  - `-32601`：未知 MCP 方法
  - `-32602`：无效的 `tools/call` 参数
- **HTTP 层错误**：未开启 MCP 返回 `403`；Token 缺失或无效返回 `401`。

---

## 3. 全量 60 个 MCP 工具清单

> 权限说明：
> - **只读**：开启 `MCP_ENABLED=1` 并携带有效 `MCP_TOKEN` 即可调用。
> - **写（受控）**：须额外开启 `MCP_ALLOW_WRITE=1`。
> - **写（业务）**：用户侧偏好/追更等业务级状态变更工具，请妥善保管 `MCP_TOKEN`。

### 3.1 运行时、诊断与路由自省（8 个）

| 工具名 | 权限 | 关键参数（`*` 必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_runtime_status` | 只读 | 无 | 获取版本、内存、Goroutine、UI/兼容模式、爬虫并发池及内存策略 |
| `mediago_settings_snapshot` | 只读 | 无 | 获取全部非敏感运行时配置快照（所有密钥字段自动脱敏为 `[SET]`） |
| `mediago_query_logs` | 只读 | `module`, `keyword`, `limit` | 按模块（`tvbox`/`live`/`system`/`av`/`music`/`douban`）检索服务端最新日志 |
| `mediago_list_api_routes` | 只读 | `prefix` | 动态解析二进制内嵌的 `docs/openapi.yaml`，返回全量 `/api/*` 路由分组（支持前缀过滤） |
| `mediago_system_doctor` | 只读 | 无 | 运行系统全链路健康自检（SQLite WAL、磁盘空间、FFmpeg/Python/Java/Chromium、DLNA、离线缓存配额） |
| `mediago_version_check` | 只读 | 无 | 检测应用版本、远端最新版本与容器底座版本一致性 |
| `mediago_upgrade_status` | 只读 | 无 | 查询在线热更新任务状态与进度 |
| `mediago_storage_overview` | 只读 | 无 | 获取数据目录体积、文件数、SQLite 缓存命中率及分类缓存策略 |

### 3.2 数据源治理、订阅与多仓（9 个）

| 工具名 | 权限 | 关键参数（`*` 必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_list_subscriptions` | 只读 | 无 | 列出全部已导入 TVBox 订阅仓、自定义源及启用/禁用统计 |
| `mediago_list_sources_by_domain` | 只读 | `domain`, `q`, `limit` | 按统一 `media_domain`（`vod`/`live`/`clouddrive`/`music`/`audiobook`/`magnet`/`video_platform`/`reading`/`adult`/`placeholder`/`all`）统计并筛选源 |
| `mediago_inspect_multirepo` | 只读 | `url` 或 `content` | 探测 TVBox 多仓（`storeHouse` / `urls`）地址或原始 JSON，返回所有子仓库列表 |
| `mediago_import_subscriptions` | 写（受控） | `urls*` / `url` | 批量导入 TVBox 多仓、单仓或直播订阅 URL（自动解构、去重与测活） |
| `mediago_governance_inspect` | 只读 | `status`, `q`, `page`, `limit` | 查询数据源治理统计与按状态（`healthy`/`slow`/`degraded`/`dead`）分页检索诊断详情 |
| `mediago_governance_alerts` | 只读/写 | `action`, `alert_id` | 查看数据源治理告警，或将指定/全部告警标记为已读 |
| `mediago_trigger_source_retest` | 写（受控） | `source_id*` | 触发单个数据源实时连通性重测 |
| `mediago_trigger_governance_action` | 写（受控） | `action*`, `sub_id` | 执行治理任务：`connectivity`/`dedup`/`live_optimize`/`isolate_adult`/`restore_disabled`/`parser_health` |
| `mediago_live_channels_search` | 只读 | `q`, `group`, `limit` | 按频道名称或分组搜索已导入并合并的直播电视频道 |

### 3.3 媒体检索、网盘、磁力与挂载盘（7 个）

| 工具名 | 权限 | 关键参数（`*` 必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_search_media` | 只读 | `q*`, `type`, `limit` | 全站聚合搜索影视剧集与电视直播频道 |
| `mediago_clouddrive_status` | 只读 | 无 | 查询各网盘（夸克/UC/阿里/115/百度/天翼）与盘搜凭证就绪状态（自动脱敏） |
| `mediago_clouddrive_search` | 只读 | `kw*`, `provider`, `limit` | 全网盘聚合搜索（PanSou + Telegram 频道），支持按网盘类型筛选分享链接与提取码 |
| `mediago_clouddrive_resolve` | 只读 | `url*`, `passcode` | 站内解析网盘分享链接目录，返回真实文件名、体积与画质标签 |
| `mediago_browse_drive` | 只读 | `source_id*`, `path`, `kw`, `page` | 浏览或搜索已挂载的 TVBox 顶层 `drives[]`（AList v3 / WebDAV）目录与媒体文件 |
| `mediago_magnet_search` | 只读 | `kw*`, `limit` | 并发聚合搜索全部启用的磁力源，提取 4K/原盘/HDR/杜比视界/HEVC 标签、体积与磁链 |
| `mediago_push_magnet` | 写（受控） | `magnet*`, `title` | 将 `magnet:` 或 `.torrent` 链接推送到已配置的 qBittorrent / Transmission 下载器 |

### 3.4 用户偏好、收藏、历史、影人与推荐（13 个）

| 工具名 | 权限 | 关键参数（`*` 必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_list_users` | 只读 | 无 | 列出多用户账号（脱敏密码哈希，返回角色、18+ 权限及可见模块） |
| `mediago_list_favorites` | 只读 | `user_id` | 列出指定用户的收藏/追更条目 ID 列表 |
| `mediago_list_history` | 只读 | `user_id`, `limit` | 列出指定用户的最近观看历史（不含电视直播，按时间倒序） |
| `mediago_list_media_preferences` | 只读 | `user_id` | 列出用户显式标记为喜欢/讨厌的影视作品 |
| `mediago_set_media_preference` | 写（业务） | `title*`, `action*`, `user_id` | 设置或移除对某部影视作品的显式喜好（`like`/`dislike`/`delete`），刷新推荐缓存 |
| `mediago_person_detail` | 只读 | `name*` / `person_id` | 查询导演/演员个人简介、头像及执导/参演代表作（TMDB + 豆瓣混合缓存） |
| `mediago_list_person_preferences` | 只读 | `user_id` | 列出用户显式收藏的喜爱/不感兴趣影人列表 |
| `mediago_set_person_preference` | 写（受控） | `name*`, `action*`, `user_id` | 设置或移除对某位影人的显式喜好（`like`/`dislike`/`delete`） |
| `mediago_get_recommendations` | 只读 | `user_id`, `limit` | 获取多路融合个性化推荐片单（RRF 召回 + 影人偏好 + MMR 多样性重排 + 推荐理由） |
| `mediago_analytics_overview` | 只读 | `user_id`, `range`, `tz_offset` | 获取全维度观影统计与偏好分析（`7d`/`30d`/`90d`/`all`、24h 节律、品类与 IDF 题材分布） |
| `mediago_analytics_train` | 写（业务） | `user_id` | 立即重训指定用户的个性化推荐模型并刷新缓存 |
| `mediago_upcoming_catalog` | 只读 | `refresh` | 获取即将上线影视目录列表 |
| `mediago_upcoming_watchlist` | 只读/写（业务） | `action`, `user_id`, `title` | 查看、添加或移除用户的即将上线追更片单 |

### 3.5 音乐、有声书、番剧、直播 EPG 与下载（12 个）

| 工具名 | 权限 | 关键参数（`*` 必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_music_sources` | 只读 | 无 | 列出已配置的音乐源及其启用与健康状态 |
| `mediago_music_artists` | 只读 | `source`, `area`, `type`, `q`, `page`, `limit` | 查询落雪音乐网易云（`wy`）或 QQ 音乐（`tx`）歌手榜与歌手搜索 |
| `mediago_music_artist_detail` | 只读 | `source`, `artist_id` / `name` | 获取歌手简介、热门曲目与专辑列表 |
| `mediago_music_album_detail` | 只读 | `source`, `album_id` / `name`, `artist` | 获取专辑元信息与完整曲目列表 |
| `mediago_audiobook_status` | 只读 | `user_id` | 获取有声书本地书库、章节数、播客 RSS 订阅及收听进度概览 |
| `mediago_audiobook_shelf` | 只读 | `user_id` | 列出指定用户的有声书书架收藏与最新断点进度 |
| `mediago_list_anime_subscriptions` | 只读 | 无 | 列出动漫 / Mikan 追番订阅列表（含过滤规则与 `auto_download` 状态） |
| `mediago_anime_set_auto_download` | 写（受控） | `anime_id*`, `auto_download*` | 开启或关闭指定追番订阅的新种自动推送 qBittorrent / Transmission 下载开关 |
| `mediago_crawl_anime` | 写（受控） | `season` / `year` | 手动触发日漫季度目录或国漫年份目录抓取 |
| `mediago_list_downloads` | 只读 | `limit` | 查询当前 HTTP / 番剧下载队列与已完成任务列表 |
| `mediago_epg_config` | 只读 | 无 | 获取当前直播 EPG 配置、刷新间隔及本地缓存频道数 |
| `mediago_refresh_epg` | 写（受控） | 无 | 立即刷新全站 EPG 电视节目单本地缓存 |

### 3.6 投屏、私有库、通知中心、离线缓存、授权与系统运维（19 个）

| 工具名 | 权限 | 关键参数（`*` 必填） | 功能说明 |
| :--- | :--- | :--- | :--- |
| `mediago_mediaserver_instances` | 只读 | 无 | 列出已配置的 Emby / Jellyfin / Plex 私有媒体服务器实例（已脱敏） |
| `mediago_dlna_devices` | 只读 | 无 | 列出局域网已发现的 DLNA 投屏设备 |
| `mediago_cast_push` | 写（受控） | `url*`, `title`, `type` | 向 MediaGo 投屏接收端（`/cast`）推送视频或直播直链并自动起播 |
| `mediago_concierge_status` | 只读 | 无 | 获取 AI 管家 LLM 与 TTS 配置模式及就绪状态（已脱敏） |
| `mediago_list_shares` | 只读 | 无 | 列出系统内的外部分享链接（已脱敏密码哈希） |
| `mediago_list_access_devices` | 只读 | `limit` | 查询最近访问设备与浏览器硬件能力监控记录 |
| `mediago_license_status` | 只读 | 无 | 查询当前授权许可证等级与已解锁功能模块 |
| `mediago_license_heartbeat` | 写（受控） | 无 | 立即向授权服务器同步一次许可证心跳 |
| `mediago_offline_cache_list` | 只读 | `status` | 列出服务端离线预缓存任务与磁盘配额统计 |
| `mediago_offline_cache_enqueue` | 写（受控） | `url*`, `title*` | 将指定剧集或流媒体加入服务端离线预缓存队列（支持 HLS 去广告固化与 MP4 断点续传） |
| `mediago_cache_prune` | 写（受控） | `kind` | 按策略裁剪或定向清理缓存（`policy`/`catalog`/`covers`/`music`/`epg`/`anime`/`aggregate`/`play`） |
| `mediago_cache_clear` | 写（受控） | `module*` | 按模块显式清空缓存（支持 `tvbox`/`clouddrive`/`music`/`audiobook`/`douban`/`all` 等 18 类） |
| `mediago_optimize_sqlite` | 写（受控） | 无 | 执行 SQLite 数据库 `VACUUM` 与索引压缩 |
| `mediago_notifications_config_get` | 只读 | 无 | 获取多渠道通知中心脱敏配置、兼容旧版渠道、5 大模块规则及日志数 |
| `mediago_notifications_config_save` | 写（受控） | `channels`, `modules` | 更新多渠道通知中心渠道配置或分模块策略并热生效（未改密钥自动保留） |
| `mediago_notifications_test` | 写（受控） | `channel_id*` | 向指定通知渠道发送测试消息并记录投递日志 |
| `mediago_notifications_logs` | 只读 | `limit` | 查询通知中心最近推送投递日志（最多 50 条） |
| `mediago_update_setting` | 写（受控） | `key*`, `value*` | 修改单个非敏感系统运行时配置（必要时触发平滑重启） |
| `mediago_reset_user_data` | 写（业务） | `user_id*`, `confirm*` | 重置指定用户（或 `all`）的收藏、历史、偏好、推荐模型与片单数据 |

> 实现分布：`apps/server/mcp.go`（6 个核心工具）+ `apps/server/mcp_business_tools.go`（18 个业务工具）+ `apps/server/mcp_ops_tools.go`（28 个扩展与运维工具）+ `apps/server/mcp_domain_tools.go`（16 个 v2.62 订阅源/网盘/磁力/多仓/挂载盘/通知中心/追番/歌手专辑工具）= **68 个工具**，并受 `scripts/check_modular_health.py` 门禁强校验。
