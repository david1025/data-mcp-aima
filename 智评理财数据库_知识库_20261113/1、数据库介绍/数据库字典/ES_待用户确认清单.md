# ES 数据字典 - 待用户确认补充清单

> **版本**：v1.1
> **创建日期**：2026-07-02
> **最后更新**：2026-09-20（引用修正：规范引用「§五 参考文档类豁免」改为「§2.2 适用范围」；此前为 2026-08-26）
> **版本管理**：参考类文档，历史变更不单独分离（依《知识库_文档版本管理规范》§2.2 适用范围：参考类文档豁免）
> **关联主文档**：[ES评价数据库_字典.md](ES评价数据库_字典.md)
> **状态**：✅ **30/30 全部已确认完成（2026-07-02）**，本清单为历史记录

---

## 📝 以下内容需要您确认或补充

### 一、字段含义不明确（需要解释业务含义）

| #  | 英文字段                                                                        | 所在索引          | 问题                                                                                                                 |
| -- | ------------------------------------------------------------------------------- | ----------------- | -------------------------------------------------------------------------------------------------------------------- |
| 1  | **feeBasis1-6**                                                           | evaluates_fee     | 这 6 个字段各自对应的浮动费率触发条件具体是什么？如何区分"阶梯费率"和"单一费率"？                                    |
| 2  | **feeMethod1-6**                                                          | evaluates_fee     | 浮动费率的具体计算方法？"按超额部分收取"、"按全部收取"等之间的区别？                                                 |
| 3  | **feeRate1-6**                                                            | evaluates_fee     | 浮动费率比例的范围？feeRate1And2And3 是三个的**简单求和**还是**加权求和**？                              |
| 4  | **feeRateCap1-4**                                                         | evaluates_fee     | 浮动费率上限的含义？例如 feeRateCap1=2.0 是表示"费率不超 2% /年"还是"费率不超 2% /笔"？                              |
| 5  | **customerType**                                                          | evaluates         | 客户类型编码规则？（目前看到 8.0/1.0/2.0，具体对应个人/机构/合格投资者？）                                           |
| 6  | **termType / termCategory / termNatureCategory**                          | evaluates         | 三个期限相关分类的层级关系？termType="6-12个月"、termCategory="短期"、termNatureCategory="固定期限"之间的关联？      |
| 7  | **isMultiShare**                                                          | evaluates         | 取值为 float 型（1.0/0.0），与 isInitialShare 是并列关系还是从属关系？                                               |
| 8  | **actualRaisingScale**                                                    | evaluates         | 实际募集规模的单位确认，实际看到的是 50000000.0，是元还是万元？                                                      |
| 9  | **scaleOneMonthAgo / scaleChangeRate**                                    | evaluates         | 规模变动率计算公式是什么？一天前的规模 vs 一个月前的规模？变动率 = (最新 - 一个月前) / 一个月前 × 100%？            |
| 10 | **rawLatestAccumulatedNav** vs **interpolatedLatestAccumulatedNav** | evaluates         | 原始累计净值和插值累计净值的区别？插值是用什么算法（线性/指数）？                                                    |
| 11 | **investmentManagerHighestEducation**                                     | evaluates_manager | 最高学历的标准值列表？（博士/硕士/本科/其他）                                                                        |
| 12 | **investmentManagerTenure**                                               | evaluates_manager | 任职时间单位是什么？（天/月/年）                                                                                     |
| 13 | **purchaseFrequencyDays / redemptionFrequencyDays**                       | evaluates_trade   | 取值如"不开放申购"——这是一个文本字符串，不像数值。这个字段的编码规则？                                             |
| 14 | **peerSameTermAvgBenchmark / peerSameTermP25Benchmark**                   | evaluates         | 同类同期限产品的平均/前25%的业绩比较基准——指同一个投资类型 + 同一期限范围的产品？还是同一产品类型 + 同一开放类型？ |
| 15 | **score 的取值范围**                                                      | evaluates_score   | 所有 `*Score` 字段范围是否都是 0-100（连续值）？还是 0-100（离散值，可能有步长）？                                 |

### 二、数据单位不明确

