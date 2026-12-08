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
