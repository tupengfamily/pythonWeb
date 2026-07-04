# Personal Hub

> 单管理员个人聚合门户 — 收藏站点 · 浏览热点 · 玩小游戏。

---

## 特性

- **站点收藏**:手动管理常用站点,导航墙一键直达
- **内容聚合**:从配置的源自动抓取元数据(标题/封面/热度),点击跳转原站消费
- **小游戏**:本地 SPA 集成,内置 2048
- **主题切换**:5 套主流预设主题 + 自定义主色
- **导入导出**:JSON 备份一键还原,换机器也不丢数据
- **一键部署**:`docker compose up` 即可

## 架构

```
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│   Frontend       │    │   Backend        │    │   MySQL 8.0      │
│   Vue 3          │◀──▶│   FastAPI        │◀──▶│   utf8mb4        │
│   ElementPlus    │    │   APScheduler    │    │                  │
│   nginx          │    │   httpx/selectolax│   │                  │
└──────────────────┘    └──────────────────┘    └──────────────────┘
   localhost:8080         localhost:8000           ./data/mysql
```

## 快速开始

```bash
# 1. 准备环境变量
cp .env.example .env
# ⚠️ 务必修改 JWT_SECRET (生产前):
#   openssl rand -base64 48

# 2. 启动
docker compose up -d --build

# 3. 查看初始密码
docker compose logs backend | grep "Initial admin password"
# 或
cat data/INITIAL_PASSWORD

# 4. 打开浏览器
# http://localhost:8080
# 用户名: admin
# 密码:   上一步读到的字符串

# 5. 登录后立即修改密码 + 导出一次冷启动备份
```

## 数据持久化

- MySQL 数据在 `./data/mysql/` (bind mount)
- 备份/导入是 JSON 文件,不含二进制
- 重部署命令: `docker compose down` (不带 `-v` 保留数据)

## 备份与恢复

```bash
# 导出 (登录后在「备份」页面,或通过 API)
curl -H "Authorization: Bearer <token>" http://localhost:8000/api/v1/backup/export > backup.json

# 在新机器上重部署
docker compose up -d --build
# 浏览器登录,进入「备份」页面,上传 backup.json
```

## 添加新数据源

1. 编辑 `plugins/<plugin-id>/plugin.yaml`(或在数据库 `sources` 表新增)
2. 重启 backend: `docker compose restart backend`
3. 在「数据源」页面启用该源

## 添加新游戏

1. 在 `frontend/src/views/games/<game-id>/index.vue` 创建 Vue SFC
2. 在 `frontend/src/router/index.ts` 的 `/games/:id` 路由中无需修改(动态路由)
3. 后端启动时自动扫描并注册 GameMeta

## 安全建议

1. **生产前必须修改 `JWT_SECRET`** 到 `.env`
2. **首次登录后立即修改密码**
3. **不要把 `data/` 目录提交到 git**
4. **不要把 `.env` 提交到 git**
5. **不要 `docker compose down -v`** (会删除数据卷)

## 开发模式

```bash
# 后端 (需要本地 Python 3.11+ 和 MySQL)
cd backend
pip install -e .
uvicorn app.main:app --reload --port 8000

# 前端 (需要 Node 20+)
cd frontend
npm install
npm run dev   # http://localhost:5173
```

## API 文档

启动后访问 `http://localhost:8000/docs` 查看 OpenAPI 文档。

## 主题切换

内置 5 套主题:

| ID | 名称 | 风格 |
|----|------|------|
| `light` | 浅色现代仪表盘 | 默认 |
| `dark` | 暗色现代仪表盘 | 夜间 |
| `light-min` | 浅色极简留白 | 阅读 |
| `dark-min` | 暗色极简留白 | 夜间阅读 |
| `blue-pro` | 蓝调专业版 | 紧凑信息密度 |

进入「设置 → 外观」可:

1. 选择预设主题(卡片点击切换,实时预览)
2. 用颜色选择器覆盖主色 — 系统通过 HSL 色彩空间自动派生 ElementPlus 的 9 阶亮度(`light-3..9` + `dark-2`),保证按钮/链接/选中态视觉一致
3. 一键恢复主题默认主色

**首屏不闪烁**: `<head>` 内同步 inline 注入主题 CSS 变量,主 bundle 异步加载,所以页面打开瞬间就是正确的背景与文字色。

**双写持久化**: 主题选择同时存到 `localStorage` (即时) 和后端 `settings` 表 (权威,跨设备同步)。

## License

MIT (见 LICENSE 文件)