| #  | 字段                                              | 推断单位  | 待确认                                                      |
| -- | ------------------------------------------------- | --------- | ----------------------------------------------------------- |
| 16 | 所有业绩指标（年化收益率、最大回撤、夏普比率等）  | %、绝对值 | ✅ 年化收益率 1.2921 表示 1.2921%？或是 1.2921（即 129%）？ |
| 17 | actualRaisingScale                                | 元        | ✅ 是否确实是元？还是万元/亿元？                            |
| 18 | minHoldingShare / minRedemptionShare              | 份        | ✅ 还是其他单位？                                           |
| 19 | all fee fields (salesFee/fixedManagementFee etc.) | % 每年    | ✅ 确认费率单位为年化百分比                                 |
| 20 | investmentManagerTenure                           | 天/月/年  | ✅                                                          |
| 21 | drawdownDays / recoveryDays / belowNavDays        | 天        | ✅                                                          |

### 三、动态字段的含义判断

| #  | 涉及索引                  | 问题                                                                                                                           |
| -- | ------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| 22 | evaluates_performance     | `_score` 后缀字段（如 `1m_annualizedReturn_score`）的评分范围？计算公式？                                                  |
| 23 | evaluates_peer            | peer_beatCount 和 peer_beatRate 的区别？beatCount 是跑赢次数（同类产品中有几个被跑赢）？beatRate 是跑赢比例（次数/总同类数）？ |
| 24 | evaluates_peer            | peerSameTerm vs peer 的区别？peerSameTerm 是否多了一步"同期限匹配"？                                                           |
| 25 | evaluates_drawdown_detail | drawdownCount 和 belowNavDrawdownCount 是两个指标还是一样的？前者是"回撤次数"、后者是"破净回撤次数"？                          |
| 26 | evaluates_drawdown_detail | reachBenchmarkRate 和 excessReturnRate 的区别？前者是"触及业绩比较基准"，后者是"超额收益"——两者含义不同？                    |
| 27 | evaluates_prediction      | _rank 和 _peerRank 的区别？前者是"全市场排名"，后者是"同类排名"（类似 MySQL 的 ranking_of_same_type）？                        |

### 四、数据缺失情况确认

| #  | 涉及索引                                                                    | 观察                                                                                                                                      | 确认 |
| -- | --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ---- |
| 28 | evaluates_manager                                                           | investmentManager1/2/3 三个字段中大量为 null（某个样本只有 1 个经理，2 和 3 为空）。这说明有些产品可能没有 3 个经理，或者数据抽取不完整？ | ✅   |
| 29 | evaluates_manager / evaluates_score / evaluates_peer / evaluates_prediction | 这 4 个索引文档数比主索引少 ~7,300（85,700 vs 93,000），缺失的是哪些产品？为什么没有评分/对比/预测数据？                                  | ✅   |
| 30 | evaluates_drawdown_detail                                                   | observation 中大量字段为 0.0（如 "近7天回撤次数=0"），是确实没有回撤还是数据未填充？                                                      | ✅   |

---

## 📋 批注区（供用户填写）

您可以直接在下方的表格中标注答复，或另开文档：

