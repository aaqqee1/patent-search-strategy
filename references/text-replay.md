# 英文文献离线回放

已获得可用的完整英文样本时，用 `scripts/text_replay.py` 比较同一技术方向的候选式。输出仅表示这批输入在简化匹配规则下的表现。智慧芽是否接受、实际全库命中量、实际去重净增量和平台查全率均不能据此填写。平台运行记录及实际样本另走 [执行复算](search-audit.md)。

## 输入

在技能目录用 `python -B -X utf8 scripts/text_replay.py -` 读取 UTF-8 标准输入，或将最后的 `-` 换成授权的本地 JSON 文件名。默认不写文件。以下为虚构文献。

```json
{
  "documents":[
    {"id":"US00000001B2","authority":"US","patent_type":"B","label":"positive","title":"Garden shed","abstract":"Roof and panels","claims":["An H-shaped column grips the edges of adjoining wall panels."],"description":""},
    {"id":"US00000002B2","authority":"US","patent_type":"B","label":"negative","title":"Controller","abstract":"","claims":[],"description":"An H-shaped column near a panel."},
    {"id":"US00000003B2","authority":"US","patent_type":"B","label":"boundary","title":"Partition"}
  ],
  "queries":[
    {"id":"base","query":"AUTHORITY:US AND TACD:((\"H-shaped\" OR \"H profile\") $W8 panel*)"},
    {"id":"narrow","query":"AUTHORITY:US AND TAC:((\"H-shaped\" OR \"H profile\") $W8 panel*)","variable":"field","reason":"检查删除说明书后的流失"},
    {"id":"short","query":"AUTHORITY:US AND TACD:((\"H-shaped\" OR \"H profile\") $W3 panel*)","variable":"distance","reason":"检查词距缩短造成的误伤"}
  ]
}
```

- `id` 使用含文献种类码的完整公开号，按文献版本去重。美国公开号写法见[文献号输入](search-audit.md)。先独立标注本分支的 positive、negative、boundary，未判默认 unknown。各标签的依据及留出样本在评估记录中单列，按技术目标分别跑。
- 文本字段为字符串或字符串数组。每项权利要求、段落可各作一段，避免邻近跨项。留空缺失或 null 表示未知。仅在确认字段内容为空时传空字符串或空数组。用节选时只在节选范围内作判断。
- 范围元数据为 `authority`、`patent_type`、`simple_legal_status` 字符串。分类 `cpc`、`ipc`、`loc`、`upc` 使用代码字符串数组，按原样精确匹配。预先提供核实的上位符号才能测试层级，缺分类或不完整时省略该字段。不要从公开号推导平台文献类型或法律状态。
- 第一条是离线基准，其余逐条附 reason 并与首条比较。推荐一次仅改一个条件。可指定 variable 为 field 或 distance，校验是否只变动文本字段或只变动词距。多处同类改动仍需人工确认。新增语境等复杂变动统一报告 other，原样报告 same。日志保留用户原式及各建议版本，未提交的建议式不可记作已执行。

## 解读

每版列出 matched、missed 和 unknown。缺字段时只有布尔逻辑已可确定真假的项才判定。controls 按标签分组，diff 单列确认新增、移除、正例流失及反例进出。任一版不确定的记录归入 uncertain，不计为流失或新增。对每条流失正例核对原句，回退或另设补查。复核新增反例后再决定是否采用。样本标签 unknown 与文本判定 unknown 分开。

词元按英文字母及数字转小写，标点和连字符作边界。支持单词、连续短语、词尾星号及显式布尔组合。TTL 看标题，CLMS 看提供的权项文本，TAC 加标题和摘要，TACD 再加说明书。AND 可跨字段，二元 NOT 表示左侧排除右侧。$Wn 是同一段中无序、不重叠的两个词或短语，取最近端词位置差，紧邻算 1，$WS 按 99 近似。两侧可为同义 OR 组。其他邻近嵌套、主体字段和复杂通配符不支持，遇到 REVIEW 手工复核。平台的词干、自动扩展、翻译、真实分词和排序可能不同。
