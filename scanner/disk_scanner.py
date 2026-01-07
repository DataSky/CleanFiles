"""
Disk Scanner Module
扫描磁盘并收集文件信息
"""

import os
import stat
import time
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Callable, Generator
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading


@dataclass
class FileInfo:
    """文件信息数据类"""
    path: str
    name: str
    size: int
    extension: str
    created_time: datetime
    modified_time: datetime
    accessed_time: datetime
    is_directory: bool
    is_hidden: bool
    is_system: bool
    is_readonly: bool
    parent_dir: str
    depth: int
    
    def to_dict(self) -> dict:
        return {
            'path': self.path,
            'name': self.name,
            'size': self.size,
            'extension': self.extension,
            'created_time': self.created_time.isoformat() if self.created_time else None,
            'modified_time': self.modified_time.isoformat() if self.modified_time else None,
            'accessed_time': self.accessed_time.isoformat() if self.accessed_time else None,
            'is_directory': self.is_directory,
            'is_hidden': self.is_hidden,
            'is_system': self.is_system,
            'is_readonly': self.is_readonly,
            'parent_dir': self.parent_dir,
            'depth': self.depth
        }


@dataclass
class DirectoryInfo:
    """目录信息数据类"""
    path: str
    name: str
    total_size: int = 0
    file_count: int = 0
    dir_count: int = 0
    depth: int = 0
    children: List['DirectoryInfo'] = field(default_factory=list)
    files: List[FileInfo] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            'path': self.path,
            'name': self.name,
            'total_size': self.total_size,
            'file_count': self.file_count,
            'dir_count': self.dir_count,
            'depth': self.depth
        }


