"""
CleanFiles - Windows磁盘清理工具
主程序入口

使用方法:
    python main.py              # 启动Web界面
    python main.py --cli        # 使用命令行界面
    python main.py --quick      # 快速扫描并生成报告
"""

import os
import sys
import argparse
from pathlib import Path
from datetime import datetime

# 确保项目路径在sys.path中
sys.path.insert(0, str(Path(__file__).parent))


def run_web_interface():
    """启动Web界面"""
    print("=" * 60)
    print("  CleanFiles - Windows磁盘清理工具")
    print("=" * 60)
    print()
    print("  正在启动Web服务...")
    print("  请在浏览器中访问: http://localhost:5000")
    print()
    print("  按 Ctrl+C 停止服务")
    print("=" * 60)
    
    from app import app, socketio
    socketio.run(app, host='0.0.0.0', port=5000, debug=False)


def run_cli_interface():
    """运行命令行界面"""
    from rich.console import Console
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
    from rich.panel import Panel
    from rich.prompt import Prompt, Confirm
    
    from scanner.disk_scanner import DiskScanner
    from scanner.file_analyzer import FileAnalyzer, CleanupCategory, RiskLevel
    from governance.policy import GovernancePolicy
    from governance.executor import CleanupExecutor
    from reports.generator import ReportGenerator
    
    console = Console()
    
    console.print(Panel.fit(
        "[bold cyan]CleanFiles[/bold cyan] - Windows磁盘清理工具\n"
        "[dim]智能扫描 · 策略治理 · 安全高效[/dim]",
        border_style="cyan"
    ))
    
    # 获取可用盘符
    available_drives = DiskScanner.get_available_drives()
    console.print(f"\n[bold]可用磁盘驱动器:[/bold]")
    
    import psutil
    drives_info = []
    for drive in available_drives:
        try:
            disk = psutil.disk_usage(drive)
            drives_info.append({
                'drive': drive,
                'total': disk.total,
                'used': disk.used,
                'free': disk.free,
                'percent': disk.percent
            })
            console.print(f"  {drive[:2]}: 总容量 {format_size(disk.total)}, "
                         f"已用 {disk.percent}%, 可用 [green]{format_size(disk.free)}[/green]")
        except:
            console.print(f"  {drive[:2]}: [red]无法访问[/red]")
    
    # 选择要扫描的盘符
    console.print("\n[bold]选择要扫描的盘符 (多个用逗号分隔，如: C,D,E):[/bold]")
    drives_input = Prompt.ask("盘符", default="C")
    selected_drives = []
    for d in drives_input.split(','):
        d = d.strip().upper()
        drive_path = f"{d}:\\"
        if drive_path in available_drives:
            selected_drives.append(drive_path)
        else:
            console.print(f"[yellow]警告: {d} 盘不可用，已跳过[/yellow]")
    
    if not selected_drives:
        console.print("[red]错误: 没有有效的盘符可扫描[/red]")
        return
    
    # 选择扫描方式
    console.print("\n[bold]选择扫描方式:[/bold]")
    console.print("  1. 快速扫描 (推荐)")
    console.print("  2. 完整扫描 (耗时较长)")
    
    choice = Prompt.ask("请选择", choices=["1", "2"], default="1")
    
    # 开始扫描
    scanner = DiskScanner(selected_drives)
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]扫描中...", total=100)
        
        def update_progress(msg, pct):
            progress.update(task, description=f"[cyan]{msg}", completed=pct or 0)
        
        scanner.set_progress_callback(update_progress)
        
        if choice == "1":
            result = scanner.quick_scan(max_depth=4)
        else:
            result = scanner.full_scan()
    
    # 显示扫描结果
    console.print(f"\n[bold green]扫描完成![/bold green]")
    console.print(f"  扫描文件: {result['stats']['scanned_files']:,}")
    console.print(f"  扫描目录: {result['stats']['scanned_dirs']:,}")
    console.print(f"  扫描大小: {format_size(result['stats']['total_size'])}")
    console.print(f"  耗时: {result['elapsed_time']:.2f} 秒")
    
    # 分析结果
    console.print("\n[bold]正在分析...[/bold]")
    analyzer = FileAnalyzer(scanner.scan_results)
    cleanup_items = analyzer.analyze()
    summary = analyzer.get_summary()
    
    console.print(f"[bold green]发现 {summary['total_items']} 个可清理项目[/bold green]")
    console.print(f"可释放空间: [bold cyan]{summary['total_size_formatted']}[/bold cyan]")
    
    # 显示分类统计
    if summary['categories']:
        table = Table(title="按类别统计")
        table.add_column("类别", style="cyan")
        table.add_column("数量", justify="right")
        table.add_column("大小", justify="right", style="green")
        
        for cat, stats in summary['categories'].items():
            table.add_row(cat, str(stats['count']), stats['total_size_formatted'])
        
        console.print(table)
    
    # 生成治理策略
    policy = GovernancePolicy()
    actions = policy.generate_actions(cleanup_items)
    policy_summary = policy.get_summary()
    
    console.print(f"\n[bold]治理策略:[/bold]")
    console.print(f"  总操作数: {policy_summary['total_actions']}")
    console.print(f"  待审批: {policy_summary['pending']['count']} ({policy_summary['pending']['size_formatted']})")
    console.print(f"  已自动批准: {policy_summary['approved']['count']} ({policy_summary['approved']['size_formatted']})")
    
    # 询问是否批准安全项
    if policy_summary['pending']['count'] > 0:
        if Confirm.ask("\n是否批准所有安全和低风险项目?"):
            count = policy.approve_by_risk(RiskLevel.LOW)
            console.print(f"[green]已批准 {count} 个项目[/green]")
    
    # 询问是否执行
    approved_count = len([a for a in actions if a.status == 'approved'])
    if approved_count > 0:
        approved_size = sum(a.item.size for a in actions if a.status == 'approved')
        
        console.print(f"\n[bold yellow]准备执行 {approved_count} 个清理操作[/bold yellow]")
        console.print(f"预计释放空间: [bold cyan]{format_size(approved_size)}[/bold cyan]")
        
        if Confirm.ask("是否执行清理? (此操作不可撤销)"):
            executor = CleanupExecutor()
            
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                console=console
            ) as progress:
                task = progress.add_task("[cyan]执行中...", total=approved_count)
                
                def exec_progress(msg, pct, action_id=None, success=None):
                    progress.update(task, description=f"[cyan]{msg}", advance=1 if action_id else 0)
                
                executor.set_progress_callback(exec_progress)
                results = executor.execute_actions(actions)
            
            exec_summary = executor.get_execution_summary()
            console.print(f"\n[bold green]执行完成![/bold green]")
            console.print(f"  成功: {exec_summary['successful']}")
            console.print(f"  失败: {exec_summary['failed']}")
            console.print(f"  释放空间: [bold cyan]{exec_summary['total_freed_formatted']}[/bold cyan]")
    
    # 生成报告
    if Confirm.ask("\n是否生成报告?"):
        report_gen = ReportGenerator()
        
        exec_summary = executor.get_execution_summary() if 'executor' in dir() else None
        
        scan_report = report_gen.generate_scan_report(
            result['stats'], summary, cleanup_items
        )
        console.print(f"[green]扫描报告已生成: {scan_report}[/green]")
        
        gov_report = report_gen.generate_governance_report(
            policy_summary, actions, exec_summary
        )
        console.print(f"[green]治理报告已生成: {gov_report}[/green]")
    
    console.print("\n[dim]感谢使用 CleanFiles![/dim]")


