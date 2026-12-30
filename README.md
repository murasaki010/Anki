# Anki 闪卡

一个纯静态网页的 Anki 闪卡项目，前端用 TypeScript 编写，零第三方运行时依赖，打开浏览器即可背词。

词书内容（`site/decks/<book>.json`）与学习进度（`progress.json`）分别保存，语言名称、音标展示和发音规则直接写在词书 JSON 中，不限定英语或日语。出于版权原因，本仓库不包含现成词书数据，需要自行将词表整理为约定格式放入 `site/decks/`，具体字段说明见 [DECK_SCHEMA.md](DECK_SCHEMA.md)。

## 主要功能

- **多语种与单元筛选**：按词书声明的语言自动分类，支持按单元筛选背诵。
- **间隔复习（SRS）**：提供 `1min` / `10min` / `1day` / `4day` 四档评分，全程支持键盘快捷键操作。
- **语音朗读与自动发音**：调用浏览器内置语音朗读，可在设置的「插件」栏开启切词自动发音。
- **例句词组加粗与勘误**：例句支持对单词与词组加粗显示；卡片右上角可一键标记勘误（`bug`），在设置的「勘误清单」中汇总查看。
- **学习进度与数据管理**：设置页显示环状进度图与 `已学/待复习/总数`；可在「管理词书」中导入词表或导入/导出词书与进度 JSON。

## 快捷键

### 背词卡片

| 按键 | 未显示答案时 | 显示答案（评分态）时 | 按过「不会」后 |
| :--- | :--- | :--- | :--- |
| `Space`（空格） | 显示释义与例句 | 朗读当前单词 | 切换到下一张卡 |
| `Enter`（回车） | 标记「不会」（自动记 `1min` 并显示答案） | 直接评 `1min` 并切下一张卡 | 切换到下一张卡 |
| `1` / `2` / `3` / `4` | — | 分别评 `1min` / `10min` / `1day` / `4day` 并切下一张卡 | — |

### 设置与下拉菜单

- `Esc`：关闭当前展开的下拉菜单，或关闭设置 / 子弹窗。
- `↑` / `↓` / `Home` / `End`：在下拉菜单中移动选项，`Enter` / `Space` 确认选择。

## 项目结构

- `src/`：TypeScript 源码
  - `types/models.ts`：词书、词卡与学习进度类型定义
  - `storage/`：词书目录（`catalog.ts`）、词书读写（`bookStore.ts`）与进度存储（`progressStore.ts`）
  - `modules/`：选卡队列、复习进度、环状图、语音播放、下拉框组件
  - `plugins/`：自动发音、勘误清单、词书与进度管理插件
  - `app.ts`：页面入口与交互协调
- `site/`：静态页面资源与词书目录（`site/decks/*.json`）
- `tools/`：构建打包脚本（`build.py`）、本地开发服务（`serve.py`）与离线词书处理脚本
- `dist/`：打包后的发布产物（包含单文件 `index.html` 与 `decks/*.json`）

## 快速部署指南

### 1. 本地运行（支持直接写回磁盘）

需要 Python 3 和 Node.js（用于编译 TypeScript）：

```sh
git clone https://github.com/murasaki010/Anki.git
cd Anki

# 编译 TypeScript 并打包到 dist/
python3 tools/build.py

# 启动本地开发服务（默认 http://127.0.0.1:8785）
python3 tools/serve.py
```

本地服务模式下，复习进度会直接写入 `site/decks/progress.json`，勘误标记会直接写回对应的 `site/decks/<book>.json`。

### 2. 部署到静态托管（GitHub Pages / Cloudflare Pages / Vercel / 个人博客）

1. 执行打包命令生成发布目录 `dist/`：
   ```sh
   python3 tools/build.py
   ```
   产物结构如下（打包时会自动跳过本地 `progress.json`）：
   ```text
   dist/
   ├── index.html
   └── decks/
       ├── manifest.json
       └── *.json
   ```
2. 将 `dist/` 内的全部文件上传到任意静态托管即可，例如：
   - **GitHub Pages**：将 `dist/` 内容推送到 `gh-pages` 分支，或配置 GitHub Actions 在构建后发布 `dist/`。
   - **Hugo / 个人博客**：将 `dist/` 整体复制到博客的 `static/anki/` 目录，推送后即可通过 `/anki/` 访问。
   - **Cloudflare Pages / Vercel / Netlify**：构建命令填 `python3 tools/build.py`，输出目录填 `dist`。

> 静态部署环境下无法直接写回服务器文件，学习进度会自动保存在浏览器的 `localStorage` 中；换设备时可在「设置 → 管理词书」中导出 / 导入 `progress.json`。

### 3. 添加或修改自定义词书

1. 自行将词表整理为符合 [DECK_SCHEMA.md](DECK_SCHEMA.md) 规范的 `<book>.json`，放入 `site/decks/`。
2. 在 `site/decks/manifest.json` 中登记该词书的 `id`、`name`、`language`、`file`、`cardCount`、`unitCount`。
3. 重新运行 `python3 tools/build.py` 并部署新的 `dist/`。

## 常用命令

```sh
python3 tools/build.py     # 编译 src/ -> site/js/ 并打包 dist/
python3 tools/serve.py     # 启动本地开发服务（默认端口 8785，可传端口参数）
npm run typecheck          # TypeScript 静态类型检查（需先安装 typescript）
```
