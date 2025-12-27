"""
File Analyzer Module
分析文件并识别可清理的内容
"""

import os
import re
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, field
from enum import Enum


class CleanupCategory(Enum):
    """清理类别"""
    TEMP_FILES = "临时文件"
    CACHE_FILES = "缓存文件"
    LOG_FILES = "日志文件"
    DOWNLOAD_FILES = "下载文件"
    LARGE_FILES = "大文件"
    OLD_FILES = "长期未用文件"
    DUPLICATE_FILES = "重复文件"
    RECYCLE_BIN = "回收站"
    BROWSER_DATA = "浏览器数据"
    WINDOWS_UPDATE = "Windows更新缓存"
    INSTALLER_FILES = "安装包文件"
    SYSTEM_JUNK = "系统垃圾"
    USER_JUNK = "用户垃圾"
    
    
class RiskLevel(Enum):
    """风险等级"""
    SAFE = "安全"           # 可以安全删除
    LOW = "低风险"          # 删除后可能需要重新下载
    MEDIUM = "中风险"       # 删除后可能影响某些功能
    HIGH = "高风险"         # 删除后可能导致问题
    CRITICAL = "危险"       # 不建议删除


@dataclass
class CleanupItem:
    """可清理项目"""
    path: str
    name: str
    size: int
    category: CleanupCategory
    risk_level: RiskLevel
    description: str
    is_directory: bool
    file_count: int = 1
    last_modified: datetime = None
    last_accessed: datetime = None
    reason: str = ""
    
    def to_dict(self) -> dict:
        return {
            'path': self.path,
            'name': self.name,
            'size': self.size,
            'size_formatted': self._format_size(self.size),
            'category': self.category.value,
            'category_key': self.category.name,
            'risk_level': self.risk_level.value,
            'risk_level_key': self.risk_level.name,
            'description': self.description,
            'is_directory': self.is_directory,
            'file_count': self.file_count,
            'last_modified': self.last_modified.isoformat() if self.last_modified else None,
            'last_accessed': self.last_accessed.isoformat() if self.last_accessed else None,
            'reason': self.reason
        }
    
    @staticmethod
    def _format_size(size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} PB"


