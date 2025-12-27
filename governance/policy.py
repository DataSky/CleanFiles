"""
Governance Policy Module
治理策略生成和管理
"""

import json
from datetime import datetime
from typing import Dict, List, Optional, Set
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

import sys
sys.path.append(str(Path(__file__).parent.parent))

from scanner.file_analyzer import CleanupItem, CleanupCategory, RiskLevel


class ActionType(Enum):
    """操作类型"""
    DELETE = "删除"
    MOVE = "移动"
    COMPRESS = "压缩"
    SKIP = "跳过"
    REVIEW = "待审核"


class Priority(Enum):
    """优先级"""
    CRITICAL = 1  # 建议立即处理
    HIGH = 2      # 高优先级
    MEDIUM = 3    # 中优先级
    LOW = 4       # 低优先级
    OPTIONAL = 5  # 可选


@dataclass
class PolicyRule:
    """策略规则"""
    id: str
    name: str
    description: str
    category: CleanupCategory
    risk_level: RiskLevel
    action: ActionType
    priority: Priority
    conditions: Dict = field(default_factory=dict)
    auto_apply: bool = False  # 是否自动应用（无需人工确认）
    
    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'category': self.category.value,
            'category_key': self.category.name,
            'risk_level': self.risk_level.value,
            'risk_level_key': self.risk_level.name,
            'action': self.action.value,
            'action_key': self.action.name,
            'priority': self.priority.value,
            'conditions': self.conditions,
            'auto_apply': self.auto_apply
        }


@dataclass
class GovernanceAction:
    """治理操作"""
    id: str
    item: CleanupItem
    action: ActionType
    priority: Priority
    rule_id: str
    status: str = "pending"  # pending, approved, rejected, completed, failed
    approved_by: str = None
    approved_at: datetime = None
    executed_at: datetime = None
    error_message: str = None
    
    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'item': self.item.to_dict(),
            'action': self.action.value,
            'action_key': self.action.name,
            'priority': self.priority.value,
            'rule_id': self.rule_id,
            'status': self.status,
            'approved_by': self.approved_by,
            'approved_at': self.approved_at.isoformat() if self.approved_at else None,
            'executed_at': self.executed_at.isoformat() if self.executed_at else None,
            'error_message': self.error_message
        }