def run_quick_scan():
    """快速扫描并生成报告"""
    print("CleanFiles - 快速扫描模式")
    print("=" * 40)
    
    from scanner.disk_scanner import DiskScanner
    from scanner.file_analyzer import FileAnalyzer
    from governance.policy import GovernancePolicy
    from reports.generator import ReportGenerator
    
    # 获取可用盘符
    available_drives = DiskScanner.get_available_drives()
    print(f"\n可用磁盘: {', '.join([d[:2] for d in available_drives])}")
    
    # 默认扫描C盘，如果有其他盘也可以扫描
    selected_drives = ['C:\\']
    if 'D:\\' in available_drives:
        selected_drives.append('D:\\')
    if 'E:\\' in available_drives:
        selected_drives.append('E:\\')
    
    print(f"扫描盘符: {', '.join([d[:2] for d in selected_drives])}")
    
    # 扫描
    print("\n[1/4] 扫描磁盘...")
    scanner = DiskScanner(selected_drives)
    
    def progress(msg, pct):
        print(f"  {msg}")
    
    scanner.set_progress_callback(progress)
    result = scanner.quick_scan(max_depth=4)
    
    print(f"\n  扫描完成: {result['stats']['scanned_files']:,} 文件, "
          f"{result['stats']['scanned_dirs']:,} 目录")
    
    # 分析
    print("\n[2/4] 分析文件...")
    analyzer = FileAnalyzer(scanner.scan_results)
    cleanup_items = analyzer.analyze()
    summary = analyzer.get_summary()
    
    print(f"  发现 {summary['total_items']} 个可清理项目")
    print(f"  可释放空间: {summary['total_size_formatted']}")
    
    # 生成策略
    print("\n[3/4] 生成治理策略...")
    policy = GovernancePolicy()
    actions = policy.generate_actions(cleanup_items)
    policy_summary = policy.get_summary()
    
    print(f"  生成 {policy_summary['total_actions']} 个治理操作")
    
    # 生成报告
    print("\n[4/4] 生成报告...")
    report_gen = ReportGenerator()
    
    scan_report = report_gen.generate_scan_report(
        result['stats'], summary, cleanup_items
    )
    print(f"  扫描报告: {scan_report}")
    
    gov_report = report_gen.generate_governance_report(
        policy_summary, actions
    )
    print(f"  治理报告: {gov_report}")
    
    print("\n" + "=" * 40)
    print("完成! 请查看生成的报告文件。")


def format_size(size: int) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024:
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} PB"


def main():
    parser = argparse.ArgumentParser(
        description='CleanFiles - Windows磁盘清理工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py              启动Web界面
  python main.py --cli        使用命令行界面
  python main.py --quick      快速扫描并生成报告
        """
    )
    
    parser.add_argument('--cli', action='store_true',
                       help='使用命令行交互界面')
    parser.add_argument('--quick', action='store_true',
                       help='快速扫描模式（无交互）')
    parser.add_argument('--port', type=int, default=5000,
                       help='Web服务端口 (默认: 5000)')
    
    args = parser.parse_args()
    
    if args.quick:
        run_quick_scan()
    elif args.cli:
        run_cli_interface()
    else:
        run_web_interface()


if __name__ == '__main__':
    main()

