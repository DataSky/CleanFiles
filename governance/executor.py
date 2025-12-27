"""
Cleanup Executor Module
执行治理操作
"""

import os
import shutil
import time
import ctypes
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Callable, Optional
from dataclasses import dataclass
import threading
import json

import sys
sys.path.append(str(Path(__file__).parent.parent))

from governance.policy import GovernanceAction, ActionType


@dataclass
class ExecutionResult:
    """执行结果"""
    action_id: str
    success: bool
    freed_space: int
    error_message: str = None
    execution_time: float = 0
    
    def to_dict(self) -> dict:
        return {
            'action_id': self.action_id,
            'success': self.success,
            'freed_space': self.freed_space,
            'freed_space_formatted': self._format_size(self.freed_space),
            'error_message': self.error_message,
            'execution_time': self.execution_time
        }
    
    @staticmethod
    def _format_size(size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} PB"


class CleanupExecutor:
    """清理执行器"""
    
    def __init__(self):
        self.results: List[ExecutionResult] = []
        self.total_freed: int = 0
        self.execution_log: List[Dict] = []
        self._progress_callback: Optional[Callable] = None
        self._stop_flag = False
        self._lock = threading.Lock()
        
    def set_progress_callback(self, callback: Callable):
        """设置进度回调函数"""
        self._progress_callback = callback
        
    def stop_execution(self):
        """停止执行"""
        self._stop_flag = True
        
    def _report_progress(self, message: str, progress: float = None, 
                         action_id: str = None, success: bool = None):
        """报告执行进度"""
        if self._progress_callback:
            self._progress_callback(message, progress, action_id, success)
    
    def _log(self, action_id: str, message: str, level: str = "info"):
        """记录日志"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'action_id': action_id,
            'message': message,
            'level': level
        }
        with self._lock:
            self.execution_log.append(log_entry)
    
    def is_admin(self) -> bool:
        """检查是否以管理员权限运行"""
        try:
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except:
            return False
    
    def execute_actions(self, actions: List[GovernanceAction], 
                       dry_run: bool = False) -> List[ExecutionResult]:
        """
        执行治理操作
        
        Args:
            actions: 要执行的操作列表
            dry_run: 如果为True，只模拟执行不实际删除
        """
        self.results = []
        self.total_freed = 0
        self._stop_flag = False
        
        # 只执行已批准的操作
        approved_actions = [a for a in actions if a.status == "approved"]
        
        if not approved_actions:
            self._report_progress("没有已批准的操作需要执行", 100)
            return self.results
        
        total = len(approved_actions)
        
        for i, action in enumerate(approved_actions):
            if self._stop_flag:
                self._log(action.id, "执行被用户中止", "warning")
                break
            
            progress = (i / total) * 100
            self._report_progress(
                f"正在处理 ({i+1}/{total}): {action.item.name}",
                progress,
                action.id
            )
            
            result = self._execute_single_action(action, dry_run)
            self.results.append(result)
            
            if result.success:
                self.total_freed += result.freed_space
                action.status = "completed"
                action.executed_at = datetime.now()
            else:
                action.status = "failed"
                action.error_message = result.error_message
            
            self._report_progress(
                f"{'✓' if result.success else '✗'} {action.item.name}",
                progress,
                action.id,
                result.success
            )
        
        self._report_progress(
            f"执行完成，共释放 {self._format_size(self.total_freed)}",
            100
        )
        
        return self.results
    
    def _execute_single_action(self, action: GovernanceAction, 
                               dry_run: bool = False) -> ExecutionResult:
        """执行单个操作"""
        start_time = time.time()
        
        try:
            if action.action == ActionType.DELETE:
                result = self._execute_delete(action, dry_run)
            elif action.action == ActionType.MOVE:
                result = self._execute_move(action, dry_run)
            elif action.action == ActionType.COMPRESS:
                result = self._execute_compress(action, dry_run)
            elif action.action == ActionType.SKIP:
                result = ExecutionResult(
                    action_id=action.id,
                    success=True,
                    freed_space=0
                )
            else:
                result = ExecutionResult(
                    action_id=action.id,
                    success=False,
                    freed_space=0,
                    error_message=f"未知操作类型: {action.action}"
                )
            
            result.execution_time = time.time() - start_time
            return result
            
        except Exception as e:
            self._log(action.id, f"执行失败: {str(e)}", "error")
            return ExecutionResult(
                action_id=action.id,
                success=False,
                freed_space=0,
                error_message=str(e),
                execution_time=time.time() - start_time
            )
    
    def _execute_delete(self, action: GovernanceAction, 
                        dry_run: bool = False) -> ExecutionResult:
        """执行删除操作"""
        path = Path(action.item.path)
        size = action.item.size
        
        self._log(action.id, f"{'[模拟]' if dry_run else ''}删除: {path}")
        
        if not path.exists():
            return ExecutionResult(
                action_id=action.id,
                success=True,
                freed_space=0,
                error_message="文件不存在（可能已被删除）"
            )
        
        if dry_run:
            return ExecutionResult(
                action_id=action.id,
                success=True,
                freed_space=size
            )
        
        try:
            if action.item.is_directory:
                # 删除目录
                self._delete_directory(path)
            else:
                # 删除文件
                self._delete_file(path)
            
            return ExecutionResult(
                action_id=action.id,
                success=True,
                freed_space=size
            )
            
        except PermissionError:
            return ExecutionResult(
                action_id=action.id,
                success=False,
                freed_space=0,
                error_message="权限被拒绝，请以管理员身份运行"
            )
        except Exception as e:
            return ExecutionResult(
                action_id=action.id,
                success=False,
                freed_space=0,
                error_message=str(e)
            )
    
    def _delete_file(self, path: Path):
        """删除单个文件"""
        try:
            # 尝试移除只读属性
            os.chmod(path, 0o777)
        except:
            pass
        
        path.unlink()
    
    def _delete_directory(self, path: Path):
        """删除目录及其内容"""
        def handle_error(func, path, exc_info):
            """处理删除错误（如只读文件）"""
            try:
                os.chmod(path, 0o777)
                func(path)
            except:
                pass
        
        shutil.rmtree(path, onerror=handle_error)
    
    def _execute_move(self, action: GovernanceAction, 
                      dry_run: bool = False) -> ExecutionResult:
        """执行移动操作"""
        # 默认移动到备份目录
        source = Path(action.item.path)
        backup_dir = Path("C:\\CleanFiles_Backup")
        
        if not backup_dir.exists() and not dry_run:
            backup_dir.mkdir(parents=True)
        
        dest = backup_dir / source.name
        
        self._log(action.id, f"{'[模拟]' if dry_run else ''}移动: {source} -> {dest}")
        
        if dry_run:
            return ExecutionResult(
                action_id=action.id,
                success=True,
                freed_space=action.item.size
            )
        
        try:
            shutil.move(str(source), str(dest))
            return ExecutionResult(
                action_id=action.id,
                success=True,
                freed_space=action.item.size
            )
        except Exception as e:
            return ExecutionResult(
                action_id=action.id,
                success=False,
                freed_space=0,
                error_message=str(e)
            )
    
    def _execute_compress(self, action: GovernanceAction, 
                          dry_run: bool = False) -> ExecutionResult:
        """执行压缩操作"""
        source = Path(action.item.path)
        archive = source.with_suffix('.zip')
        
        self._log(action.id, f"{'[模拟]' if dry_run else ''}压缩: {source} -> {archive}")
        
        if dry_run:
            # 假设压缩后大小为原来的50%
            estimated_savings = action.item.size // 2
            return ExecutionResult(
                action_id=action.id,
                success=True,
                freed_space=estimated_savings
            )
        
        try:
            if action.item.is_directory:
                shutil.make_archive(str(source), 'zip', source)
                shutil.rmtree(source)
            else:
                import zipfile
                with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as zf:
                    zf.write(source, source.name)
                source.unlink()
            
            # 计算节省的空间
            compressed_size = archive.stat().st_size
            freed = action.item.size - compressed_size
            
            return ExecutionResult(
                action_id=action.id,
                success=True,
                freed_space=max(0, freed)
            )
        except Exception as e:
            return ExecutionResult(
                action_id=action.id,
                success=False,
                freed_space=0,
                error_message=str(e)
            )
    
    def empty_recycle_bin(self, dry_run: bool = False) -> ExecutionResult:
        """清空回收站"""
        self._log("recycle_bin", f"{'[模拟]' if dry_run else ''}清空回收站")
        
        if dry_run:
            return ExecutionResult(
                action_id="recycle_bin",
                success=True,
                freed_space=0
            )
        
        try:
            # 使用Windows API清空回收站
            ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x0007)
            return ExecutionResult(
                action_id="recycle_bin",
                success=True,
                freed_space=0  # 实际大小未知
            )
        except Exception as e:
            return ExecutionResult(
                action_id="recycle_bin",
                success=False,
                freed_space=0,
                error_message=str(e)
            )
    
    def run_disk_cleanup(self, dry_run: bool = False) -> ExecutionResult:
        """运行Windows磁盘清理工具"""
        self._log("disk_cleanup", f"{'[模拟]' if dry_run else ''}运行磁盘清理")
        
        if dry_run:
            return ExecutionResult(
                action_id="disk_cleanup",
                success=True,
                freed_space=0
            )
        
        try:
            # 运行cleanmgr
            subprocess.run(
                ["cleanmgr", "/sagerun:1"],
                capture_output=True,
                timeout=300  # 5分钟超时
            )
            return ExecutionResult(
                action_id="disk_cleanup",
                success=True,
                freed_space=0
            )
        except Exception as e:
            return ExecutionResult(
                action_id="disk_cleanup",
                success=False,
                freed_space=0,
                error_message=str(e)
            )
    
    def get_execution_summary(self) -> Dict:
        """获取执行摘要"""
        successful = [r for r in self.results if r.success]
        failed = [r for r in self.results if not r.success]
        
        return {
            'total_operations': len(self.results),
            'successful': len(successful),
            'failed': len(failed),
            'total_freed': self.total_freed,
            'total_freed_formatted': self._format_size(self.total_freed),
            'total_time': sum(r.execution_time for r in self.results),
            'errors': [{'action_id': r.action_id, 'error': r.error_message} 
                      for r in failed]
        }
    
    def export_log(self, filepath: str):
        """导出执行日志"""
        data = {
            'execution_log': self.execution_log,
            'results': [r.to_dict() for r in self.results],
            'summary': self.get_execution_summary(),
            'exported_at': datetime.now().isoformat()
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    @staticmethod
    def _format_size(size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} PB"


if __name__ == "__main__":
    # 测试执行器
    executor = CleanupExecutor()
    
    print(f"管理员权限: {'是' if executor.is_admin() else '否'}")
    
    # 模拟执行
    from governance.policy import GovernancePolicy, GovernanceAction, ActionType, Priority
    from scanner.file_analyzer import CleanupItem, CleanupCategory, RiskLevel
    
    test_item = CleanupItem(
        path="C:\\Test\\temp_file.tmp",
        name="temp_file.tmp",
        size=1024 * 1024,
        category=CleanupCategory.TEMP_FILES,
        risk_level=RiskLevel.SAFE,
        description="测试文件",
        is_directory=False
    )
    
    test_action = GovernanceAction(
        id="test_001",
        item=test_item,
        action=ActionType.DELETE,
        priority=Priority.HIGH,
        rule_id="rule_temp",
        status="approved"
    )
    
    def progress_cb(msg, prog, action_id=None, success=None):
        print(f"[{prog:.0f}%] {msg}")
    
    executor.set_progress_callback(progress_cb)
    results = executor.execute_actions([test_action], dry_run=True)
    
    print("\n执行结果:")
    for result in results:
        print(f"  {result.action_id}: {'成功' if result.success else '失败'}")
    
    print(f"\n总释放空间: {executor._format_size(executor.total_freed)}")

