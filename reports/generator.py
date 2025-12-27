"""
Report Generator Module
生成扫描和治理报告
"""

import os
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import html

import sys
sys.path.append(str(Path(__file__).parent.parent))


class ReportGenerator:
    """报告生成器"""
    
    def __init__(self, output_dir: str = None):
        if output_dir:
            self.output_dir = Path(output_dir)
        else:
            self.output_dir = Path(__file__).parent.parent / "output" / "reports"
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_scan_report(self, scan_stats: Dict, analyzer_summary: Dict,
                             cleanup_items: List) -> str:
        """生成扫描报告"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = self.output_dir / f"scan_report_{timestamp}.html"
        
        html_content = self._generate_scan_html(scan_stats, analyzer_summary, cleanup_items)
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        # 同时生成JSON版本
        json_path = self.output_dir / f"scan_report_{timestamp}.json"
        json_data = {
            'scan_stats': scan_stats,
            'analyzer_summary': analyzer_summary,
            'cleanup_items': [item.to_dict() if hasattr(item, 'to_dict') else item 
                             for item in cleanup_items],
            'generated_at': datetime.now().isoformat()
        }
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)
        
        return str(report_path)
    
    def generate_governance_report(self, policy_summary: Dict, 
                                   actions: List,
                                   execution_summary: Dict = None) -> str:
        """生成治理报告"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = self.output_dir / f"governance_report_{timestamp}.html"
        
        html_content = self._generate_governance_html(
            policy_summary, actions, execution_summary
        )
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        # 同时生成JSON版本
        json_path = self.output_dir / f"governance_report_{timestamp}.json"
        json_data = {
            'policy_summary': policy_summary,
            'actions': [a.to_dict() if hasattr(a, 'to_dict') else a for a in actions],
            'execution_summary': execution_summary,
            'generated_at': datetime.now().isoformat()
        }
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)
        
        return str(report_path)
    
    def _generate_scan_html(self, scan_stats: Dict, analyzer_summary: Dict,
                           cleanup_items: List) -> str:
        """生成扫描报告HTML"""
        
        # 按类别统计
        category_rows = ""
        if 'categories' in analyzer_summary:
            for cat, stats in analyzer_summary['categories'].items():
                category_rows += f"""
                <tr>
                    <td>{html.escape(cat)}</td>
                    <td>{stats['count']}</td>
                    <td>{stats['total_size_formatted']}</td>
                </tr>
                """
        
        # 风险等级统计
        risk_rows = ""
        if 'risk_levels' in analyzer_summary:
            for risk, stats in analyzer_summary['risk_levels'].items():
                risk_class = self._get_risk_class(risk)
                risk_rows += f"""
                <tr class="{risk_class}">
                    <td>{html.escape(risk)}</td>
                    <td>{stats['count']}</td>
                    <td>{stats['size_formatted']}</td>
                </tr>
                """
        
        # 清理项目列表（前50个）
        items_rows = ""
        sorted_items = sorted(cleanup_items, key=lambda x: x.size if hasattr(x, 'size') else 0, reverse=True)[:50]
        for item in sorted_items:
            if hasattr(item, 'to_dict'):
                item_dict = item.to_dict()
            else:
                item_dict = item
            
            risk_class = self._get_risk_class(item_dict.get('risk_level', ''))
            items_rows += f"""
            <tr class="{risk_class}">
                <td title="{html.escape(item_dict.get('path', ''))}">{html.escape(item_dict.get('name', ''))}</td>
                <td>{html.escape(item_dict.get('category', ''))}</td>
                <td>{item_dict.get('size_formatted', '')}</td>
                <td>{html.escape(item_dict.get('risk_level', ''))}</td>
                <td>{html.escape(item_dict.get('reason', ''))}</td>
            </tr>
            """
        
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>磁盘扫描报告 - CleanFiles</title>
    <style>
        :root {{
            --bg-primary: #0d1117;
            --bg-secondary: #161b22;
            --bg-tertiary: #21262d;
            --text-primary: #c9d1d9;
            --text-secondary: #8b949e;
            --accent-blue: #58a6ff;
            --accent-green: #3fb950;
            --accent-yellow: #d29922;
            --accent-red: #f85149;
            --accent-purple: #a371f7;
            --border-color: #30363d;
        }}
        
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            line-height: 1.6;
            padding: 2rem;
        }}
        
        .container {{
            max-width: 1400px;
            margin: 0 auto;
        }}
        
        header {{
            text-align: center;
            margin-bottom: 3rem;
            padding: 2rem;
            background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-tertiary) 100%);
            border-radius: 16px;
            border: 1px solid var(--border-color);
        }}
        
        h1 {{
            font-size: 2.5rem;
            font-weight: 700;
            background: linear-gradient(135deg, var(--accent-blue), var(--accent-purple));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0.5rem;
        }}
        
        .subtitle {{
            color: var(--text-secondary);
            font-size: 1rem;
        }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1.5rem;
            margin-bottom: 3rem;
        }}
        
        .stat-card {{
            background: var(--bg-secondary);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 1.5rem;
            text-align: center;
            transition: transform 0.2s, box-shadow 0.2s;
        }}
        
        .stat-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 8px 25px rgba(0, 0, 0, 0.3);
        }}
        
        .stat-value {{
            font-size: 2rem;
            font-weight: 700;
            color: var(--accent-blue);
        }}
        
        .stat-label {{
            color: var(--text-secondary);
            font-size: 0.9rem;
            margin-top: 0.5rem;
        }}
        
        .section {{
            background: var(--bg-secondary);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            margin-bottom: 2rem;
            overflow: hidden;
        }}
        
        .section-header {{
            padding: 1rem 1.5rem;
            background: var(--bg-tertiary);
            border-bottom: 1px solid var(--border-color);
            font-weight: 600;
            font-size: 1.1rem;
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        
        th, td {{
            padding: 1rem 1.5rem;
            text-align: left;
            border-bottom: 1px solid var(--border-color);
        }}
        
        th {{
            background: var(--bg-tertiary);
            color: var(--text-secondary);
            font-weight: 600;
            font-size: 0.85rem;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        
        tr:hover {{
            background: var(--bg-tertiary);
        }}
        
        .risk-safe {{ background: rgba(63, 185, 80, 0.1); }}
        .risk-low {{ background: rgba(88, 166, 255, 0.1); }}
        .risk-medium {{ background: rgba(210, 153, 34, 0.1); }}
        .risk-high {{ background: rgba(248, 81, 73, 0.1); }}
        
        .badge {{
            display: inline-block;
            padding: 0.25rem 0.75rem;
            border-radius: 20px;
            font-size: 0.8rem;
            font-weight: 500;
        }}
        
        .badge-safe {{ background: var(--accent-green); color: #000; }}
        .badge-warning {{ background: var(--accent-yellow); color: #000; }}
        .badge-danger {{ background: var(--accent-red); color: #fff; }}
        
        footer {{
            text-align: center;
            padding: 2rem;
            color: var(--text-secondary);
            font-size: 0.9rem;
        }}
        
        @media (max-width: 768px) {{
            body {{
                padding: 1rem;
            }}
            
            h1 {{
                font-size: 1.8rem;
            }}
            
            .stats-grid {{
                grid-template-columns: repeat(2, 1fr);
            }}
            
            th, td {{
                padding: 0.75rem;
                font-size: 0.9rem;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🔍 磁盘扫描报告</h1>
            <p class="subtitle">生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        </header>
        
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-value">{scan_stats.get('scanned_files', 0):,}</div>
                <div class="stat-label">扫描文件数</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{scan_stats.get('scanned_dirs', 0):,}</div>
                <div class="stat-label">扫描目录数</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{self._format_size(scan_stats.get('total_size', 0))}</div>
                <div class="stat-label">扫描总大小</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" style="color: var(--accent-green);">{analyzer_summary.get('total_size_formatted', '0 B')}</div>
                <div class="stat-label">可释放空间</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{analyzer_summary.get('total_items', 0)}</div>
                <div class="stat-label">可清理项目</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" style="color: var(--accent-yellow);">{scan_stats.get('errors', 0)}</div>
                <div class="stat-label">扫描错误</div>
            </div>
        </div>
        
        <div class="section">
            <div class="section-header">📊 按类别统计</div>
            <table>
                <thead>
                    <tr>
                        <th>类别</th>
                        <th>数量</th>
                        <th>大小</th>
                    </tr>
                </thead>
                <tbody>
                    {category_rows if category_rows else '<tr><td colspan="3">暂无数据</td></tr>'}
                </tbody>
            </table>
        </div>
        
        <div class="section">
            <div class="section-header">⚠️ 按风险等级统计</div>
            <table>
                <thead>
                    <tr>
                        <th>风险等级</th>
                        <th>数量</th>
                        <th>大小</th>
                    </tr>
                </thead>
                <tbody>
                    {risk_rows if risk_rows else '<tr><td colspan="3">暂无数据</td></tr>'}
                </tbody>
            </table>
        </div>
        
        <div class="section">
            <div class="section-header">📁 可清理项目列表（前50个大文件）</div>
            <table>
                <thead>
                    <tr>
                        <th>名称</th>
                        <th>类别</th>
                        <th>大小</th>
                        <th>风险</th>
                        <th>说明</th>
                    </tr>
                </thead>
                <tbody>
                    {items_rows if items_rows else '<tr><td colspan="5">暂无数据</td></tr>'}
                </tbody>
            </table>
        </div>
        
        <footer>
            <p>CleanFiles - Windows磁盘清理工具 | 报告自动生成</p>
        </footer>
    </div>
</body>
</html>"""
    
    def _generate_governance_html(self, policy_summary: Dict, 
                                  actions: List,
                                  execution_summary: Dict = None) -> str:
        """生成治理报告HTML"""
        
        # 操作列表
        actions_rows = ""
        for action in actions:
            if hasattr(action, 'to_dict'):
                action_dict = action.to_dict()
            else:
                action_dict = action
            
            item = action_dict.get('item', {})
            status_class = self._get_status_class(action_dict.get('status', ''))
            
            actions_rows += f"""
            <tr class="{status_class}">
                <td>{html.escape(item.get('name', ''))}</td>
                <td>{html.escape(action_dict.get('action', ''))}</td>
                <td>{item.get('size_formatted', '')}</td>
                <td>{html.escape(action_dict.get('status', ''))}</td>
                <td>{html.escape(item.get('category', ''))}</td>
            </tr>
            """
        
        # 执行结果
        exec_section = ""
        if execution_summary:
            exec_section = f"""
            <div class="section">
                <div class="section-header">✅ 执行结果</div>
                <div class="stats-grid" style="padding: 1.5rem;">
                    <div class="stat-card">
                        <div class="stat-value" style="color: var(--accent-green);">{execution_summary.get('successful', 0)}</div>
                        <div class="stat-label">成功</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value" style="color: var(--accent-red);">{execution_summary.get('failed', 0)}</div>
                        <div class="stat-label">失败</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">{execution_summary.get('total_freed_formatted', '0 B')}</div>
                        <div class="stat-label">已释放空间</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">{execution_summary.get('total_time', 0):.2f}s</div>
                        <div class="stat-label">执行时间</div>
                    </div>
                </div>
            </div>
            """
        
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>治理报告 - CleanFiles</title>
    <style>
        :root {{
            --bg-primary: #0d1117;
            --bg-secondary: #161b22;
            --bg-tertiary: #21262d;
            --text-primary: #c9d1d9;
            --text-secondary: #8b949e;
            --accent-blue: #58a6ff;
            --accent-green: #3fb950;
            --accent-yellow: #d29922;
            --accent-red: #f85149;
            --accent-purple: #a371f7;
            --border-color: #30363d;
        }}
        
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        
        body {{
            font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            line-height: 1.6;
            padding: 2rem;
        }}
        
        .container {{ max-width: 1400px; margin: 0 auto; }}
        
        header {{
            text-align: center;
            margin-bottom: 3rem;
            padding: 2rem;
            background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-tertiary) 100%);
            border-radius: 16px;
            border: 1px solid var(--border-color);
        }}
        
        h1 {{
            font-size: 2.5rem;
            font-weight: 700;
            background: linear-gradient(135deg, var(--accent-green), var(--accent-blue));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0.5rem;
        }}
        
        .subtitle {{ color: var(--text-secondary); font-size: 1rem; }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 1.5rem;
            margin-bottom: 2rem;
        }}
        
        .stat-card {{
            background: var(--bg-secondary);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 1.5rem;
            text-align: center;
        }}
        
        .stat-value {{ font-size: 1.8rem; font-weight: 700; color: var(--accent-blue); }}
        .stat-label {{ color: var(--text-secondary); font-size: 0.9rem; margin-top: 0.5rem; }}
        
        .section {{
            background: var(--bg-secondary);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            margin-bottom: 2rem;
            overflow: hidden;
        }}
        
        .section-header {{
            padding: 1rem 1.5rem;
            background: var(--bg-tertiary);
            border-bottom: 1px solid var(--border-color);
            font-weight: 600;
        }}
        
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 1rem 1.5rem; text-align: left; border-bottom: 1px solid var(--border-color); }}
        th {{ background: var(--bg-tertiary); color: var(--text-secondary); font-weight: 600; font-size: 0.85rem; text-transform: uppercase; }}
        tr:hover {{ background: var(--bg-tertiary); }}
        
        .status-pending {{ background: rgba(210, 153, 34, 0.1); }}
        .status-approved {{ background: rgba(88, 166, 255, 0.1); }}
        .status-completed {{ background: rgba(63, 185, 80, 0.1); }}
        .status-failed {{ background: rgba(248, 81, 73, 0.1); }}
        .status-rejected {{ background: rgba(139, 148, 158, 0.1); }}
        
        footer {{ text-align: center; padding: 2rem; color: var(--text-secondary); font-size: 0.9rem; }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>📋 治理报告</h1>
            <p class="subtitle">生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        </header>
        
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-value">{policy_summary.get('total_actions', 0)}</div>
                <div class="stat-label">总操作数</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" style="color: var(--accent-yellow);">{policy_summary.get('pending', {}).get('count', 0)}</div>
                <div class="stat-label">待审批</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" style="color: var(--accent-blue);">{policy_summary.get('approved', {}).get('count', 0)}</div>
                <div class="stat-label">已批准</div>
            </div>
            <div class="stat-card">
                <div class="stat-value" style="color: var(--accent-green);">{policy_summary.get('completed', {}).get('count', 0)}</div>
                <div class="stat-label">已完成</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{policy_summary.get('approved', {}).get('size_formatted', '0 B')}</div>
                <div class="stat-label">可释放空间</div>
            </div>
        </div>
        
        {exec_section}
        
        <div class="section">
            <div class="section-header">📝 操作列表</div>
            <table>
                <thead>
                    <tr>
                        <th>项目</th>
                        <th>操作</th>
                        <th>大小</th>
                        <th>状态</th>
                        <th>类别</th>
                    </tr>
                </thead>
                <tbody>
                    {actions_rows if actions_rows else '<tr><td colspan="5">暂无数据</td></tr>'}
                </tbody>
            </table>
        </div>
        
        <footer>
            <p>CleanFiles - Windows磁盘清理工具 | 报告自动生成</p>
        </footer>
    </div>
</body>
</html>"""
    
    def _get_risk_class(self, risk: str) -> str:
        """获取风险等级对应的CSS类"""
        risk_map = {
            '安全': 'risk-safe',
            '低风险': 'risk-low',
            '中风险': 'risk-medium',
            '高风险': 'risk-high',
            '危险': 'risk-high',
            'SAFE': 'risk-safe',
            'LOW': 'risk-low',
            'MEDIUM': 'risk-medium',
            'HIGH': 'risk-high',
            'CRITICAL': 'risk-high'
        }
        return risk_map.get(risk, '')
    
    def _get_status_class(self, status: str) -> str:
        """获取状态对应的CSS类"""
        status_map = {
            'pending': 'status-pending',
            'approved': 'status-approved',
            'completed': 'status-completed',
            'failed': 'status-failed',
            'rejected': 'status-rejected'
        }
        return status_map.get(status, '')
    
    @staticmethod
    def _format_size(size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} PB"


if __name__ == "__main__":
    # 测试报告生成
    generator = ReportGenerator()
    
    test_scan_stats = {
        'scanned_files': 10000,
        'scanned_dirs': 500,
        'total_size': 1024 * 1024 * 1024 * 50,  # 50GB
        'errors': 5
    }
    
    test_analyzer_summary = {
        'total_items': 100,
        'total_size_formatted': '5.00 GB',
        'categories': {
            '临时文件': {'count': 50, 'total_size_formatted': '2.00 GB'},
            '缓存文件': {'count': 30, 'total_size_formatted': '1.50 GB'},
            '日志文件': {'count': 20, 'total_size_formatted': '1.50 GB'},
        },
        'risk_levels': {
            '安全': {'count': 50, 'size_formatted': '2.00 GB'},
            '低风险': {'count': 30, 'size_formatted': '2.00 GB'},
            '中风险': {'count': 20, 'size_formatted': '1.00 GB'},
        }
    }
    
    report_path = generator.generate_scan_report(
        test_scan_stats, test_analyzer_summary, []
    )
    print(f"报告已生成: {report_path}")

