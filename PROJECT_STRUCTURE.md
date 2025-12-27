# CleanFiles - 项目结构

## 概述

CleanFiles 是一个 Windows 磁盘清理工具，提供智能扫描、分析、治理策略生成和交互式清理功能。

## 目录结构

```
CleanFiles/
├── main.py                 # 主程序入口
├── app.py                  # Flask Web应用
├── requirements.txt        # Python依赖
├── PROJECT_STRUCTURE.md    # 项目结构说明
│
├── scanner/                # 扫描模块
│   ├── __init__.py
│   ├── disk_scanner.py     # 磁盘扫描器 - 递归扫描文件系统
│   └── file_analyzer.py    # 文件分析器 - 识别可清理项目
│
├── governance/             # 治理模块
│   ├── __init__.py
│   ├── policy.py           # 治理策略 - 生成清理策略和操作
│   └── executor.py         # 执行器 - 执行清理操作
│
├── reports/                # 报告模块
│   ├── __init__.py
│   └── generator.py        # 报告生成器 - 生成HTML/JSON报告
│
├── templates/              # Web模板
│   └── index.html          # 主页面模板
│
└── output/                 # 输出目录
    └── reports/            # 生成的报告文件
```

## 模块说明

### 1. scanner - 扫描模块

#### disk_scanner.py
- `DiskScanner` 类：磁盘扫描器
  - `quick_scan()`: 快速扫描（限制扫描深度）
  - `full_scan()`: 完整扫描
  - `get_large_files()`: 获取大文件列表
  - `get_old_files()`: 获取长期未访问的文件
  - `get_duplicate_candidates()`: 获取可能的重复文件

#### file_analyzer.py
- `FileAnalyzer` 类：文件分析器
  - `analyze()`: 分析扫描结果，识别可清理项目
  - `get_summary()`: 获取分析摘要
  - `get_items_by_category()`: 按类别获取清理项
  - `get_safe_items()`: 获取安全可删除的项目

- 清理类别（CleanupCategory）:
  - TEMP_FILES: 临时文件
  - CACHE_FILES: 缓存文件
  - LOG_FILES: 日志文件
  - BROWSER_DATA: 浏览器数据
  - LARGE_FILES: 大文件
  - OLD_FILES: 长期未用文件
  - RECYCLE_BIN: 回收站
  - WINDOWS_UPDATE: Windows更新缓存
  - INSTALLER_FILES: 安装包文件
  - DOWNLOAD_FILES: 下载文件

- 风险等级（RiskLevel）:
  - SAFE: 安全（可放心删除）
  - LOW: 低风险
  - MEDIUM: 中风险
  - HIGH: 高风险
  - CRITICAL: 危险

### 2. governance - 治理模块

#### policy.py
- `GovernancePolicy` 类：治理策略生成器
  - `generate_actions()`: 根据清理项目生成治理操作
  - `approve_action()`: 批准单个操作
  - `reject_action()`: 拒绝单个操作
  - `approve_by_category()`: 批准某类别的所有操作
  - `approve_by_risk()`: 批准低于指定风险等级的操作
  - `get_summary()`: 获取策略摘要

- 操作类型（ActionType）:
  - DELETE: 删除
  - MOVE: 移动到备份目录
  - COMPRESS: 压缩
  - SKIP: 跳过
  - REVIEW: 待审核

#### executor.py
- `CleanupExecutor` 类：清理执行器
  - `execute_actions()`: 执行治理操作
  - `empty_recycle_bin()`: 清空回收站
  - `run_disk_cleanup()`: 运行Windows磁盘清理
  - `get_execution_summary()`: 获取执行摘要

### 3. reports - 报告模块

#### generator.py
- `ReportGenerator` 类：报告生成器
  - `generate_scan_report()`: 生成扫描报告（HTML + JSON）
  - `generate_governance_report()`: 生成治理报告（HTML + JSON）

## 使用方式

### Web界面（推荐）

```bash
# 安装依赖
pip install -r requirements.txt

# 启动Web服务
python main.py

# 在浏览器中访问
# http://localhost:5000
```

### 命令行界面

```bash
# 交互式命令行
python main.py --cli

# 快速扫描（无交互，仅生成报告）
python main.py --quick
```

## 工作流程

1. **扫描阶段**
   - 用户选择快速扫描或完整扫描
   - 系统递归扫描C盘文件
   - 收集文件元数据（大小、时间、属性等）

2. **分析阶段**
   - 根据规则识别可清理项目
   - 按类别和风险等级分类
   - 生成分析摘要

3. **策略生成阶段**
   - 根据预定义规则生成治理策略
   - 为每个清理项生成对应的操作
   - 安全项自动批准，风险项待审核

4. **人工确认阶段**
   - 用户查看待审核项目
   - 逐个或批量批准/拒绝操作
   - 可按类别或风险等级批量处理

5. **执行阶段**
   - 执行已批准的清理操作
   - 实时显示执行进度
   - 记录执行结果

6. **报告生成阶段**
   - 生成扫描报告和治理报告
   - 支持HTML和JSON格式
   - 包含详细统计和操作记录

## 安全特性

- 跳过系统保护目录
- 多级风险评估
- 人工确认机制
- 支持模拟执行（dry-run）
- 详细操作日志

## 注意事项

1. 建议以管理员权限运行以访问更多目录
2. 高风险项目需要仔细确认后再删除
3. 删除操作不可撤销，建议先备份重要数据
4. Windows更新缓存清理需要管理员权限

