# 三国杀刷牌概率分析

当前版本：**v1.0.1**。新增“刷炸了”分析：达标、留 1 张与最终 0 张的概率，以及起手已有 1 张时继续刷新的风险。

面向三国杀移动版斗地主玩家和概率爱好者的数学分析：开局刷手气卡，到底能把拿到诸葛连弩、桃或无懈可击的概率提高多少？

这是一个非官方的独立分析项目，文中数据均基于显式设定的概率模型计算得出，供对局思路参考。牌堆版本、旧牌回堆顺序、停刷策略以及对手的留牌情况，都会直接改变最终概率。

## 阅读与使用

- [在线网页与交互计算器](https://luori7hao.github.io/sanguosha-mulligan-analysis/)
- [“刷炸了”结局概率分析](https://luori7hao.github.io/sanguosha-mulligan-analysis/#research-bricked-hand)
- [本地静态页面](docs/index.html)（完整交互请通过本地 HTTP 服务打开）
- [本地使用与部署说明](LOCAL_USAGE.md)
- [完整 Markdown 文章](research/article.md)
- [引用来源登记](research/sources.json)
- [资料检索记录](research/search-log.md)
- [可复现结果数据](docs/data/results.json)

网页计算全部在浏览器本地完成，无需登录，也不收集任何个人信息。

## 基准情景结果

以总牌数 160、AK 2 张、桃 12 张、无懈 7 张为基准；每手 4 张，最多**额外刷新 7 次**，各自手牌达标即停。地主末尾补摸 3 张，农民不补摸；下表为单人无占牌情景（暂不考虑对手抢牌）：

| 最终目标 | 旧手先放回 | 先抽新手再归还 |
|---|---:|---:|
| 地主至少 1 张 AK | 35.94% | 36.53% |
| 农民桃 / 无懈合计至少 2 张 | 43.82% | 44.16% |
| 农民至少 2 桃，或至少 2 无懈 | 26.65% | 26.79% |

“一桃一无懈”符合第二行，不符合第三行。三项分别按各自目标停刷，无法按同一最终分布直接相加减。160 张及各牌计数来自历史社区牌表，若客户端牌堆或底层回堆机制不同，实际概率会有所差异。

## 验证与数据概览

项目已在 Python 3.11、Node.js 24 和 Pandoc 3.9.0.2 环境下验证通过：**76 项单元测试全部通过**；164 个跨实现案例、488 次数值比对的最大误差为 $1.33\times 10^{-15}$（容差 $1\times 10^{-12}$）。此外包含 6 组各 100,000 次的实体标号牌蒙特卡洛模拟对照，以及 32 组三人共享牌堆算例（覆盖地主/农民预算 `[7,7,7]` 与 `[7,3,3]`、不同刷新顺序与停刷策略）。

## 五个容易混淆的前提

1. **额外刷新 7 次，最多能看 8 手牌。** 初始发牌本身算第 1 手，不算刷新次数。
2. **“最后持有”和“过程中见过”不同。** 本分析默认采用“手牌达标即停”的策略。
3. **“至少两张桃或无懈”有三种口径。** 合计至少两张、同种至少两张、一桃一无懈，需要分别计算。
4. **共享牌堆下，各玩家的概率不能直接相乘。** 对手锁牌和刷新顺序会改变可用牌池。
5. **普通军争牌表仅作历史基线参考。** 资料来源详情与适用范围见文章第一节。

## 本地复现

环境：Python 3.11 或更新版本、Node.js 22 或更新版本。构建网页另需 [Pandoc](https://pandoc.org/installing.html)。概率计算和单元测试不需要第三方 Python 包或 npm 依赖。

```sh
# 生成精确的研究结果
python scripts/calculate.py --write

# 确认公开结果与精确计算一致
python scripts/calculate.py --check

# 独立的有理数参考实现与小牌堆检验
python -m unittest discover -s tests -p 'test_*.py'

# 浏览器使用的 JavaScript 数学模块测试
node --test tests/probability.test.cjs

# 两种独立实现交叉核对
python scripts/verify_reference.py

# 从 Markdown、模板和数学模块重建网页
python scripts/build.py

# 本地浏览（仅绑定 127.0.0.1，不向外网发布）
python scripts/serve.py

# 可选：生成两个供自己保存或后续上传的 ZIP 包
python scripts/package.py
```

按终端输出的 `http://127.0.0.1:<端口>/` 地址在浏览器打开即可。因为浏览器在 `file://` 协议下会限制 Web Worker，建议通过本地 HTTP 服务预览（已生成的页面在 [docs/index.html](docs/index.html)，文章源文件在 [research/article.md](research/article.md)）。

## 部署与维护

仓库配置了 [GitHub Actions 工作流](.github/workflows/pages.yml)，推送到 `main` 分支后会自动运行单元测试、交叉验证并构建部署至 GitHub Pages。如需本地打包静态文件或手动部署，请参考 [LOCAL_USAGE.md](LOCAL_USAGE.md)。修改文章后，记得重新运行 `python scripts/build.py`，并将源文件、结果数据与生成的 HTML 一同提交。

## 维护约定

- 补充版本或规则依据时，注明可核查的出处链接、日期和原文摘录。
- 公开数据集中每组数值均需同时标明牌堆、目标集合、刷新次数、回堆模型、对手情景和停刷条件。
- 蒙特卡洛模拟需记录模型假设、随机种子、试验次数与置信区间。