| 编号 | 答复                                                                                                                                                                                                                                                                                                       |
| ---- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1    | feeBasis是指浮动费率的收费基础，也就是浮动费率在什么范围内进行收取，最多可以对应6个情景                                                                                                                                                                                                                    |
| 2    | feeMethod是指浮动费率的收费方式，也就是浮动费率是按照全部资产的比例收取，还是按照超额收益金额的比例收取                                                                                                                                                                                                    |
| 3    | feeRate是指浮动费率收取的比例范围，应该是从0到100之间，保存的时候去掉了百分号，输出的时候字段名称需要加上百分号。feeRate1And2And3 是三个的**简单求和**                                                                                                                                               |
| 4    | 费率上限，是指浮动费率最高的收取比例。例如 feeRateCap1=2.0 是表示"费率不超 2% /年"                                                                                                                                                                                                                         |
| 5    | 客户类型，是销售对象现在对应的字典值，不用深究，后续也不应该对外导出                                                                                                                                                                                                                                       |
| 6    | 这三个字段是相互独立的，没有任何关系                                                                                                                                                                                                                                                                       |
| 7    | isMultiShare，是是否多份额的判断，和isInitialShare（即是否初始份额）的判断，两个相互独立                                                                                                                                                                                                                   |
| 8    | actualRaisingScale，单位是元                                                                                                                                                                                                                                                                               |
| 9    | 规模变动率的公式，是(最新 - 一个月前) / 一个月前 × 100%                                                                                                                                                                                                                                                   |
| 10   | 原始累计净值是产品自己披露的累计净值，插值累计净值，使用的是线性插值的方式计算的累计净值                                                                                                                                                                                                                   |
| 11   | 最高学历的优先级是优先博士，其次硕士，然后本科，最后其他                                                                                                                                                                                                                                                   |
| 12   | 任职时间单位是天                                                                                                                                                                                                                                                                                           |
| 13   | **purchaseFrequencyDays / redemptionFrequencyDays**，本意是申购频率/赎回频率，结果是对应间隔的天数，<br />不开放申购的意思是不存在申购这件事情。不开放赎回也是，没有主动赎回的情况。                                                                                                                 |
| 14   | 同类同期限产品的平均/前25%的业绩比较基准，指的是满足“同类同期限产品类型”这个字段相同的产品，业绩比较基准的平均值，以及相应的前25%分位数                                                                                                                                                                  |
| 15   | 所有scroe分数的结果是0-100范围内，存在两位小数的离散值，没有规定步长                                                                                                                                                                                                                                       |
| 16   | 关于业绩指标的单位问题，这里需要注意下，在mysql环境里，只有收益率乘以了100，其他指标全部没有乘以100，<br />在ES里面，收益率、最大回撤、波动率、下行波动率是乘以100的结果，其他是没有乘以100。                                                                                                              |
| 17   | actualRaisingScale，单位是元                                                                                                                                                                                                                                                                               |
| 18   | minHoldingShare / minRedemptionShare，单位是份，份额的份                                                                                                                                                                                                                                                   |
| 19   | all fee fields (salesFee/fixedManagementFee etc.)，单位是乘以100的结果                                                                                                                                                                                                                                     |
| 20   | investmentManagerTenure，单位是天                                                                                                                                                                                                                                                                          |
| 21   | rawdownDays / recoveryDays / belowNavDays，单位是天                                                                                                                                                                                                                                                        |
| 22   | evaluates_performanc，`_score` 后缀字段（如 `1m_annualizedReturn_score`）是指对应的评分结果                                                                                                                                                                                                            |
| 23   | peer_beatCount是同类击败数量，也就是这个产品在同类产品中打败了多少的产品。peer_beatRate，是同类击败比率，<br />也就是同类击败数量除以（总产品数 - 与当前产品排名相同的所有产品数量)，这里的总产品数是指有效产品数，<br />例如同类产品结果是1，2，2，3，3，4，那么得分3的产品击败数量是1，击败比率是1/4=25% |
| 24   | peerSameTerm vs peer 的区别：peerSameTerm是字段“同类同期限产品类型"相同的产品，”peer“是字段”同类产品类型“相同的产品                                                                                                                                                                                   |
| 25   | drawdownCount 和 belowNavDrawdownCount不一样，前者是"回撤次数"、后者是"破净回撤次数"                                                                                                                                                                                                                       |
| 26   | reachBenchmarkRate 和 excessReturnRate 的区别：前者是"达到业绩比较基准下限比率"，后者是"超过业绩比较基准上限比率"                                                                                                                                                                                          |
| 27   | _rank 和 _peerRank 的区别：前者是"全市场排名"，后者是"同类排名"                                                                                                                                                                                                                                            |
| 28   | investmentManager1/2/3 三个字段中大量为 null（某个样本只有 1 个经理，2 和 3 为空）。这说明有些产品要么没有记录的产品经理，要么只有1个产品经理，很少有3个产品经理的情况                                                                                                                                     |
| 29   | 这 4 个索引文档数比主索引少 ~7,300（85,700 vs 93,000），这是因为我们现在只对满足条件的产品进行评价，部分产品数据缺失，就不进行评价了。                                                                                                                                                                     |
| 30   | observation 中大量字段为 0.0（如 "近7天回撤次数=0"），是确实没有回撤                                                                                                                                                                                                                                       |

---

**✅ 全部 30 项已于 2026-07-02 确认完成**。已纳入 [ES评价数据库_字典.md](ES评价数据库_字典.md) 第 6、7、8、9 节，包括：

- **数值单位约定**：ES ×100 vs MySQL 小数（业绩指标 + 费率）
- **费率字段含义**：feeBasis / feeMethod / feeRate / feeRateCap
- **净值字段**：原始 vs 线性插值
- **同类对比字段**：peer_beatCount vs peer_beatRate
- **回撤明细字段**：drawdownCount vs belowNavDrawdownCount
- **业绩预测字段**：_rank vs _peerRank
- **数据缺失原因**：评价条件 + 经理数量

如果未来发现新问题，可以在本清单**末尾追加**新的疑问项。
