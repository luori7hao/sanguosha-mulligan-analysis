# 本地使用与部署说明

本文说明如何在本地预览网页、打包静态站点，以及将仓库推送并部署到 GitHub Pages。

## 本地预览网页

安装 Python 3.11 或更新版本后，在项目根目录运行：

```sh
python scripts/serve.py
```

服务仅绑定本机 `127.0.0.1`，默认打开 `http://127.0.0.1:8000/`。在终端按 `Ctrl+C` 退出。

```sh
# 不自动打开浏览器
python scripts/serve.py --no-browser

# 8000 端口被占用时可换端口，或使用 --port 0 自动分配
python scripts/serve.py --port 8001
python scripts/serve.py --port 0 --no-browser
```

由于浏览器的 `file://` 安全限制会影响 Web Worker 与本地资源加载，请通过上述本地 HTTP 服务打开页面，不要直接双击 `docs/index.html`。

- **仅查看已生成的网页**：只需 Python 3.11+。
- **完整数学复现**：需要 Python 3.11+ 与 Node.js 22+（单独运行 Python 参考脚本时不需要 Node）。
- **从 Markdown 重新构建网页**：另需安装 Pandoc，以及 Python、Node。
- 页面概率计算全部在浏览器本地完成（部分大算例通过 Web Worker 运行）。联网时页面会加载 Google Fonts 与 MathJax 排版公式；离线时会自动回退到系统字体，不影响本地计算器使用。

## 复现与重新构建

在项目根目录运行以下命令即可完成全套校验和重建：

```sh
python scripts/calculate.py --check
python -m unittest discover -s tests -p 'test_*.py'
node --test tests/probability.test.cjs
python scripts/verify_reference.py

# 从研究文章和模板重建 HTML，并同步文章与源码副本到 docs/
python scripts/build.py

# 检查 HTML 及副本是否已是最新（不修改文件）
python scripts/build.py --check
```

若修改了计算参数，可先运行 `python scripts/calculate.py --write` 更新 `docs/data/results.json`，再执行校验与重建。

注意：`research/article.md` 是文章源文件，`docs/article.md` 是同步副本（因此保留了 `research/` 目录下的相对链接）；网页正文内的项目链接会在构建时自动映射到 `docs/` 下的 `assets/`、`data/` 与 `source/`。

## 生成本地 ZIP 分发包

```sh
python scripts/package.py
```

脚本会检查 `docs/` 文件完整性及副本同步状态，并在 `dist/` 目录下生成两个压缩包（如需先重建网页，可加 `--build` 参数）：

| 文件 | 解压后内容 | 用途 |
|---|---|---|
| `dist/sanguosha-site.zip` | 直接包含 `index.html`、`assets/`、`data/`、`article.md`、`search-log.md`、`source/`、`.nojekyll` | 纯静态网站包，适合直接部署到静态托管服务 |
| `dist/sanguosha-project.zip` | 包含 `README.md`、本说明、`research/`、`scripts/`、`tests/`、`docs/`、`.github/` 等 | 完整源码与复现工程包 |

打包脚本只收录公开文件清单内的内容，会自动排除 `.git`、`.work`、缓存与 `dist` 本身。如果解压 `sanguosha-site.zip` 后要在本地浏览，可在含 `index.html` 的目录运行：

```sh
python -m http.server 8000 --bind 127.0.0.1
```

## 推送到 GitHub 与开启 Pages

### 方式一：推送完整仓库，使用 GitHub Actions 部署（推荐）

1. 在 GitHub 上新建一个空仓库（例如 `sanguosha-mulligan-analysis`），不要勾选自动生成 README，以免与本地冲突。
2. 在本地检查修改并提交到 `main` 分支，然后推送到远端（下面将 `YOUR-OWNER/YOUR-REPO` 替换为你的实际仓库地址）：

```sh
git status --short
git add .gitignore .gitattributes README.md LOCAL_USAGE.md docs research scripts tests .github
git commit -m "Prepare Sanguosha mulligan analysis for GitHub"

# 如尚未设置远端 origin，先添加仓库地址
git remote add origin "https://github.com/YOUR-OWNER/YOUR-REPO.git"

# 推送当前分支到远端 main
git push -u origin HEAD:main
```

3. 打开仓库的 **Settings → Pages → Build and deployment**，Source 选择 **GitHub Actions**。项目自带的 `.github/workflows/pages.yml` 会在推送后自动跑完测试、重建页面并发布 `docs/`。
4. 后续如果修改了文章、模板或计算代码，重新运行 `python scripts/build.py`，然后把改动与更新后的生成文件一并提交推送即可。

### 方式二：直接托管静态页面（Branch 部署）

如果只打算托管静态网页，可以在 **Settings → Pages** 中选择 **Deploy from a branch**：

- **完整项目仓库**：分支选 `main`，目录选 `/docs`。
- **仅上传静态包**：将 `sanguosha-site.zip` **解压后的文件**（确保根目录下直接有 `index.html`）放到仓库 `main` 分支根目录，目录选 `/ (root)`。注意不要直接上传 `.zip` 文件，GitHub Pages 不会自动解压。
