# 引用获取与检索日志

整理日期、研究访问日期：**2026-11-24**。登记表见 [`sources.json`](sources.json)。本文面向移动版斗地主玩家与概率爱好者，是独立科普研究，不是官方说明或同行评审论文。

## 1. 日志来源与诚实范围

本文件整理已完成的 `deck`、`mechanics`、`literature`、`math` 研究及各自独立复核报告，位于 `.work/research/`。**有冲突时优先复核收紧意见。** 本整理步骤没有重做网络研究，唯一新增联网操作是一次公开参考仓库的只读 GitHub API 版本查询，见第5节。

原研究报告保留了部分查询词、主题、返回范围和获取状态，但不是逐次原始请求流水。下面明确区分**逐字查询已记录**与**只按主题记载**；不补造查询次数、引擎、执行时刻、失败码或不存在的检索。`accessed=2026-11-24`表示研究或核查访问日期，不表示整理者重新打开了所有网址。

获取状态与证据性质分开：`full` 为登记页面正文/源码已读，`partial` 为预览、摘要或部分书目，`index` 为索引、标题或关联链接。正文已读不等于论文附件、全部图片或公式均无提取损失。官网刊载玩家攻略仍为 `official-hosted-player-guide`，不能仅凭域名给A规则规格。未知日期写 `null`；托管、自署、编辑及索引日期不冒充原始发表或规则生效日期。

## 2. 已记录的实际检索

### 2.1 学术与既有作品检索

以下范围依据 `literature-research.md`；复核的获取状态依 `literature-verification.md`。

| topic | 已记录的 queries | 渠道与请求范围 | 返回或失败；获取范围 |
|---|---|---|---|
| 中文玩家概率分析 | 按主题记载，非完整逐字流水：三国杀＋手气卡概率／斗地主刷牌概率／诸葛连弩概率／刷桃／无懈／AK；限定知乎、B站、贴吧、CSDN | 中文Web及站点限定检索；具体引擎、每次条数未完整保存 | 找到玩家分析、策略稿、工具稿；许多只读索引，不能当正文核验 |
| 公开代码 | `sanguosha probability`；`三国杀 概率` | GitHub专门检索，每次前10项 | 找到数值拆解仓库，README及概率脚本已读；礼盒抽奖模拟器是不同问题，排除 |
| 三国杀学术作品 | `Sanguosha` | OpenAlex，请求前10项，实际返回4项 | 含SGSzero；其他含文化研究及明显不相关项，不等于4篇刷牌论文 |
| 三国杀概率作品 | `Sanguosha probability` | OpenAlex，实际返回2项 | 未命中目标概率研究；仅表示这个有限查询的返回 |
| 中文学术主题 | `三国杀 手气卡 概率` | OpenAlex，前10项 | 大量不相关材料，不能视为有效完整排查 |
| 换牌数学背景 | `mulligan Markov card game` | OpenAlex，前10项 | 大量不相关材料，不能视为系统覆盖 |
| 三国杀预印本 | `Sanguosha` | arXiv专门检索，计划前10项 | **HTTP 429失败**；没有完成返回，不记为零结果 |
| 英文学术旁证 | `"sanguosha" "probability" paper`；`"mulligan" "Markov" probability paper` | Web学术旁证检索；具体引擎、条数未记录 | 找到研究性学习文档、通用随机子集/马尔可夫论文；获取范围见下节 |

Google Scholar、知网、万方的系统检索**未成功完成**。原记录没有提供足以逐项重建这些渠道请求的流水，因此不编造具体失败原因，也不写“已查遍这些数据库”。联网失败、抓取失败和大量无关结果都不等于数据库没有作品。

### 2.2 牌堆、机制与数学资料

这些研究报告保存的是主题及来源清单，未完整保存逐字查询；下列 queries 明确标为**未记录**，不将事后猜出的关键词当作实际搜索。