class FileAnalyzer:
    """文件分析器 - 识别可清理的文件和目录"""
    
    # Windows临时目录模式
    TEMP_PATTERNS = [
        r'.*\\Temp$',
        r'.*\\tmp$',
        r'.*\\TEMP$',
        r'.*\\TMP$',
        r'.*\\AppData\\Local\\Temp$',
        r'.*\\Windows\\Temp$',
    ]
    
    # 缓存目录模式
    CACHE_PATTERNS = [
        r'.*\\Cache$',
        r'.*\\cache$',
        r'.*\\Caches$',
        r'.*\\.cache$',
        r'.*\\CacheStorage$',
        r'.*\\Code Cache$',
        r'.*\\GPUCache$',
        r'.*\\ShaderCache$',
    ]
    
    # 日志目录/文件模式
    LOG_PATTERNS = [
        r'.*\\Logs?$',
        r'.*\\logs?$',
        r'.*\.log$',
        r'.*\.log\.\d+$',
    ]
    
    # 浏览器缓存模式
    BROWSER_PATTERNS = [
        r'.*\\Google\\Chrome\\User Data\\.*\\Cache',
        r'.*\\Microsoft\\Edge\\User Data\\.*\\Cache',
        r'.*\\Mozilla\\Firefox\\Profiles\\.*\\cache2',
        r'.*\\BraveSoftware\\Brave-Browser\\User Data\\.*\\Cache',
    ]
    
    # Windows更新缓存
    WINDOWS_UPDATE_PATTERNS = [
        r'.*\\Windows\\SoftwareDistribution\\Download',
        r'.*\\Windows\\Installer\\\\$PatchCache\\$',
    ]
    
    # 安装包文件扩展名
    INSTALLER_EXTENSIONS = {
        '.msi', '.exe', '.cab', '.msix', '.appx',
        '.msp', '.msu'
    }
    
    # 临时文件扩展名
    TEMP_EXTENSIONS = {
        '.tmp', '.temp', '.bak', '.old', '.swp',
        '.swo', '~', '.orig', '.rej', '.pyc',
        '.pyo', '__pycache__', '.o', '.obj'
    }
    
    # 大文件阈值 (100MB)
    LARGE_FILE_THRESHOLD = 100 * 1024 * 1024
    
    # 长期未用阈值 (365天)
    OLD_FILE_DAYS = 365
    
    def __init__(self, scan_results: List = None):
        self.scan_results = scan_results or []
        self.cleanup_items: List[CleanupItem] = []
        self.category_stats: Dict[CleanupCategory, Dict] = {}
        
    def set_scan_results(self, results: List):
        """设置扫描结果"""
        self.scan_results = results
        
    def analyze(self) -> List[CleanupItem]:
        """分析所有扫描结果，识别可清理项目"""
        self.cleanup_items = []
        self.category_stats = {}
        
        # 首先处理目录级别的清理项
        self._analyze_temp_directories()
        self._analyze_cache_directories()
        self._analyze_browser_data()
        self._analyze_windows_update()
        self._analyze_recycle_bin()
        
        # 然后处理文件级别的清理项
        self._analyze_large_files()
        self._analyze_old_files()
        self._analyze_temp_files()
        self._analyze_log_files()
        self._analyze_installer_files()
        self._analyze_download_files()
        
        # 统计各类别
        self._calculate_category_stats()
        
        return self.cleanup_items
    
    def _match_patterns(self, path: str, patterns: List[str]) -> bool:
        """检查路径是否匹配模式"""
        for pattern in patterns:
            if re.match(pattern, path, re.IGNORECASE):
                return True
        return False
    
    def _analyze_temp_directories(self):
        """分析临时目录"""
        processed_dirs = set()
        
        for f in self.scan_results:
            if not f.is_directory:
                continue
                
            path = f.path
            
            # 检查是否为临时目录
            if self._match_patterns(path, self.TEMP_PATTERNS):
                if path not in processed_dirs:
                    processed_dirs.add(path)
                    size = self._get_directory_size(path)
                    file_count = self._get_file_count(path)
                    
                    if size > 0:
                        self.cleanup_items.append(CleanupItem(
                            path=path,
                            name=f.name,
                            size=size,
                            category=CleanupCategory.TEMP_FILES,
                            risk_level=RiskLevel.SAFE,
                            description="Windows临时文件目录，可安全清理",
                            is_directory=True,
                            file_count=file_count,
                            last_modified=f.modified_time,
                            reason="临时文件通常在程序退出后不再需要"
                        ))
    
    def _analyze_cache_directories(self):
        """分析缓存目录"""
        processed_dirs = set()
        
        for f in self.scan_results:
            if not f.is_directory:
                continue
                
            path = f.path
            
            if self._match_patterns(path, self.CACHE_PATTERNS):
                if path not in processed_dirs:
                    processed_dirs.add(path)
                    size = self._get_directory_size(path)
                    file_count = self._get_file_count(path)
                    
                    if size > 0:
                        self.cleanup_items.append(CleanupItem(
                            path=path,
                            name=f.name,
                            size=size,
                            category=CleanupCategory.CACHE_FILES,
                            risk_level=RiskLevel.LOW,
                            description="应用程序缓存目录，删除后应用会重新生成",
                            is_directory=True,
                            file_count=file_count,
                            last_modified=f.modified_time,
                            reason="缓存可以被重新生成，但可能导致首次加载变慢"
                        ))
    
    def _analyze_browser_data(self):
        """分析浏览器数据"""
        processed_dirs = set()
        
        for f in self.scan_results:
            if not f.is_directory:
                continue
                
            path = f.path
            
            if self._match_patterns(path, self.BROWSER_PATTERNS):
                if path not in processed_dirs:
                    processed_dirs.add(path)
                    size = self._get_directory_size(path)
                    file_count = self._get_file_count(path)
                    
                    # 识别浏览器类型
                    browser = "浏览器"
                    if "Chrome" in path:
                        browser = "Chrome"
                    elif "Edge" in path:
                        browser = "Edge"
                    elif "Firefox" in path:
                        browser = "Firefox"
                    elif "Brave" in path:
                        browser = "Brave"
                    
                    if size > 0:
                        self.cleanup_items.append(CleanupItem(
                            path=path,
                            name=f.name,
                            size=size,
                            category=CleanupCategory.BROWSER_DATA,
                            risk_level=RiskLevel.LOW,
                            description=f"{browser} 浏览器缓存数据",
                            is_directory=True,
                            file_count=file_count,
                            last_modified=f.modified_time,
                            reason="清理后网页首次加载可能变慢"
                        ))
    
    def _analyze_windows_update(self):
        """分析Windows更新缓存"""
        for f in self.scan_results:
            if not f.is_directory:
                continue
                
            path = f.path
            
            if self._match_patterns(path, self.WINDOWS_UPDATE_PATTERNS):
                size = self._get_directory_size(path)
                file_count = self._get_file_count(path)
                
                if size > 0:
                    self.cleanup_items.append(CleanupItem(
                        path=path,
                        name=f.name,
                        size=size,
                        category=CleanupCategory.WINDOWS_UPDATE,
                        risk_level=RiskLevel.MEDIUM,
                        description="Windows更新下载缓存",
                        is_directory=True,
                        file_count=file_count,
                        last_modified=f.modified_time,
                        reason="清理后如需更新会重新下载，需要管理员权限"
                    ))
    
    def _analyze_recycle_bin(self):
        """分析回收站"""
        for f in self.scan_results:
            if f.name == '$Recycle.Bin' and f.is_directory:
                size = self._get_directory_size(f.path)
                file_count = self._get_file_count(f.path)
                
                if size > 0:
                    self.cleanup_items.append(CleanupItem(
                        path=f.path,
                        name="回收站",
                        size=size,
                        category=CleanupCategory.RECYCLE_BIN,
                        risk_level=RiskLevel.LOW,
                        description="回收站中的已删除文件",
                        is_directory=True,
                        file_count=file_count,
                        last_modified=f.modified_time,
                        reason="清空后无法恢复"
                    ))
    
    def _analyze_large_files(self):
        """分析大文件"""
        for f in self.scan_results:
            if f.is_directory:
                continue
                
            if f.size >= self.LARGE_FILE_THRESHOLD:
                # 判断风险等级
                risk = self._assess_large_file_risk(f)
                
                self.cleanup_items.append(CleanupItem(
                    path=f.path,
                    name=f.name,
                    size=f.size,
                    category=CleanupCategory.LARGE_FILES,
                    risk_level=risk,
                    description=f"大文件 ({self._format_size(f.size)})",
                    is_directory=False,
                    last_modified=f.modified_time,
                    last_accessed=f.accessed_time,
                    reason="大文件占用较多空间，请确认是否需要"
                ))
    
    def _analyze_old_files(self):
        """分析长期未访问的文件"""
        cutoff_date = datetime.now() - timedelta(days=self.OLD_FILE_DAYS)
        
        for f in self.scan_results:
            if f.is_directory:
                continue
                
            # 跳过系统文件
            if f.is_system or 'Windows' in f.path:
                continue
                
            if f.accessed_time < cutoff_date and f.size > 1024 * 1024:  # 大于1MB
                self.cleanup_items.append(CleanupItem(
                    path=f.path,
                    name=f.name,
                    size=f.size,
                    category=CleanupCategory.OLD_FILES,
                    risk_level=RiskLevel.MEDIUM,
                    description=f"超过{self.OLD_FILE_DAYS}天未访问",
                    is_directory=False,
                    last_modified=f.modified_time,
                    last_accessed=f.accessed_time,
                    reason=f"最后访问时间: {f.accessed_time.strftime('%Y-%m-%d')}"
                ))
    
    def _analyze_temp_files(self):
        """分析临时文件"""
        for f in self.scan_results:
            if f.is_directory:
                continue
                
            ext = f.extension.lower()
            if ext in self.TEMP_EXTENSIONS or f.name.endswith('~'):
                self.cleanup_items.append(CleanupItem(
                    path=f.path,
                    name=f.name,
                    size=f.size,
                    category=CleanupCategory.TEMP_FILES,
                    risk_level=RiskLevel.SAFE,
                    description="临时文件",
                    is_directory=False,
                    last_modified=f.modified_time,
                    reason="临时文件通常不再需要"
                ))
    
    def _analyze_log_files(self):
        """分析日志文件"""
        for f in self.scan_results:
            if f.is_directory:
                continue
                
            if f.extension.lower() == '.log' or self._match_patterns(f.path, self.LOG_PATTERNS):
                # 只关注较大的日志文件
                if f.size > 10 * 1024 * 1024:  # 10MB
                    self.cleanup_items.append(CleanupItem(
                        path=f.path,
                        name=f.name,
                        size=f.size,
                        category=CleanupCategory.LOG_FILES,
                        risk_level=RiskLevel.LOW,
                        description="日志文件",
                        is_directory=False,
                        last_modified=f.modified_time,
                        reason="日志文件通常可以定期清理"
                    ))
    
    def _analyze_installer_files(self):
        """分析安装包文件"""
        for f in self.scan_results:
            if f.is_directory:
                continue
                
            ext = f.extension.lower()
            if ext in self.INSTALLER_EXTENSIONS:
                # 检查是否在下载目录或桌面
                is_user_download = 'Downloads' in f.path or '下载' in f.path or 'Desktop' in f.path
                
                if is_user_download:
                    self.cleanup_items.append(CleanupItem(
                        path=f.path,
                        name=f.name,
                        size=f.size,
                        category=CleanupCategory.INSTALLER_FILES,
                        risk_level=RiskLevel.LOW,
                        description="安装程序文件",
                        is_directory=False,
                        last_modified=f.modified_time,
                        reason="安装完成后通常不再需要"
                    ))
    
    def _analyze_download_files(self):
        """分析下载目录中的文件"""
        download_patterns = ['Downloads', '下载']
        
        for f in self.scan_results:
            if f.is_directory:
                continue
                
            # 检查是否在下载目录
            is_download = any(p in f.path for p in download_patterns)
            
            if is_download and f.size > 50 * 1024 * 1024:  # 50MB
                # 排除已经分类的安装包
                if f.extension.lower() not in self.INSTALLER_EXTENSIONS:
                    self.cleanup_items.append(CleanupItem(
                        path=f.path,
                        name=f.name,
                        size=f.size,
                        category=CleanupCategory.DOWNLOAD_FILES,
                        risk_level=RiskLevel.MEDIUM,
                        description="下载目录中的大文件",
                        is_directory=False,
                        last_modified=f.modified_time,
                        last_accessed=f.accessed_time,
                        reason="请确认是否仍需要此文件"
                    ))
    
    def _assess_large_file_risk(self, file_info) -> RiskLevel:
        """评估大文件的风险等级"""
        path = file_info.path.lower()
        ext = file_info.extension.lower()
        
        # 系统文件 - 高风险
        if 'windows' in path or 'program files' in path:
            return RiskLevel.HIGH
        
        # 用户数据 - 中风险
        if 'documents' in path or '文档' in path:
            return RiskLevel.MEDIUM
        
        # 媒体文件 - 低风险
        if ext in {'.mp4', '.mkv', '.avi', '.mov', '.mp3', '.flac', '.wav'}:
            return RiskLevel.LOW
        
        # 压缩包和镜像 - 低风险
        if ext in {'.zip', '.rar', '.7z', '.iso', '.img'}:
            return RiskLevel.LOW
        
        return RiskLevel.MEDIUM
    
    def _get_directory_size(self, dir_path: str) -> int:
        """计算目录大小"""
        total_size = 0
        for f in self.scan_results:
            if not f.is_directory and f.path.startswith(dir_path):
                total_size += f.size
        return total_size
    
    def _get_file_count(self, dir_path: str) -> int:
        """计算目录中的文件数量"""
        count = 0
        for f in self.scan_results:
            if not f.is_directory and f.path.startswith(dir_path):
                count += 1
        return count
    
    def _calculate_category_stats(self):
        """计算各类别统计"""
        for item in self.cleanup_items:
            cat = item.category
            if cat not in self.category_stats:
                self.category_stats[cat] = {
                    'count': 0,
                    'total_size': 0,
                    'items': []
                }
            self.category_stats[cat]['count'] += 1
            self.category_stats[cat]['total_size'] += item.size
            self.category_stats[cat]['items'].append(item)
    
    def get_summary(self) -> Dict:
        """获取分析摘要"""
        total_size = sum(item.size for item in self.cleanup_items)
        
        # 按风险等级统计
        risk_stats = {}
        for item in self.cleanup_items:
            risk = item.risk_level
            if risk not in risk_stats:
                risk_stats[risk] = {'count': 0, 'size': 0}
            risk_stats[risk]['count'] += 1
            risk_stats[risk]['size'] += item.size
        
        return {
            'total_items': len(self.cleanup_items),
            'total_size': total_size,
            'total_size_formatted': self._format_size(total_size),
            'categories': {
                cat.value: {
                    'count': stats['count'],
                    'total_size': stats['total_size'],
                    'total_size_formatted': self._format_size(stats['total_size'])
                }
                for cat, stats in self.category_stats.items()
            },
            'risk_levels': {
                risk.value: {
                    'count': stats['count'],
                    'size': stats['size'],
                    'size_formatted': self._format_size(stats['size'])
                }
                for risk, stats in risk_stats.items()
            }
        }
    
    def get_items_by_category(self, category: CleanupCategory) -> List[CleanupItem]:
        """按类别获取清理项"""
        return [item for item in self.cleanup_items if item.category == category]
    
    def get_items_by_risk(self, risk_level: RiskLevel) -> List[CleanupItem]:
        """按风险等级获取清理项"""
        return [item for item in self.cleanup_items if item.risk_level == risk_level]
    
    def get_safe_items(self) -> List[CleanupItem]:
        """获取安全可删除的项目"""
        return [item for item in self.cleanup_items 
                if item.risk_level in {RiskLevel.SAFE, RiskLevel.LOW}]
    
    @staticmethod
    def _format_size(size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} PB"


if __name__ == "__main__":
    # 测试分析器
    from disk_scanner import DiskScanner
    
    scanner = DiskScanner("C:\\Users")
    scanner.quick_scan(max_depth=3)
    
    analyzer = FileAnalyzer(scanner.scan_results)
    items = analyzer.analyze()
    
    print(f"\n发现 {len(items)} 个可清理项目:")
    summary = analyzer.get_summary()
    print(f"总可释放空间: {summary['total_size_formatted']}")
    
    print("\n按类别统计:")
    for cat, stats in summary['categories'].items():
        print(f"  {cat}: {stats['count']} 项, {stats['total_size_formatted']}")

