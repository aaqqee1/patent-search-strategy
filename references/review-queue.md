# 实际导出后的分层差集与复核

同一目标、同一平台快照、同一资格范围和筛选设置、同一计数单位才可计算差集。技术与外观分开，独立版本保留完整公开号及种类码。美国公开号写法见[文献号输入](search-audit.md)。每个目标单独评判，同一件在不同机构方向可能有不同标签。先用 [执行记录](search-audit.md) 留存原式、提交式、改动和限制，用同一个运行 ID 关联本表。

1. `core` 先审主检与同目标的专门结构式。已审原件继续保留其他路径的命中来源。
2. `supplement` 单独跑跨载体与经核分类的补查。取回后只排入相对第一层的净增文献。同一层多支先取并集，重合只读一次。不要在检索前用行业词作全局 NOT。
3. `description` 按缺口启用说明书，复核相对前两层的净增。未运行的层不提供导出，也不记零命中。结果截断时只能做暂定差集。失去正例要反查字段、词距、版本、家族折叠、过滤与分页。

调用 `python -B -X utf8 scripts/review_queue.py -`，也可将 `-` 换成 UTF-8 JSON 路径。下例是模拟数据。

```json
{
  "platform":"mock","snapshot":"sample-1","scope":"US utility",
  "filters":"same dates, status and language, ungrouped",
  "target":"two panel edges held by a profiled upright",
  "comparable":true,"unit":"publication","budget":1,
  "positives":["US00000001B2","US00000004B2"],
  "families":{"US00000001B2":"F","US00000002A1":"F"},
  "labels":{"US00000001B2":"relevant","US00000002A1":"wrong_mechanism","US00000003B2":"cross_industry","US00000004B2":"relevant"},
  "runs":[
    {"id":"A","bucket":"core","complete":true,"hits":1,"ids":["US00000001B2"]},
    {"id":"B","bucket":"supplement","complete":true,"hits":3,"ids":["US00000001B2","US00000002A1","US00000003B2"]},
    {"id":"C","bucket":"description","complete":true,"hits":2,"ids":["US00000003B2","US00000004B2"]}
  ]
}
```

只输入有真实返回的成功轮次。若用户仅查独立机构，首轮即为该目标的阅读基线，在本表记 core，检索计划仍用 mechanism 与 supplement。不要为运行脚本虚构整机结果。各轮默认继承顶层口径，口径变化分开提交。未取全写 `complete:false`，总量未知写 `hits:null`。若本应运行的分支失败或尚未执行，在日志披露，不能以其余导出的完整性代表整个方案。按原始英文文献或授权数据的实际标注输入，不能从标题自动推断相关性。可选 positives、labels、families 及 budget。正例和判断依据另留在原记录。

- `layers.*.queue` 为本层阅读次序，同族不同版本只推后。示例 B 先读 03 再读 02，C 只增 04。`sources` 保存每个公开号的全部来源。单支净量均对照更早层，不能将同层单支相加。`net.exact` 只表示导出范围内差集是否完整。前层不完整时 `new_relevant` 为 null，待复核项列入 `provisional_new_relevant`。
- `branches.*.quality` 看原分支，`layers.*.quality` 看净增，`layers.*.cumulative` 看累计结果。逐项呈现四个量，禁止合成质量总分。① positives 为找到的已知正例 / 可判断正例，截断缺席计 unknown。② cross_industry 为跨行业误入 / 已判。③ wrong_mechanism 为同业但机构不符 / 已判。这两类与 relevant 互斥，技术上相关的跨载体文献标 relevant。未标或 unknown 不进入分母。④ new_relevant 为相对前层新增的已判相关公开号清单，报告数量、已判和未判。分母为零时比例为 null。统计只用于所列样本，不能推算全库。
- 可按人工能力设定每支和每层的阅读预算 budget（公开号数）。超预算提示比较差集、检查噪声后收窄或拆批，脚本不删记录。未知总量时即使没有警示也不能断言未超预算。同族字段只排序，不用公开号预算代替家族预算。
