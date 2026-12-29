# V2.5.1 分支与控量检查

## 先定义需求，后写词

先在内存独立列出每个目标的来源、主件、相邻件、作用部位、配合或相对运动、可选与未知条件，以及一个应该挡住的反例。尽可能保留未参与调词的正例。每种机理单列。模型的三叉连接件、文献中的 T 形孔和另一种旋入弧槽不能被当成同义词。未确认的材料、尺寸、成型工艺或销售名称不能变成跨载体分支的门槛。专利原文可用于补词，不自动变成产品事实。

**内部检查，默认不把计划和脚本输出交给用户。** 先按 [意图规则](feature-coverage.md) 定义 features、目标和锚点，再写 query。不要把成式的 OR 两侧直接当作验收标准。使用最终单行式运行 `python -B -X utf8 scripts/query_intent_validator.py --strict -`，也可将最后的 - 换成获准的计划路径。严格模式沿用 V2.5 计划格式，输出中的 profile 标明计划格式。V2.4 无 policy 的旧计划仍可复核，回传 legacy，不计作新规则验收。无 Python 时手工检查下列每项并说明限制。

## 每条实际路径都要过关

- 严格模式按 products 区分产品和部件，多义词只在担任产品入口时要求领域限定。旧版无角色信息时保守提醒，由人复核。例：shed 可能是排水动作或织机梭口，modular enclosure 可能是电气机箱，table 可能指数据表，cabinet 可能是配电柜，stand、frame、case、pod 同样跨行业。多义名称在 TAC、CLMS 或 TACD 中需同一正向路径的两个物理语境组，如屋盖和墙体。标题可优先用准确短语。技术式中 case、stand、pod、modular enclosure 和本次明确加到 ambiguous 的名称即使出现在 TTL 也需语境。检查复数和截词。可以换成符合实际用途的复合短语如 "tablet stand"，或在同一路径同时限定平板和铰接结构（须有产品依据）。另一个 OR 分支不能代为补足。TTL:shed 仍可单用。外观查询的标题歧义只提醒人工筛图。机架上的 frame 作为部件处理。歧义词只用于检查入口，不作全局排除。将本次新发现的歧义词加到计划，勿自动记录客户资料或跨案带入旧关键词。
- 区分短截词风险和已知泛词。`port*` 可能匹配 `portion`。需要端口时优先 `(port OR ports)`，需要隔断时用 `partition*`，`part*` 本身仍包含泛词 `part`。前缀碰撞会写入 warnings，不能用有歧义的截词单独证明特定形态或充当唯一的区分词。有可靠配合特征时可保留并抽样，不自动重写原式。
- 不能把连接、插入、槽、孔、突起等泛词与指定形状混作同义入口。比如 H 形柱和相背两槽接收邻板边缘是两条可分别验证的路径。后一条不强求出现 H 形字样，但要求成组的槽位和夹持对象。也不能仅靠“柱＋槽”落入。关系必须出现在每个适用入口中，用 near 锁定不能放宽的词对。强词以产品动作或专利原句为依据。
- 主检与补查分层。core 走 product 整机或 local 产品内专项。supplement 走 mechanism 独立机构、classification 经核分类或同产品补查。description 单列 TACD。设计另用 design，类型 D。仅查通用机构时可直接交付该条作为用户唯一的首选式，内部仍按 mechanism 验收，不为凑层数添加整机主检。分类或形状直查、外观、原式原样执行等特殊任务遵循用户范围，无法使用严格技术计划时明示人工复核或剩余警告。
- 独立机构与分类路径不带整机产品名。每条要求物理结构或动作组合，优先在 CLMS 或 TAC 用紧词距。独立补查至少有一对带区分词的邻近关系，默认以 12 词为复核界线。其余关系按句式和正例决定距离。CLMS 也可用两条明确的结构短语同时锁定特征及配合对象，如 opposing grooves 与 panel edges。需复核短语是否真的表达目标配合，以及是否在同一权项。长距离确有必要时另开对照、记录回收与误入，不能为了过检删正例。分类路径每个代码都要有相关正例及官方定义，未找到时先用机构词。不要将裸分类加入主检。
- 标准、风险初筛、地图及查全中，两个以上 local 目标全部依赖同一批产品名时，至少为有跨载体意义的目标另建一个不带产品名的受控入口。机制用同一特征 ID，只把产品名放入 local 锚点或产品限定词。分类证据和无法覆盖的路径单列。用户限定本产品或只查一个精准配合时用 focused。明确要求合并时先分支严格检查，再用共同范围下的完整合并式做原有 targets、anchors、near 检查及最弱路径复核。不要用合并掩盖某支越界。

## 计划约定

policy.mode 为 standard、screen、focused、broad 或 map。products 列**所有**产品名原子，不含字段前缀，保留截词；纯机构时可为空。ambiguous 可补充其他歧义名。contexts 是语境方案任选，每组至少命中一词。goals 按每个特征写明 source 和 specific（从 1 开始的区分性组序号，整机或外观可为空）。所有 features 的组仍须满足。专项的 specific 至少一个。每个目标至少一组能区别实际结构，不把产品名、通用部件（如 post、panel）、普通安装词或分类号当成唯一识别依据。anchors 写独立确定的通过条件，不能只写产品名。目标不止一个时按原规则保留独立或协同关系。

以下为虚拟的跨载体配合检查。两个物理关系各带独立词距。

```json
{
  "features":{"F1":[["H-shaped","H section"],["post*","column*"],["panel*"],["edge*","adjoin*"]]},
  "policy":{"mode":"screen","products":["shed","modular enclosure"],"contexts":[[["roof*","gable*"],["wall*","sidewall*"]]],"goals":{"F1":{"source":"模拟示意图，H 形柱连接相邻板边","specific":[1]}}},
  "queries":[{"id":"B","route":"mechanism","tier":"supplement","authority":["US"],"types":["A","B"],"targets":[["F1"]],"anchors":[[["H-shaped","H section"],["post*","column*"],["panel*"]]],"near":[{"feature":"F1","pair":[1,2],"field":"CLMS","limit":6},{"feature":"F1","pair":[3,4],"field":"CLMS","limit":5}],"query":"AUTHORITY:US AND PATENT_TYPE:(A OR B) AND CLMS:(((\"H-shaped\" OR \"H section\") $W6 (post* OR column*)) AND (panel* $W5 (edge* OR adjoin*)))"}]
}
```

带斜杠的美国公开号按[文献号输入](search-audit.md)核对，分类号保留原有斜杠。分类补查在 policy.classes 中按完整键如 `CPC:E04B1/34321` 记录 publication（具体正例含种类码）、pin（该文献分类及相关结构定位）、relevant（人工已判 true）、definition（官方定义来源和适用理由）。脚本仅核对结构和所填记录，不能查验分类、独立设计目标的过程或语义真伪。

weakest 列出每式最多三条实际正向词组及词距，优先显示风险，再按区分词较少、路径较短排序。范围过滤和 NOT 右侧不提供正向特征。全部路径参与检查；超过展开上限时按分支拆检，不能把截断样本称作全量通过。检查是否仅凭一个普通配件就能命中。REVIEW 时修改条件或如实列出未解决的证据和取舍，不要篡改目标或删去用户范围。warnings 为建议核对项，不单独导致 REVIEW。处理建议时保留用户原式和修改理由。静态规则仅暴露可疑词组，正反例按 [离线回放](text-replay.md) 和 [结果复核](review-queue.md) 另查。
