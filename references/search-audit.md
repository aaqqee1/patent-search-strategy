# 执行记录与样本复核

只有实际执行、比较版本、审阅导出或用户要求验证才使用。普通构式不增加日志附件。内部以用户授权范围为限，未授权持久化的材料经标准输入处理。不要把凭据、未公开原文写入公共记录。受保护的原式单独留在获准环境，脱敏副本标明差异。

## 谁在申请

从已核种子分栏记录品牌、店铺、申请时主体、原载受让人、标准化当前受让人、发明人、转让双方，每个名字留原文、别名、角色、来源和对应日期。先核同名与更名，再以名字加目标机构交叉查，抽查不加机构的同主体结果，反查共同发明人、引证和相关申请。记录新增文献及其技术关系。没有种子时从技术分支起步，不强制加主体。名字相同、集团归并或登记受让均不自动证明当前权属。

[智慧芽字段表](https://help.patsnap.com/hc/en-us/articles/207448155-Can-I-manually-specify-which-field-I-want-to-search-in) 中 AN 为 Assignee Name，ANCS 为标准化当前受让人，IN / INS 为发明人 / 标准化发明人。申请时主体另核当前字段和原件。显式限制姓名的检索式按真实姓名补全，不将姓名当技术特征。

## 文献号输入

核对[美国公开文献编号](https://www.uspto.gov/patents/apply/applying-online/publication-number)及[种类码](https://www.uspto.gov/patents/search/authority-files/uspto-kind-codes)。导入公开文献、英文回放、分层去重、CPC 反查和分类证据核对都接受 US 2024/0123456 A1 这种写法。比较时转为 US20240123456A1，保留前导零和种类码。A1 和 A9 分开计，不用申请号或同族号合并文献。原始输入另留在获准的记录中。

带斜杠时只支持 US、四位年份（2001 年起）、七位非零流水号和 A1、A2、A9、P1、P4 或 P9。缺位、种类码缺失、申请号、多文献拼接及其他斜杠形式需人工核实，不能直接删杠、补零或猜码。此处仅作格式识别，不判断文献是否存在。CPC 和 IPC 符号中的斜杠保持原状。

## 哪些变化有证据

- 每个分支固定正例、反例、边界样本，记录完整公开号及种类、来源、判断位置及理由。正例含目标关系，反例仅同名或同部件但无目标关系，边界例可能是相邻应用或证据不足。单列训练与留出样本。没有真实对照组时用空数组，假想例只能查逻辑。
- 成功命中、确认未命中、未判分别列示。关注正例流失、反例进入、边界待审，边界不计正/反。收窄后复核差集，按原因回退或补查。只报已判样本的分子分母，分母为零时不可评估。不同平台、分支、地域、状态、数据库快照、去重或同族口径分开。只有对照变量不同才比较，筛选条件变化单列影响。
- 按来源逐项说明发现、全文、法律事件、关联申请、附图、分页的实测能力与不足。检索工具返回某号全文不能证明批量检索可用。失败、超时、未执行和成功零命中分开。用户指定原样执行时不得暗改过滤。
- 可复算的文献级导出用 `python -B -X utf8 scripts/search_audit.py FILE.json`，亦可传 `-`。不支持的文献号、同族口径、仅有汇总数或不可比版本按上述规则人工复核。完整文献号不含家族折叠，`ids` 列出本轮每条取回记录，完整且去重、总数相符才可写 `complete=true`。脚本按成功顺序计算观察到的并集、首次出现和相对上次成功的正例流失。未取全的缺席只报未知，不能把首次出现当成新增相关。样本标签与过滤口径须人工核实。
- `original` 逐字保存用户原式，无则 null，`baseline` 保存首次基准。`submitted` 为实际提交的完整字符串或参数对象，`filters` 包括界面条件。失败或结果不确定保留提交事实及错误，计数 null。未提交另给 `proposal`，时间和提交为 null。示例均为模拟数据。

```json
{"branch":"F1","scope":"US publication, kind retained","platform":"mock","snapshot":"offline-1","capability":"document IDs only","limits":"synthetic","original":null,"baseline":"TAC:ladder*","controls":[{"id":"US00000001B2","label":"positive","source":"demo fig 2","reason":"pivoting ladder"},{"id":"US00000002B2","label":"negative","source":"demo fig 3","reason":"fixed"},{"id":"US00000003B2","label":"boundary","source":"demo p4","reason":"hinge obscured"}],"runs":[{"id":"Q1","submitted":"TAC:ladder*","time":"2026-01-01T10:00:00Z","filters":"US","reason":"无改动","notes":"all pages","status":"success","hits":1,"retrieved":1,"reviewed":1,"ids":["US00000001B2"],"complete":true}]}
```