class GovernancePolicy:
    """治理策略生成器"""
    
    # 默认策略规则
    DEFAULT_RULES = [
        PolicyRule(
            id="rule_temp_safe",
            name="安全清理临时文件",
            description="删除系统和用户临时目录中的文件",
            category=CleanupCategory.TEMP_FILES,
            risk_level=RiskLevel.SAFE,
            action=ActionType.DELETE,
            priority=Priority.HIGH,
            auto_apply=True
        ),
        PolicyRule(
            id="rule_cache_browser",
            name="清理浏览器缓存",
            description="删除浏览器缓存数据",
            category=CleanupCategory.BROWSER_DATA,
            risk_level=RiskLevel.LOW,
            action=ActionType.DELETE,
            priority=Priority.HIGH,
            auto_apply=False
        ),
        PolicyRule(
            id="rule_cache_app",
            name="清理应用缓存",
            description="删除应用程序缓存",
            category=CleanupCategory.CACHE_FILES,
            risk_level=RiskLevel.LOW,
            action=ActionType.DELETE,
            priority=Priority.MEDIUM,
            auto_apply=False
        ),
        PolicyRule(
            id="rule_recycle_bin",
            name="清空回收站",
            description="清空回收站中的文件",
            category=CleanupCategory.RECYCLE_BIN,
            risk_level=RiskLevel.LOW,
            action=ActionType.DELETE,
            priority=Priority.HIGH,
            auto_apply=False
        ),
        PolicyRule(
            id="rule_large_files",
            name="审核大文件",
            description="大于100MB的文件需要人工审核",
            category=CleanupCategory.LARGE_FILES,
            risk_level=RiskLevel.MEDIUM,
            action=ActionType.REVIEW,
            priority=Priority.MEDIUM,
            auto_apply=False
        ),
        PolicyRule(
            id="rule_old_files",
            name="清理陈旧文件",
            description="超过一年未访问的文件",
            category=CleanupCategory.OLD_FILES,
            risk_level=RiskLevel.MEDIUM,
            action=ActionType.REVIEW,
            priority=Priority.LOW,
            auto_apply=False
        ),
        PolicyRule(
            id="rule_logs",
            name="清理日志文件",
            description="清理大型日志文件",
            category=CleanupCategory.LOG_FILES,
            risk_level=RiskLevel.LOW,
            action=ActionType.DELETE,
            priority=Priority.MEDIUM,
            auto_apply=False
        ),
        PolicyRule(
            id="rule_installers",
            name="清理安装包",
            description="删除下载目录中的安装程序",
            category=CleanupCategory.INSTALLER_FILES,
            risk_level=RiskLevel.LOW,
            action=ActionType.DELETE,
            priority=Priority.MEDIUM,
            auto_apply=False
        ),
        PolicyRule(
            id="rule_downloads",
            name="审核下载文件",
            description="审核下载目录中的大文件",
            category=CleanupCategory.DOWNLOAD_FILES,
            risk_level=RiskLevel.MEDIUM,
            action=ActionType.REVIEW,
            priority=Priority.LOW,
            auto_apply=False
        ),
        PolicyRule(
            id="rule_windows_update",
            name="清理Windows更新缓存",
            description="清理Windows更新下载缓存（需要管理员权限）",
            category=CleanupCategory.WINDOWS_UPDATE,
            risk_level=RiskLevel.MEDIUM,
            action=ActionType.DELETE,
            priority=Priority.LOW,
            auto_apply=False,
            conditions={"requires_admin": True}
        ),
    ]
    
    def __init__(self):
        self.rules: List[PolicyRule] = self.DEFAULT_RULES.copy()
        self.actions: List[GovernanceAction] = []
        self._action_counter = 0
        
    def add_rule(self, rule: PolicyRule):
        """添加自定义规则"""
        self.rules.append(rule)
        
    def remove_rule(self, rule_id: str):
        """移除规则"""
        self.rules = [r for r in self.rules if r.id != rule_id]
        
    def get_rule_by_category(self, category: CleanupCategory) -> Optional[PolicyRule]:
        """根据类别获取规则"""
        for rule in self.rules:
            if rule.category == category:
                return rule
        return None
    
    def generate_actions(self, cleanup_items: List[CleanupItem]) -> List[GovernanceAction]:
        """根据清理项目生成治理操作"""
        self.actions = []
        self._action_counter = 0
        
        for item in cleanup_items:
            # 找到匹配的规则
            rule = self._find_matching_rule(item)
            
            if rule:
                action = self._create_action(item, rule)
                self.actions.append(action)
        
        # 按优先级排序
        self.actions.sort(key=lambda x: (x.priority.value, -x.item.size))
        
        return self.actions
    
    def _find_matching_rule(self, item: CleanupItem) -> Optional[PolicyRule]:
        """找到匹配的规则"""
        matching_rules = [r for r in self.rules if r.category == item.category]
        
        if not matching_rules:
            return None
        
        # 返回优先级最高的规则
        return min(matching_rules, key=lambda r: r.priority.value)
    
    def _create_action(self, item: CleanupItem, rule: PolicyRule) -> GovernanceAction:
        """创建治理操作"""
        self._action_counter += 1
        action_id = f"action_{self._action_counter:06d}"
        
        # 如果规则允许自动应用且风险低，直接设为已批准
        status = "approved" if rule.auto_apply and item.risk_level == RiskLevel.SAFE else "pending"
        
        return GovernanceAction(
            id=action_id,
            item=item,
            action=rule.action,
            priority=rule.priority,
            rule_id=rule.id,
            status=status,
            approved_by="auto" if status == "approved" else None,
            approved_at=datetime.now() if status == "approved" else None
        )
    
    def approve_action(self, action_id: str, approved_by: str = "user") -> bool:
        """批准操作"""
        for action in self.actions:
            if action.id == action_id:
                action.status = "approved"
                action.approved_by = approved_by
                action.approved_at = datetime.now()
                return True
        return False
    
    def reject_action(self, action_id: str, reason: str = "") -> bool:
        """拒绝操作"""
        for action in self.actions:
            if action.id == action_id:
                action.status = "rejected"
                action.error_message = reason
                return True
        return False
    
    def approve_by_category(self, category: CleanupCategory, approved_by: str = "user") -> int:
        """批准某类别的所有操作"""
        count = 0
        for action in self.actions:
            if action.item.category == category and action.status == "pending":
                action.status = "approved"
                action.approved_by = approved_by
                action.approved_at = datetime.now()
                count += 1
        return count
    
    def approve_by_risk(self, max_risk: RiskLevel, approved_by: str = "user") -> int:
        """批准低于指定风险等级的所有操作"""
        risk_order = [RiskLevel.SAFE, RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL]
        max_index = risk_order.index(max_risk)
        
        count = 0
        for action in self.actions:
            item_risk_index = risk_order.index(action.item.risk_level)
            if item_risk_index <= max_index and action.status == "pending":
                action.status = "approved"
                action.approved_by = approved_by
                action.approved_at = datetime.now()
                count += 1
        return count
    
    def get_pending_actions(self) -> List[GovernanceAction]:
        """获取待审批的操作"""
        return [a for a in self.actions if a.status == "pending"]
    
    def get_approved_actions(self) -> List[GovernanceAction]:
        """获取已批准的操作"""
        return [a for a in self.actions if a.status == "approved"]
    
    def get_summary(self) -> Dict:
        """获取策略摘要"""
        pending = [a for a in self.actions if a.status == "pending"]
        approved = [a for a in self.actions if a.status == "approved"]
        rejected = [a for a in self.actions if a.status == "rejected"]
        completed = [a for a in self.actions if a.status == "completed"]
        
        return {
            'total_actions': len(self.actions),
            'pending': {
                'count': len(pending),
                'size': sum(a.item.size for a in pending),
                'size_formatted': self._format_size(sum(a.item.size for a in pending))
            },
            'approved': {
                'count': len(approved),
                'size': sum(a.item.size for a in approved),
                'size_formatted': self._format_size(sum(a.item.size for a in approved))
            },
            'rejected': {
                'count': len(rejected),
                'size': sum(a.item.size for a in rejected),
                'size_formatted': self._format_size(sum(a.item.size for a in rejected))
            },
            'completed': {
                'count': len(completed),
                'size': sum(a.item.size for a in completed),
                'size_formatted': self._format_size(sum(a.item.size for a in completed))
            },
            'by_category': self._group_by_category(),
            'by_priority': self._group_by_priority()
        }
    
    def _group_by_category(self) -> Dict:
        """按类别分组统计"""
        result = {}
        for action in self.actions:
            cat = action.item.category.value
            if cat not in result:
                result[cat] = {'count': 0, 'size': 0, 'pending': 0, 'approved': 0}
            result[cat]['count'] += 1
            result[cat]['size'] += action.item.size
            if action.status == 'pending':
                result[cat]['pending'] += 1
            elif action.status == 'approved':
                result[cat]['approved'] += 1
        
        for cat in result:
            result[cat]['size_formatted'] = self._format_size(result[cat]['size'])
        
        return result
    
    def _group_by_priority(self) -> Dict:
        """按优先级分组统计"""
        result = {}
        for action in self.actions:
            pri = action.priority.name
            if pri not in result:
                result[pri] = {'count': 0, 'size': 0}
            result[pri]['count'] += 1
            result[pri]['size'] += action.item.size
        
        for pri in result:
            result[pri]['size_formatted'] = self._format_size(result[pri]['size'])
        
        return result
    
    def export_policy(self, filepath: str):
        """导出策略到文件"""
        data = {
            'rules': [r.to_dict() for r in self.rules],
            'actions': [a.to_dict() for a in self.actions],
            'summary': self.get_summary(),
            'exported_at': datetime.now().isoformat()
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def import_policy(self, filepath: str):
        """从文件导入策略"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # 重建规则
        self.rules = []
        for rule_data in data.get('rules', []):
            rule = PolicyRule(
                id=rule_data['id'],
                name=rule_data['name'],
                description=rule_data['description'],
                category=CleanupCategory[rule_data['category_key']],
                risk_level=RiskLevel[rule_data['risk_level_key']],
                action=ActionType[rule_data['action_key']],
                priority=Priority(rule_data['priority']),
                conditions=rule_data.get('conditions', {}),
                auto_apply=rule_data.get('auto_apply', False)
            )
            self.rules.append(rule)
    
    @staticmethod
    def _format_size(size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} PB"


if __name__ == "__main__":
    # 测试策略生成
    from scanner.file_analyzer import CleanupItem, CleanupCategory, RiskLevel
    from datetime import datetime
    
    # 创建测试数据
    test_items = [
        CleanupItem(
            path="C:\\Users\\Test\\AppData\\Local\\Temp",
            name="Temp",
            size=1024 * 1024 * 500,  # 500MB
            category=CleanupCategory.TEMP_FILES,
            risk_level=RiskLevel.SAFE,
            description="临时文件目录",
            is_directory=True,
            file_count=1000
        ),
        CleanupItem(
            path="C:\\Users\\Test\\Downloads\\large_file.zip",
            name="large_file.zip",
            size=1024 * 1024 * 200,  # 200MB
            category=CleanupCategory.LARGE_FILES,
            risk_level=RiskLevel.MEDIUM,
            description="大文件",
            is_directory=False
        ),
    ]
    
    policy = GovernancePolicy()
    actions = policy.generate_actions(test_items)
    
    print(f"\n生成了 {len(actions)} 个治理操作:")
    for action in actions:
        print(f"  [{action.status}] {action.action.value}: {action.item.name}")
    
    print("\n策略摘要:")
    summary = policy.get_summary()
    print(f"  待审批: {summary['pending']['count']} 项, {summary['pending']['size_formatted']}")
    print(f"  已批准: {summary['approved']['count']} 项, {summary['approved']['size_formatted']}")

