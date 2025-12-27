# 🧹 CleanFiles

**Windows 磁盘智能清理工具** - 扫描分析 · 策略治理 · 安全高效

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-3.0-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## ✨ 功能特点

- 🔍 **智能扫描** - 快速/完整扫描模式，实时进度显示
- 📊 **文件分析** - 7种清理类别，5级风险评估
- 📋 **治理策略** - 自动生成操作，人工确认机制
- 🗑️ **安全清理** - 风险分级，可撤销操作
- 📈 **报告生成** - HTML/JSON双格式报告

## 🚀 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 启动Web界面
python main.py

# 访问 http://localhost:5000
```

## 📖 使用方式

| 模式 | 命令 | 说明 |
|------|------|------|
| Web界面 | `python main.py` | 推荐，可视化操作 |
| 命令行 | `python main.py --cli` | 交互式CLI |
| 快速扫描 | `python main.py --quick` | 无交互，仅生成报告 |

## 📁 项目结构

```
CleanFiles/
├── main.py              # 主程序入口
├── app.py               # Flask Web应用
├── scanner/             # 扫描模块
├── governance/          # 治理模块
├── reports/             # 报告模块
└── templates/           # Web模板
```

## 📊 清理类别

| 类别 | 风险 | 说明 |
|------|------|------|
| 临时文件 | 🟢 安全 | Windows/应用临时目录 |
| 缓存文件 | 🔵 低 | 应用程序缓存 |
| 日志文件 | 🔵 低 | 系统/应用日志 |
| 浏览器数据 | 🔵 低 | 浏览器缓存 |
| 安装包 | 🔵 低 | 下载的安装程序 |
| 大文件 | 🟡 中 | >100MB的文件 |
| Windows更新 | 🟡 中 | 更新缓存 |

## ⚠️ 注意事项

1. 建议以管理员权限运行
2. 高风险项目请仔细确认后再删除
3. 删除操作不可撤销，请先备份重要数据

## 📝 License

MIT License