class DiskScanner:
    """磁盘扫描器"""
    
    # Windows系统目录（需要管理员权限或跳过）
    PROTECTED_DIRS = {
        'System Volume Information',
        '$Recycle.Bin',
        'Recovery',
        'Windows.old',
        'PerfLogs',
        'Config.Msi',
        '$WinREAgent',
        '$SysReset',
    }
    
    # 可安全清理的目录模式
    CLEANABLE_PATTERNS = {
        'temp': ['Temp', 'tmp', 'TEMP', 'TMP'],
        'cache': ['Cache', 'cache', 'Caches', '.cache'],
        'logs': ['Logs', 'logs', 'Log', 'log'],
        'thumbnails': ['Thumbnails', 'thumbnails'],
        'downloads': ['Downloads', '下载'],
        'recycle': ['$Recycle.Bin'],
    }
    
    def __init__(self, root_paths: List[str] = None):
        """
        初始化扫描器
        
        Args:
            root_paths: 要扫描的根路径列表，如果为None则默认扫描C盘
        """
        if root_paths is None:
            root_paths = ["C:\\"]
        self.root_paths = [Path(p) for p in root_paths]
        self.scan_results: List[FileInfo] = []
        self.directory_tree: Optional[DirectoryInfo] = None
        self.errors: List[str] = []
        self.stats = {
            'total_files': 0,
            'total_dirs': 0,
            'total_size': 0,
            'scanned_files': 0,
            'scanned_dirs': 0,
            'skipped_items': 0,
            'errors': 0
        }
        self._lock = threading.Lock()
        self._progress_callback: Optional[Callable] = None
        self._stop_flag = False
        self._current_disk: str = ""  # 当前正在扫描的盘符
        
    def set_progress_callback(self, callback: Callable):
        """设置进度回调函数"""
        self._progress_callback = callback
        
    def stop_scan(self):
        """停止扫描"""
        self._stop_flag = True
        
    def _report_progress(self, message: str, progress: float = None):
        """报告扫描进度"""
        if self._progress_callback:
            self._progress_callback(message, progress)
            
    def _is_protected(self, path: Path) -> bool:
        """检查是否为受保护的系统目录"""
        try:
            name = path.name
            return name in self.PROTECTED_DIRS
        except:
            return True
            
    def _get_file_info(self, path: Path, depth: int = 0) -> Optional[FileInfo]:
        """获取文件信息"""
        try:
            stat_info = path.stat()
            
            # Windows文件属性
            is_hidden = False
            is_system = False
            is_readonly = False
            
            try:
                import ctypes
                attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
                if attrs != -1:
                    is_hidden = bool(attrs & 0x2)  # FILE_ATTRIBUTE_HIDDEN
                    is_system = bool(attrs & 0x4)  # FILE_ATTRIBUTE_SYSTEM
                    is_readonly = bool(attrs & 0x1)  # FILE_ATTRIBUTE_READONLY
            except:
                pass
            
            return FileInfo(
                path=str(path),
                name=path.name,
                size=stat_info.st_size if not path.is_dir() else 0,
                extension=path.suffix.lower() if not path.is_dir() else '',
                created_time=datetime.fromtimestamp(stat_info.st_ctime),
                modified_time=datetime.fromtimestamp(stat_info.st_mtime),
                accessed_time=datetime.fromtimestamp(stat_info.st_atime),
                is_directory=path.is_dir(),
                is_hidden=is_hidden,
                is_system=is_system,
                is_readonly=is_readonly,
                parent_dir=str(path.parent),
                depth=depth
            )
        except PermissionError:
            with self._lock:
                self.stats['errors'] += 1
                self.errors.append(f"权限被拒绝: {path}")
            return None
        except Exception as e:
            with self._lock:
                self.stats['errors'] += 1
                self.errors.append(f"读取错误 {path}: {str(e)}")
            return None
    
    def scan_directory(self, path: Path = None, depth: int = 0, 
                       max_depth: int = None) -> Generator[FileInfo, None, None]:
        """递归扫描目录"""
        if self._stop_flag:
            return
            
        if path is None:
            # 如果path为None，遍历所有根路径
            for root_path in self.root_paths:
                if self._stop_flag:
                    return
                self._current_disk = root_path.drive if root_path.drive else str(root_path)[:2]
                self._report_progress(f"开始扫描 {self._current_disk} 盘...", None)
                yield from self.scan_directory(root_path, 0, max_depth)
            return
            
        if max_depth is not None and depth > max_depth:
            return
            
        try:
            # 检查是否为受保护目录
            if self._is_protected(path):
                with self._lock:
                    self.stats['skipped_items'] += 1
                return
                
            # 遍历目录内容
            try:
                entries = list(path.iterdir())
            except PermissionError:
                with self._lock:
                    self.stats['errors'] += 1
                    self.errors.append(f"权限被拒绝: {path}")
                return
            except Exception as e:
                with self._lock:
                    self.stats['errors'] += 1
                    self.errors.append(f"无法访问 {path}: {str(e)}")
                return
                
            for entry in entries:
                if self._stop_flag:
                    return
                    
                file_info = self._get_file_info(entry, depth)
                if file_info:
                    with self._lock:
                        if file_info.is_directory:
                            self.stats['scanned_dirs'] += 1
                        else:
                            self.stats['scanned_files'] += 1
                            self.stats['total_size'] += file_info.size
                    
                    yield file_info
                    
                    # 递归扫描子目录
                    if file_info.is_directory:
                        yield from self.scan_directory(entry, depth + 1, max_depth)
                        
        except Exception as e:
            with self._lock:
                self.stats['errors'] += 1
                self.errors.append(f"扫描错误 {path}: {str(e)}")
    
    def quick_scan(self, max_depth: int = 3) -> Dict:
        """
        快速扫描 - 只扫描到指定深度
        适用于快速了解磁盘概况
        """
        self._stop_flag = False
        self.scan_results = []
        self.errors = []
        self.stats = {
            'total_files': 0,
            'total_dirs': 0,
            'total_size': 0,
            'scanned_files': 0,
            'scanned_dirs': 0,
            'skipped_items': 0,
            'errors': 0
        }
        
        disks_str = ", ".join([str(p)[:2] for p in self.root_paths])
        self._report_progress(f"开始快速扫描 {disks_str} 盘...", 0)
        start_time = time.time()
        
        for file_info in self.scan_directory(max_depth=max_depth):
            self.scan_results.append(file_info)
            
            # 每1000个文件报告一次进度
            if len(self.scan_results) % 1000 == 0:
                disk_info = f" [{self._current_disk}]" if self._current_disk else ""
                self._report_progress(
                    f"已扫描 {self.stats['scanned_files']} 文件, "
                    f"{self.stats['scanned_dirs']} 目录{disk_info}...",
                    None
                )
        
        elapsed_time = time.time() - start_time
        self._report_progress(f"扫描完成，耗时 {elapsed_time:.2f} 秒", 100)
        
        return {
            'stats': self.stats,
            'elapsed_time': elapsed_time,
            'results_count': len(self.scan_results)
        }
    
    def full_scan(self) -> Dict:
        """
        完整扫描 - 扫描所有可访问的文件
        耗时较长但信息完整
        """
        self._stop_flag = False
        self.scan_results = []
        self.errors = []
        self.stats = {
            'total_files': 0,
            'total_dirs': 0,
            'total_size': 0,
            'scanned_files': 0,
            'scanned_dirs': 0,
            'skipped_items': 0,
            'errors': 0
        }
        
        disks_str = ", ".join([str(p)[:2] for p in self.root_paths])
        self._report_progress(f"开始完整扫描 {disks_str} 盘...", 0)
        start_time = time.time()
        
        for file_info in self.scan_directory():
            self.scan_results.append(file_info)
            
            # 每5000个文件报告一次进度
            if len(self.scan_results) % 5000 == 0:
                disk_info = f" [{self._current_disk}]" if self._current_disk else ""
                self._report_progress(
                    f"已扫描 {self.stats['scanned_files']} 文件, "
                    f"{self.stats['scanned_dirs']} 目录, "
                    f"总大小: {self._format_size(self.stats['total_size'])}{disk_info}",
                    None
                )
        
        elapsed_time = time.time() - start_time
        self._report_progress(f"扫描完成，耗时 {elapsed_time:.2f} 秒", 100)
        
        return {
            'stats': self.stats,
            'elapsed_time': elapsed_time,
            'results_count': len(self.scan_results)
        }
    
    def get_large_files(self, min_size_mb: int = 100) -> List[FileInfo]:
        """获取大文件列表"""
        min_size = min_size_mb * 1024 * 1024
        return sorted(
            [f for f in self.scan_results if not f.is_directory and f.size >= min_size],
            key=lambda x: x.size,
            reverse=True
        )
    
    def get_old_files(self, days_old: int = 365) -> List[FileInfo]:
        """获取长期未访问的文件"""
        cutoff_date = datetime.now().timestamp() - (days_old * 24 * 60 * 60)
        return [
            f for f in self.scan_results 
            if not f.is_directory and f.accessed_time.timestamp() < cutoff_date
        ]
    
    def get_duplicate_candidates(self) -> Dict[int, List[FileInfo]]:
        """获取可能的重复文件（按文件大小分组）"""
        size_groups: Dict[int, List[FileInfo]] = {}
        
        for f in self.scan_results:
            if f.is_directory or f.size == 0:
                continue
            if f.size not in size_groups:
                size_groups[f.size] = []
            size_groups[f.size].append(f)
        
        # 只返回有多个文件的组
        return {k: v for k, v in size_groups.items() if len(v) > 1}
    
    def get_files_by_extension(self) -> Dict[str, Dict]:
        """按扩展名统计文件"""
        ext_stats: Dict[str, Dict] = {}
        
        for f in self.scan_results:
            if f.is_directory:
                continue
            ext = f.extension if f.extension else '(无扩展名)'
            if ext not in ext_stats:
                ext_stats[ext] = {'count': 0, 'total_size': 0, 'files': []}
            ext_stats[ext]['count'] += 1
            ext_stats[ext]['total_size'] += f.size
            ext_stats[ext]['files'].append(f)
        
        return ext_stats
    
    def get_directory_sizes(self) -> List[Dict]:
        """获取目录大小统计"""
        dir_sizes: Dict[str, int] = {}
        
        for f in self.scan_results:
            if f.is_directory:
                continue
            # 统计到前3层目录
            parts = Path(f.path).parts[:4]
            for i in range(1, len(parts) + 1):
                dir_path = str(Path(*parts[:i]))
                if dir_path not in dir_sizes:
                    dir_sizes[dir_path] = 0
                dir_sizes[dir_path] += f.size
        
        return sorted(
            [{'path': k, 'size': v} for k, v in dir_sizes.items()],
            key=lambda x: x['size'],
            reverse=True
        )
    
    @staticmethod
    def get_available_drives() -> List[str]:
        """获取所有可用的磁盘驱动器"""
        import string
        drives = []
        for letter in string.ascii_uppercase:
            drive = f"{letter}:\\"
            if os.path.exists(drive):
                try:
                    # 检查是否可以访问
                    os.listdir(drive)
                    drives.append(drive)
                except:
                    pass
        return drives
    
    @staticmethod
    def _format_size(size: int) -> str:
        """格式化文件大小"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} PB"


if __name__ == "__main__":
    # 测试扫描
    scanner = DiskScanner(["C:\\"])
    
    def progress_callback(msg, progress):
        print(f"[{progress if progress else '...'}] {msg}")
    
    scanner.set_progress_callback(progress_callback)
    result = scanner.quick_scan(max_depth=2)
    
    print(f"\n扫描结果:")
    print(f"  文件数: {result['stats']['scanned_files']}")
    print(f"  目录数: {result['stats']['scanned_dirs']}")
    print(f"  总大小: {DiskScanner._format_size(result['stats']['total_size'])}")
    print(f"  错误数: {result['stats']['errors']}")

