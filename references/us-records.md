# 美国文献、审查档案与状态复核

按请求查对应项，限制材料时只读获准材料并标日期和缺口。构建式、平台“只看有效”筛选、单纯拆解指定旧文本都不自动触发全套核验。默认不保存案件，不产生外部写入。

## 先确认能取得什么

按来源与任务分别检查全文、检索、案卷、费用、转让、程序、图纸。使用环境中的合适连接器或官方入口，先看当次接口说明、权限和可读字段。仅在授权的查询中，以公开目标号或首次实际请求做只读测试，记录日期、入口、请求类别、实际返回字段、ID、范围、分页及错误。登录页、HTTP 200 空壳、错误页、无权、限流和字段缺失均不能记成功零命中。仅查到一个公开号不证明搜索接口可用。未测试写未测试。不要记录密钥，不为测试额外购买、重复提交收费请求或发送产品内部资料。接口变更先查 [ODP](https://data.uspto.gov/) 当期目录和权限，[PatentsView 迁移通知](https://www.uspto.gov/subscription-center/2026/patentsview-migrating-uspto-open-data-portal-march-20) 不能代表此刻可用性。若 API 受限，改查合法可读官方原文或已有副本，仍缺则保留缺口。

使用 Patent Connector 时先查 `server_info` 的 uspto 条目，以当次可用工具、授权与真实响应为准。技术文献可用 search_patents、get_claims、get_patent_documents；关联案用 get_continuity；档案用 get_prosecution_timeline、get_office_action_text；法律事件用 get_register_events、get_legal_status、get_patent_term；转让用 get_assignments；程序用 search_ptab_proceedings、get_ptab_proceeding。仅列出能力、服务未配置或资料为推算时均不能视为取得官方证据。工具变动改查官方原件。

## 一件一行，按问题查来源

1. **发现和版本**。从 [Patent Public Search](https://www.uspto.gov/patents/search) 取公开或授权原件。完整文献号及种类、申请号、申请日、公开日、授权日、权项版本、评估日、取证日分别记。A1 只说明该版已公开，不能单独判定仍待审。外观记录各实施例及视图约定。
2. **关联申请和审查**。用 [Patent Center](https://patentcenter.uspto.gov/) 或 ODP Patent File Wrapper 按申请号向上、向下查，记录子案→母案、类型、定位、来源和未查项。区分继续、分案、部分继续、国家阶段与再颁，见 [MPEP §201](https://www.uspto.gov/web/offices/pac/mpep/s201.html)。逐件建行，不继承母案的状态、权项或全部日期。CIP 对本次特征另核原始支持。再颁申请和已再颁文本分开。按日排列审查意见、答复、修订、授权、更正、复审和后续证书，保留原文位置，说明哪些权项号或限定变了。未看到档案不能断言没有修订。
3. **有效性筛选**。分平台标签、官方事件、评估日仍待确认的事项三栏。核实授权、期限基础、调整或延长、期限放弃声明、适用的[维持费及恢复事件](https://www.uspto.gov/patents/basics/manage)，再查 [PTAB 记录](https://data.uspto.gov/ptab/trials/proceedings)、后续证书或相关法院文件。程序启动、裁决、上诉、证书和生效时点分开。外观与植物不做维持费推断。仅有效的结果中将待核件另列，未核件不混入已确认清单，明确范围与截至日。现有技术检索不据此排除历史公开。
4. **转让与主体**。经 [USPTO 转让指引](https://www.uspto.gov/patents/maintain/patents-assignments-change-search-ownership) 查 Assignment Center 或当期 ODP 记录。按申请号与专利号复核受影响资产，逐笔列双方、文书类型、签署与登记日期、卷页或登记号、原件、断点。更名、担保、解除和转让分别记。按 [MPEP §317](https://www.uspto.gov/web/offices/pac/mpep/s317.html) 区分登记事实与权属判断。无记录不等于未转让。
5. **冲突**。先统一文献号、字段含义、同一事件和截至时点，再列原始值、各自来源、事件日、核查日、差异原因、下一步。官方直接记录支撑对应事件，聚合库用于发现。不同快照不能自动互相覆盖。关键冲突未解时保留候选、标待核，不确认有效、失效或低风险。权属缺口与技术对应分开。

方法借鉴 [ECC 对 USPTO 数据源的分工](https://github.com/affaan-m/ECC/blob/88e768f5966094ce7ee163d205ce61c0a566ae31/skills/scientific-db-uspto-database/SKILL.md)，按上述官方入口动态核验。
