# 智慧芽检索式构建与核验

适用于智慧芽网页检索表达式。原规则整理于 2026-11-13，常用字段补核于 2026-12-14。平台行为会变化：交付时对照当前官方帮助或实际界面核验用到的字段；接口调用另读实时工具契约，不能将 API 参数、OPS CQL 或 Google Patents 语法直接复制到网页检索框。

## 最小字段与运算规则

| 写法 | 用途及注意点 |
|---|---|
| `AUTHORITY:(US)` | 美国文献机关范围；不是美国申请人国籍或全球同族成员范围 |
| `PATENT_TYPE:(A OR B)`、`PATENT_TYPE:D` | 发明申请及授权、外观。按用户选择使用，区分文献类型和种类代码 |
| `SIMPLE_LEGAL_STATUS:1` | 用户明确只要有效时使用，区分申请中和授权有效。平台简化状态不能代替逐件法律核查 |
| `AN:`、`ANCS:`、`IN:`、`INS:` | 受让人姓名、标准化当前受让人、发明人、标准化发明人。详见 [主体反查](search-audit.md) |
| `TTL:`、`IPC:`、`CPC:`、`LOC:`、`UPC:` | 标题、国际分类、合作分类、洛迦诺、美国分类。用实际词或核实的分类号补全 |
| `$Wn`、`$WS` | 前者以正整数替代 n 表示无序词距，后者为平台指定 99 词范围。用于文本词项，优先按配合关系选择，避免过窄 |
| `TAC:(...)` | 标题、摘要、权利要求；适合先控制主题相关性 |
| `TACD:(...)` | 增加说明书；适合补查隐藏机构和替代措辞，也更易命中背景介绍 |
| `AND`、`OR`、`NOT` | 必要条件交集、替代表达并集和排除；用括号明确作用域 |
| `"多词短语"` | 限定短语；同时考虑连字符、词序及专利中的替代表达 |
| `articulat*` | 文本词根截断示例；注意词干设置及过短词根的噪声 |

