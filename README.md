# cc-malframe-lab

畸形字节流对抗编解码台（系统与存储垂类）基线脚手架。

- 栈：Flask 3.0.3 + Waitress + 多页 HTML + SQLite
- 登录：admin / admin123
- 端口：15000
- 主链：样本入库 → 魔数帧解析 → 压缩解压 → 归档展开 → 校验核验 → 对抗报告 → 放行签发

```powershell
cd claude-workspace/cc-malframe-lab
docker compose up -d --build
```

自检：

```powershell
python ../scripts/_baseline_thickness.py cc-malframe-lab
python ../scripts/_smoke_lab_access.py --dir .
```

## 章后退回试解析门闩（正式链不可逆）

唯一页态取舍：正式态 = `正式/已封/已签发`，试解析 = `试解`。

- **写口常闭拦截**：行本身已盖不可逆章（`seal_latched`），或链路上游已落正式章时，
  任何把状态写成 `试解` 的请求一律拒绝（HTTP 409 + 拒因码），七个工序写口统一生效。
  数据库触发器是第二道闸门：正式即落闩、闩锁不可逆，绕过应用层直写 SQL 也会被 ABORT。
- **并发安全**：写库走 `BEGIN IMMEDIATE + 条件 UPDATE` 单事务；两名值班抢同一正式章
  退回时，要么 409 拒、要么撞并发条件作废，绝不双写，试解析集合零回涨。
- **唯一现行页态**：同一业务键只保留一副现行；正式链下的试解行标记为影子试解析
  （`shadow_trial`），不当现行、不发绿、不可再解，试解析徽与现行徽不并写。
- **在线热切换**：`seal`（盖章闭包自上而下）与 `chain`（父链自下而上）两个独立只读
  镜头，分类结果逐行一致；切换只改读侧视角，写口拦截规则不变。
- **页面对账**：盖章主行与帧解析边、解压进度边账实一致，对不上即硬失败。

拒因码：`SEAL_GUARD_SELF_FORMAL`（本键已盖章）、`SEAL_GUARD_UPSTREAM_FORMAL`
（上游已盖章）、`SEAL_GUARD_WRITE_CONFLICT`（同键并发抢写）。

新增端点（均需登录，切换需 dispatcher）：

- `GET /api/gate/view/<slug>` 门闩只读视图（含锁/影子/现行/绿红/拒因）
- `GET /api/gate/mode`、`POST /api/gate/mode` 热切换指示与切换
- `GET /api/gate/reconcile` 页面对账 + 双镜头一致性 + 试解析集合指纹

测试：`pytest tests/`（含失败测甲/乙、争用、假绿三分、热切换压测、账实对账）。