| topic | queries记录情况 | 已知渠道、返回与获取范围 |
|---|---|---|
| 手机斗地主N160与AK/桃/无懈计数 | 逐字查询未记录 | 中文社区攻略、网易牌表、知乎索引及BWIKI逐张表；手机斗地主历史160张资料存在，未取得2026当前完整官方牌表 |
| 标准/军争与木牛流马 | 逐字查询未记录 | BWIKI标准108及军争52正文已读；官方2424号国战公告原研究只取得索引，独立复核取得正文，采用后者状态 |
| 延时锦囊及2024—2026变化 | 逐字查询未记录 | 2020/2023历史牌表、2025手杀攻略及官方1963/2137/2417号公告；复核读到公告正文，但内容是将池或技能，不是牌堆审计 |
| 开局四张、整手重抽、七次 | 逐字查询未记录 | 移动版官网2020道具说明、官网刊载玩家攻略、BWIKI手气卡正文复核确认；只建立历史描述，不确定2026当前权限 |
| 地主补牌及普通回合 | 逐字查询未记录 | BWIKI跋扈页属起刘宏；历史流程转载记正常摸两张；官网模式页取得文字，未OCR全部图片，未取得完整地主技能依据 |
| 回收、刷新池、多人顺序 | 逐字查询未记录 | 所读来源没有给出足以选择A/B/C的服务端证据；不是声称公开技术证据不存在 |
| 超几何数学定义 | 原数学研究未附URL；独立复核直接读取已知页面 | SciPy 1.14.0超几何文档支持无放回PMF，不支持游戏参数或算法 |

## 3. 最相关的两项已读作品

### Qinghao《三国杀武将技能概率》

- URL：https://qinghaoh.github.io/posts/sgs/ ，id：`qinghao-sgs-probabilities`。
- **正文已读，独立复核确认主要内容**：理想独立有放回与有限牌堆、超几何/负超几何、糜竺“资援”的位掩码动态规划及有限状态、时间齐次马尔可夫链。复核提取器遗漏部分数学公式，不称逐符号完整核验。
- 与本研究联系：证明这些概率及状态方法已有三国杀应用先例。
- 差别：不是移动版斗地主连续整手刷新专项研究；已读范围为“只考察军争篇卡牌”，不强化成“仅军争八人场”，也不证明当前换牌规则。
- 发布时间未确定；正文自述源于十年前帖子不能为全部增补定年。原帖链接 `https://tieba.baidu.com/p/2450798324` 仅为关联线索，原帖正文未取得。

### GitHub公开起手概率脚本

- 原链接：https://github.com/wangdingwen163/sanguosha-numerical-breakdown/blob/main/scripts/calc_probability.py ，id：`github-sgs-calc-probability`。
- **README与完整脚本文本已读，独立复核确认**：桌游108含4EX＋52＝160，起手4，桃12/无懈7/连弩2；用组合数补事件计算4、6、10张中的命中概率。
- 与本研究联系：已有公开、可复算的桃/无懈起手概率实现，不可称首次或发明超几何方法。
- 差别：桌游固定牌堆基准，不是移动版连续手气卡模型，不证明刷新独立性。源码已读不表示仓库全部结论可靠；复核指出其留闪效应的“下界”称呼存在方向问题，本文不随引用背书战斗收益模型。
- README自署2026-09-26不等于核验首次公开时间。稳定源码引用及提交/blob标识见第5节。

## 4. 其余线索按实际证据状态登记

### 4.1 游戏资料：正文已读的范围