上述字段/运算参考 [Searching in Patsnap 101](https://help.patsnap.com/hc/en-us/articles/212268765-Searching-in-Patsnap-101)。官方示例是语法依据，不能证明本次查询已被平台接受或具有足够召回。

分类号先核对 CPC 或 IPC 官方定义，再使用当前智慧芽字段检索器生成/确认表达式。官方 [FAQ 第198问](https://help.patsnap.com/hc/en-us/articles/22499425426717-FAQ) 说明分类号不使用通配符，输入上位分类可覆盖下级。不要机械生成 `F16B*` 之类分类截断。若当前界面行为不同，以实际核验结果为准并说明。

位置/邻近运算、日期范围、法律状态和同族字段仅在用到时查官方说明；不凭其他数据库经验猜符号。未能确认的高级语法，改用已确认的布尔字段组合或说明界面筛选步骤。

补充依据见 [字段表](https://help.patsnap.com/hc/en-us/articles/207448155-Can-I-manually-specify-which-field-I-want-to-search-in)、[类型代码说明](https://open.patsnap.com/devportal/api-reference/search/patent/query/v2)、[简化法律状态](https://help.patsnap.com/hc/en-us/articles/115005282709-Simple-Legal-Status-Legal-Status-Legal-Event-Search-Guide)。API 代码表仅辅助核对值的含义，网页用法以检索帮助或界面为准。

## 按分支选词和字段

每个分支先写清纳入范围，再选择足以限定该范围的正向技术条件。整机库可共用产品概念；跨行业机构补查用部件、连接关系或功能限定自己的范围。合并时将对应条件留在各自分支内，美国机关等真正共同的条件才提到并集之外。

| 入口 | 选法 | 例子 |
|---|---|---|
| 区分度高的词 | 用技术称谓或明确短语，可先在 TAC 查并按需要补查 TACD | `"scissor jack"`、`"scissors jack"` |
| 依赖上下文的词 | 加部件关系、作用或已核验的分类条件。分类和其他技术条件可作为替代路径 | `"lifting mechanism"` 结合交叉连杆与丝杆等结构词 |
| 分类补查 | 优先核对官方定义和已有相关文献的分类。足够专用的分类可独立补查，宽分类结合上下文 | 已确认相关文献采用其他产品叫法时，用其分类补查同类结构 |

同一分支可 OR 合并高区分度词、依赖上下文的组合和适用的分类入口。检索关系可先用布尔组合。若词语散落在背景说明而产生噪声，再缩小字段，或使用当前平台已核验的邻近运算。距离和字段选择根据样本调整。只有图片或只有构建请求时，可直接交付主式和必要补式，按需用一句话注明每条式子的范围。

逻辑示意（不是可执行检索式）：

```text
总库 = 共同范围 AND (产品分支 OR 机构分支一 OR 机构分支二 OR 分类补充分支)
```

在最终答案中用完整字段、词组和括号替换示意内容。每个可复制的查询独占一个 `text` 代码块，块内只放一行完整表达式。

- 引号外的换行、制表符和连续空白压成一个普通空格。去掉行首行尾空格、字段冒号两侧及括号内侧的多余空格，写成 `TAC:(...)`。布尔运算符 `AND`、`OR`、`NOT` 之间及与相邻表达式之间只留一个普通空格，其他字段语法所需的空格照常保留。
- 保留引号内的短语、ASCII 引号和括号、字段、词组、运算符及原有布尔作用域。压缩排版时不要合并词项、改写查询逻辑或省略分支。
- 主式、合并式、补充式和可执行的分类号式均用单行。界面可随宽度折行，文本不插入硬换行。标题及说明放在块外，块内不加入编号或占位符。用户原式及实际提交原文按原格式存档或逐字引用。

单个语法示例，仅说明局部机构分支，不是经验证的产品检索方案：

```text
AUTHORITY:(US) AND TACD:(("support arm" OR "articulated arm") AND (spring OR counterbalanc*))
```

这个分支含相邻用途支臂，不能把其全部结果当成平板支架产品专利。词在同一字段共同出现也不证明结构关系已被公开，仍需阅读筛选。

## 合并与质量控制

1. 列出本次应覆盖的分支，与用户重点逐项对应。明确合并范围；跨行业机制并集通常比整机库更宽。
2. 将共同地区等条件放在整个 OR 并集之外，或在每个分支等价重复。不能让后续 OR 分支绕过地区限制。
3. 在最终复制块逐条检查单行、空格、括号、引号、空分支、拼写、字段和运算符；确认合并没有把 OR 改成 AND，也没有漏掉某个分支。静态检查不能代替平台解析验证。
4. 不为追求短式删掉必要同义词。平台长度受限时保留分支、说明分次执行及结果取并集的方法，不交付语法被截断的长式。
5. 除非用户明确要比较，不额外输出其他平台语法。

## 单行格式与静态检查

对每条新建或修改后交付的智慧芽式，能运行本地 Python 时优先实际使用下列脚本。以技能目录为工作目录，使用可用的 Python 3.10+，每次只输入一条 UTF-8 纯文本式，stdin 或文件路径均可。示例中的路径为工作区内独立副本。避免 shell 对 $ 和引号做插值，Windows 使用无 BOM UTF-8 或读取文件。输出到独立文件时勿覆盖原始记录。

```bash
python -B scripts/query_formatter.py draft.txt --output copy.txt
python -B scripts/query_validator.py copy.txt --authority US --type A --type B
```

- 格式器只规范引号外间距，对比处理前后词元序列。引号内硬换行、转义歧义或残缺引号会拒绝，须核实原文。检查退出状态再用输出，勿将脚本文字混入检索式。用户只要求排版时不增删字段或更改逻辑，原式另存。
- 校验器检查上表常用显式字段、括号、引号、单行、AND/OR/二元 NOT、文本字段内 $Wn 和 $WS 以及分类通配符。不同运算同层混用需明确分组。地区和类型按该式应覆盖的完整集合传参。重复 --type A --type B 时两类都须出现且可达，外观单查用 --type D，明确仅有效加 --active。只要求允许集合的子集时可加 --allow-subset，不用来掩盖遗漏。检查正向路径的共同限制及同一文献机关、类型、简化状态的显式互斥条件。支持二元 NOT，文字与分类作为未知，不推断字段间业务关系。多个地区和类型分别核对集合，若逐地区要求特定类型组合，另逐支复核。技术意图另见 [特征与分支](feature-coverage.md)。
- STATIC OK 仅表示通过本地子集检查。REVIEW 时排查原因。日期、扩展字段、高级位置语法等超出子集时核对官方原文并人工复核，不能为了通过脚本删除有效条件。无 Python 时同样逐条人工检查，如实记录验证级别。
- 执行与版本比较另见 [查询记录和效果评估](search-validation.md)，地图另见 [建库](patent-landscape.md)。

## 方法参考

- [Patsnap 分支检索与验证](https://github.com/patsnap/skills/blob/main/open-platform/search-patents-ip/SKILL.md)及[检索式方法](https://github.com/patsnap/skills/blob/main/open-platform/create-patent-landscape-overview-ip/references/query-and-taxonomy-methodology.md)：分支字段、已知相关文献、排除边界及查询版本记录。
- [Patsnap 地图打标](https://github.com/patsnap/skills/blob/main/open-platform/tag-patent-search-results-ip/SKILL.md)：以证据复核技术标签，保留关键词规则命中。
- [Patsnap 高级检索执行](https://github.com/patsnap/skills/blob/main/open-platform/run-advanced-patent-query-ip/SKILL.md)：保留原式及实际执行条件。
- [EPO 检索策略](https://www.epo.org/en/learning/learning-resources-profile/business-and-ip-managers/best-search-matters/search-strategies)：根据结果迭代关键词、分类和相邻领域。

这些链接是方法与语法来源，不是本次产品检索的命中证据。