| 来源id及URL | 可引用范围 | 不能据此建立 |
|---|---|---|
| `official-hand-card-2020`：[官网道具说明](https://www.sanguosha.cn/guide-info-87.html) | 2020年官方“重抽开局四张”描述 | 七次、2026所有模式、均匀洗牌及回收顺序 |
| `official-hosted-farmer-guide-2020`：[二号位攻略](https://www.sanguosha.cn/pc/guide-info-97.html) | 2020官网刊载玩家攻略记农民刷牌及每局七次 | 现行服务器规格；域名不改变玩家攻略性质 |
| `bwiki-msgs-hand-card`：[移动版手气卡](https://wiki.biligame.com/msgs/手气卡) | 2022社区编辑记录四张、七次及模式禁用 | 当前所有模式权限、独立实测或A/B/C算法 |
| `mobile-doudizhu-community-160-2020`：[手机斗地主攻略](https://www.andlaou.com/archives/114307) | 明确手机斗地主历史160张；日期由索引核对 | 当前完整官方牌表，文内期望与概率不能混同 |
| `doudizhu-community-table-2023`：[网易手机页](https://m.163.com/dy/article/HTDTHJVG05561PAE.html) | 2023牌表正文及时间元数据，分类合计160/AK2/桃12/无懈7 | 具体客户端/版本未明确；桌面页受限不影响手机页已读 |
| `bwiki-standard-108-includes-ex`、`bwiki-junzheng-52`：[标准](https://wiki.biligame.com/sgs/标准包卡牌)、[军争](https://wiki.biligame.com/sgs/军争篇卡牌) | 逐张复核108已含4EX，再加52＝160 | 不能108再加EX，也不能直接当移动版专用表 |
| `official-guozhan-treasure-2026`：[2424号公告](https://www.sanguosha.cn/news/detail/2424.html) | **复核已读正文**：2026新增木牛流马限定国战 | 斗地主因此N161；N161只是另加一张的敏感性 |
| `official-doudizhu-roster-dec2024`、`official-doudizhu-peak-2025`、`official-doudizhu-roster-nov2026`：[1963](https://www.sanguosha.cn/index.php/pc/news-detail-1963.html)、[2137](https://www.sanguosha.cn/news/detail/2137.html)、[2417](https://www.sanguosha.cn/news/detail/2417.html) | **复核已读正文**：将池或巅峰赛技能调整 | 没有牌堆变更公告不等于证明牌堆未变 |
| `mobile-doudizhu-shuffling-guide-2025`：[新浪攻略](https://finance.sina.com.cn/tech/roll/2025-09-15/doc-infqqiwi4560803.shtml) | 2025攻略明确手杀并讨论乐不思蜀 | 乐的准确数目、兵粮闪电配置、客户端实测牌表 |
| `ali213-doudizhu-guide-2025`：[第三方规则稿](https://m.ali213.net/news/gl2503/1627611.html) | 2025攻略记双方四张起手 | 客户端版本未明确，不称当前移动版直接验证 |
| `bwiki-bahu-qi-liuhong`：[跋扈](https://wiki.biligame.com/msgs/跋扈)、`historical-rules-game-flow`：[历史流程](https://gltjk.com/sanguosha/rules/flow/game.html)、`official-doudizhu-mode`：[模式页](https://www.sanguosha.cn/pc/mode-info-5.html) | 同名技能、正常摸两张、阵营结构分别成立 | 起刘宏页不是地主技能证明；模式页未OCR全部图片；地主后补三张使用给定场景假设 |

### 4.2 预览、书目、标题及索引线索

| 来源id及URL | 返回/获取状态 | 用途与限制 |
|---|---|---|
| `learning-document-preview`：[研究性学习文档](https://max.book118.com/html/2017/0903/131680261.shtm) | 已读摘要/预览，全文下载受限；2017-09-03是托管日期 | 可列补充先例，不称同行评审；摘要约0.98不升级为完整推导或精确0.98181。无必要学生/教师姓名不登记 |
| `sgszero-zenodo-record`：[SGSzero存档](https://zenodo.org/records/23828678) | 已读存档说明，未读PDF；版本DOI为10.5281/zenodo.23828678，全版本DOI为10.5281/zenodo.23828677 | 三国杀AI研究，不是刷牌概率论文，也不是同行评审/首次性证明 |
| `multiple-coupon-markov-record`：[随机子集集券论文](https://arxiv.org/abs/2405.05203) | 独立返回确认题名与期刊书目/DOI，未显示摘要及提交日期；非全文审查 | 通用数学背景，累计收集不等于最终保留，不能直接套结论；DOI：10.1007/s00605-026-02153-x |
| `tieba-huanggai-ak-index`：[黄盖连弩帖](https://tieba.baidu.com/p/1240357467) | 原URL返回标题，没有可读楼层正文；原索引日期2011-10-10未独立核验 | 早期主题线索；160/2与22.01%不作已核验数字 |
| `tieba-luanchao-refresh-index`：[谋贾诩乱朝帖](https://tieba.baidu.com/p/10932338948) | 原URL抓取失败；复核补充搜索没有可用目标证据；原索引2026-08-10未确认 | 直接相关线索，但四组数值、15次、平台及参数均未核验，不背书也不据差异判错 |
| `bilibili-deck-part3-index`：[B站牌堆篇（三）](https://www.bilibili.com/opus/322822261798438630) | 索引正文片段；独立未取得全文，索引2019-11-17 22:35未升为确认日期 | 数值可按假设参数重建，不证明原文参数；前篇连弩URL未定位，不编造链接 |
| `zhihu-doudizhu-refresh-strategy-index`：[刷脚气卡策略稿](https://zhuanlan.zhihu.com/p/460967375) | 标题/索引；正文失败，日期未知 | 策略背景，不背书概率公式 |
| `zhihu-equipment-deck-index`：[装备篇](https://zhuanlan.zhihu.com/p/1897256812513821576) | 原研究索引；独立仍未取得正文 | 移动版适用及连弩条目完整上下文未核实，不承担主牌表结论 |
| `zhihu-junba-deck-index`：[军八牌堆结构](https://zhuanlan.zhihu.com/p/163827484)；`community-treasure-preview-index`：[宝物栏前瞻](https://xianhua.sanguosha.cn/postDetails?id=11377245) | 仅索引/标题；日期未核实，正文未读 | 历史跨模式/前瞻线索，不证明斗地主加入宝物 |
| `csdn-sgs-probability-index`：[概率学问题](https://blog.csdn.net/liuzibujian/article/details/99992223)；`csdn-probability-tool-index`：[OpenHarmony工具稿](https://blog.csdn.net/weixin_29017445/article/details/165168789) | 仅索引；正文与算法未在独立核查中得到补强，索引日期不列确认日期 | 理想技能模型和工具线索，不背书数字、性能或有限牌堆推导 |
| `learning-document-renrendoc-index`：[人人文库线索](https://www.renrendoc.com/paper/342981797.html) | 未取得全文；原索引上传2024-08-16未独立确认 | 不是独立全文核验；上传不等于完成或发表 |
| `qinghao-earlier-tieba-linked-lead`：[博客关联原帖](https://tieba.baidu.com/p/2450798324) | 只有已读博客给出的链接，原帖未读、题名日期未知 | 追踪渊源，不据此猜作者身份或增补年代 |

没有将这些获取失败统一写成“无结果”。相反，标题或片段已返回的资料仍保留为线索；正文不可读时不提供虚构作者、发布日期或引文。

## 5. 本整理步骤唯一新增的网络查询

2026-11-24，仅一次只读 `gh api graphql`。请求只含公开参考仓库与其源文件，不含用户身份、本地项目名称或路径。没有重试、委派或大规模搜索。

查询正文

```graphql
query {
  repository(owner: "wangdingwen163", name: "sanguosha-numerical-breakdown") {
    defaultBranchRef {
      name
      target {
        ... on Commit {
          history(first: 1, path: "scripts/calc_probability.py") {
            nodes { oid committedDate url }
          }
        }
      }
    }
    object(expression: "HEAD:scripts/calc_probability.py") {
      ... on Blob { oid }
    }
  }
}
```

成功返回：默认分支 `main`；该路径最近提交 `29a8ee5f36b34eacfc343d3e77424223ee543089`；提交时间 `2026-09-26T12:53:52Z`；HEAD文件blob对象 `20f9e1a6dd0111c93c2a165e18dfd836d6d6d0f1`。

- **稳定源码链接**：https://github.com/wangdingwen163/sanguosha-numerical-breakdown/blob/29a8ee5f36b34eacfc343d3e77424223ee543089/scripts/calc_probability.py
- 提交链接：https://github.com/wangdingwen163/sanguosha-numerical-breakdown/commit/29a8ee5f36b34eacfc343d3e77424223ee543089
- 区分：网页 `/blob/<提交SHA>/路径` 使用提交标识；上述文件blob SHA是Git内容对象标识，不把两者混称。本次只获取版本元数据，没有重新读取固定版本源码，也没有将此前读过的可变main文本宣称为经过哈希一致性认证的副本。

## 6. 数学核查与游戏证据严格分开

### 本地数学验证记录

下面是内部审阅记录的摘要，支持报告位于忽略发布的 `.work/`，不把内部场景计数当作已公开可复跑的测试指标。公开可复现入口为项目 `tests/`、`scripts/calculate.py` 和 `scripts/verify_reference.py`；本检索日志本身不认证软件运行或最终部署。

- `math-verification.md`记载独立实体牌集合枚举：单目标阈值3,147个合法场景、多类别105个场景一致。它核查的是**模型与计数公式**，不是客户端规则。
- 机制复核的六张、一个目标、每手两张、最多额外刷新一次例子：命中即停，A为5/9、B为2/3；A强制刷新只留最后一手则为1/3。停止策略不同，不能混写“曾经出现”与“最后保留”。
- B站索引五个数值的数学重建与N160/K10的超几何补事件两位小数一致，仅验证该假设能生成数字，不证明帖子正文实际采用该参数。
- `scipy-hypergeom-1-14`仅建立无放回超几何PMF；游戏规则证据来自另列来源，不能互相替代。
- `.work/article-results.json`是计算快照，单人/农民/静态对手及纯AK竞争使用精确分数；完整多类别共享状态求和标为浮点，带种子物理牌蒙特卡洛标为**模型实验而非服务器测量**。本整理没有运行项目测试或恢复Python参考代码，快照不能证明所有当前单测通过。

快照主数值的引用条件：N160、AK2、桃12、无懈7，h4，最多r7次额外刷新（最多八手），无对手锁牌的单人基准，起手达标即停，否则用完预算，末尾才补牌。地主按给定场景d3，农民d0。

| 模型 | 地主最终至少一AK | 农民union：桃＋无懈合计至少二 |
|---|---:|---:|
| A：旧手先放回再均匀抽 | 35.9392175923% | 43.8156960653% |
| B：先抽新手，再还旧手，仅排除紧邻旧手 | 36.5301338009% | 44.1582082880% |

A农民same-kind（至少二桃或至少二无懈）为26.6501388317%；不是union的另一名称。one-each是至少一桃且至少一无懈。**一桃一无懈满足union和one-each，不满足same-kind；三事件不互斥，不能相加。** 快照提供r0..7比较；例如A、r3、union为25.0438101724%。这些预算不证明当前农民只可三次或必可七次。

### 必须保留的建模边界

1. N160/AK2/桃12/无懈7是有手机斗地主历史资料支持的基线，但未取得2026当前移动版完整官方牌表。108标准已含4EX，108＋52＝160，不能108再加EX。
2. 官方木牛流马公告只限国战。N161只是另加一张、其他计数不变的敏感性；删除延时锦囊等也只是情景，没有当前实施证据。
3. 按历史描述建模整手重抽，未实测现行部分留牌或回选。旧牌回收和多人顺序未知，A/B/C都是假设，不声称真实概率必在A-B两数间。
4. 初始h、最多r次额外整手刷新、达标即保留，否则用完预算，最后补d。补牌不能提前参加每次停刷判断。35个抽牌位置不等于35张不同实体牌。
5. N/K/h/r/d/t/o/b等均须整数，不接受非整数张数；有效池下t0必然。泛化t>1,d>0不称指定策略全局最优；历史、牌身份或后验依赖策略须扩充状态。
6. 对手八张已知锁牌与未经筛选随机锁牌不同，随机情况须精确条件混合，不代入平均占牌数；动态满意度停刷还涉及选择偏差。多人联合结果必须给顺序、预算和策略，不乘边际概率，也不笼统宣布全部事件一定负相关。

## 7. 未覆盖、未取得或尚未建立的范围

- 当前移动版各斗地主子模式带版本号的完整官方牌表、完整实测清单。
- 现客户端整手/部分留牌/回选行为及农民各场权限的现场验证。
- 服务端旧手回收、暂存、抽样池、牌序、独立性、多人同步顺序及RNG测量。
- 地主当前完整技能原文；同名起刘宏页面不能单独完成归属证明。
- 部分贴吧、B站、知乎、CSDN全文、前篇连弩文URL，以及受限学习文档完整推导。
- 系统的Google Scholar、知网、万方搜索；arXiv专门检索因429未完成；OpenAlex只有有限前列结果且噪声较多。
- 所有概率/换牌文献的全面综述。
- 本检索日志不认证软件全量测试或最终部署；这些由公开脚本和 CI 输出另外核验。

结论只可写“本次有限检索尚未确认专门针对当前移动版斗地主连续手气卡机制的同行评审论文”，**不写世界无论文、没有相关研究、首次或原创超几何方法**。Qinghao正文与GitHub源码已足够证明既有相关作品存在。
