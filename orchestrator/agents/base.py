"""
AI Agent基类
AI Agent Base Class

定义所有AI Agent的基础接口和行为
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import asyncio
import logging

from ..devices.base import BaseDevice


logger = logging.getLogger(__name__)


class AgentRole(Enum):
    """Agent角色枚举"""
    COORDINATOR = "coordinator"      # 协调者 - 总体协调
    PLANNER = "planner"              # 规划者 - 任务规划
    LEARNER = "learner"              # 学习者 - 行为学习
    ENVIRONMENT = "environment"      # 环境Agent - 环境监测
    DEVICE = "device"                # 设备Agent - 设备管理
    ENERGY = "energy"                # 能源Agent - 能源优化
    SECURITY = "security"            # 安全Agent - 安全监控
    HEALTH = "health"                # 健康Agent - 用户健康
    CUSTOM = "custom"                # 自定义


class AgentState(Enum):
    """Agent状态枚举"""
    IDLE = "idle"
    THINKING = "thinking"
    ACTING = "acting"
    WAITING = "waiting"
    ERROR = "error"


@dataclass
class AgentTask:
    """Agent任务"""
    task_id: str
    description: str
    priority: int = 0
    created_at: datetime = field(default_factory=datetime.now)
    deadline: Optional[datetime] = None
    params: Dict[str, Any] = field(default_factory=dict)
    status: str = "pending"
    result: Any = None
    error: Optional[str] = None


@dataclass
class AgentMessage:
    """Agent间通信消息"""
    sender: str
    receiver: str
    message_type: str
    content: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)
    reply_to: Optional[str] = None


@dataclass
class AgentMemory:
    """Agent记忆"""
    memories: List[Dict[str, Any]] = field(default_factory=list)
    max_size: int = 1000

    def add(self, memory: Dict[str, Any]):
        """添加记忆"""
        memory["timestamp"] = datetime.now().isoformat()
        self.memories.append(memory)
        if len(self.memories) > self.max_size:
            self.memories = self.memories[-self.max_size:]

    def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """搜索记忆"""
        # 简单的关键词搜索，实际应用中可以使用向量搜索
        results = []
        query_lower = query.lower()
        for memory in self.memories:
            content = str(memory.get("content", "")).lower()
            if query_lower in content:
                results.append(memory)
                if len(results) >= limit:
                    break
        return results

    def get_recent(self, n: int = 10) -> List[Dict[str, Any]]:
        """获取最近的记忆"""
        return self.memories[-n:]


class BaseAgent(ABC):
    """
    AI Agent基类

    所有具体Agent实现都必须继承此类
    """

    def __init__(
        self,
        agent_id: str,
        name: str,
        role: AgentRole,
        config: Dict[str, Any] = None
    ):
        self.agent_id = agent_id
        self.name = name
        self.role = role
        self.config = config or {}

        self.state = AgentState.IDLE
        self.memory = AgentMemory()
        self.tasks: List[AgentTask] = []
        self.message_queue: asyncio.Queue = asyncio.Queue()

        self._running = False
        self._message_handlers: Dict[str, Callable] = {}
        self._task_callbacks: List[Callable] = []

    @abstractmethod
    async def think(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Agent思考过程
        这是每个Agent的核心逻辑

        Args:
            context: 上下文信息，包括：
                - devices: 可用设备列表
                - user_state: 用户状态
                - environment: 环境信息
                - messages: 收到的消息
                - task: 当前任务（如果有）

        Returns:
            思考结果，包括：
                - actions: 要执行的动作列表
                - decisions: 做出的决策
                - messages: 要发送的消息
        """
        pass

    @abstractmethod
    async def act(self, actions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Agent执行动作

        Args:
            actions: 动作列表

        Returns:
            执行结果列表
        """
        pass

    async def start(self):
        """启动Agent"""
        if self._running:
            return

        self._running = True
        logger.info(f"Starting agent: {self.name} ({self.role.value})")

        # 启动消息处理循环
        asyncio.create_task(self._message_loop())

        # 调用子类的启动逻辑
        await self.on_start()

    async def stop(self):
        """停止Agent"""
        if not self._running:
            return

        self._running = False
        logger.info(f"Stopping agent: {self.name}")

        # 调用子类的停止逻辑
        await self.on_stop()

    async def on_start(self):
        """Agent启动时的钩子方法"""
        pass

    async def on_stop(self):
        """Agent停止时的钩子方法"""
        pass

    async def receive_message(self, message: AgentMessage):
        """
        接收消息

        Args:
            message: 消息对象
        """
        await self.message_queue.put(message)

    async def send_message(self, receiver: str, message_type: str, content: Dict[str, Any]):
        """
        发送消息（需要由编排器实现路由）

        Args:
            receiver: 接收者Agent ID
            message_type: 消息类型
            content: 消息内容
        """
        message = AgentMessage(
            sender=self.agent_id,
            receiver=receiver,
            message_type=message_type,
            content=content
        )
        # 消息路由由编排器处理
        await self._route_message(message)

    async def _route_message(self, message: AgentMessage):
        """
        路由消息（由子类或编排器重写）

        Args:
            message: 消息对象
        """
        # 默认实现：添加到队列
        await self.message_queue.put(message)

    async def _message_loop(self):
        """消息处理循环"""
        while self._running:
            try:
                message = await asyncio.wait_for(
                    self.message_queue.get(),
                    timeout=1.0
                )

                # 处理消息
                await self._handle_message(message)

            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Error in message loop for {self.name}: {e}")

    async def _handle_message(self, message: AgentMessage):
        """
        处理收到的消息

        Args:
            message: 消息对象
        """
        # 记录到记忆
        self.memory.add({
            "type": "message_received",
            "from": message.sender,
            "message_type": message.message_type,
            "content": message.content
        })

        # 查找处理器
        handler = self._message_handlers.get(message.message_type)
        if handler:
            try:
                await handler(message)
            except Exception as e:
                logger.error(f"Error handling message {message.message_type}: {e}")
        else:
            logger.warning(f"No handler for message type: {message.message_type}")

    def register_message_handler(self, message_type: str, handler: Callable):
        """
        注册消息处理器

        Args:
            message_type: 消息类型
            handler: 处理函数
        """
        self._message_handlers[message_type] = handler

    async def add_task(
        self,
        description: str,
        priority: int = 0,
        deadline: Optional[datetime] = None,
        params: Dict[str, Any] = None
    ) -> AgentTask:
        """
        添加任务

        Args:
            description: 任务描述
            priority: 优先级（数字越大优先级越高）
            deadline: 截止时间
            params: 任务参数

        Returns:
            创建的任务对象
        """
        task = AgentTask(
            task_id=f"{self.agent_id}_{datetime.now().timestamp()}",
            description=description,
            priority=priority,
            deadline=deadline,
            params=params or {}
        )

        self.tasks.append(task)
        self.tasks.sort(key=lambda t: (t.deadline or datetime.max, -t.priority))

        # 记录到记忆
        self.memory.add({
            "type": "task_added",
            "task_id": task.task_id,
            "description": description
        })

        return task

    async def process_tasks(self, context: Dict[str, Any]):
        """
        处理任务队列

        Args:
            context: 上下文信息
        """
        while self.tasks and self._running:
            task = self.tasks.pop(0)

            if task.deadline and datetime.now() > task.deadline:
                task.status = "expired"
                task.error = "Deadline exceeded"
                continue

            try:
                task.status = "processing"
                self.state = AgentState.THINKING

                # 思考
                think_result = await self.think({
                    **context,
                    "task": task
                })

                # 执行
                if think_result.get("actions"):
                    self.state = AgentState.ACTING
                    action_results = await self.act(think_result["actions"])
                    task.result = action_results

                task.status = "completed"

                # 通知回调
                for callback in self._task_callbacks:
                    await callback(task)

            except Exception as e:
                logger.error(f"Error processing task {task.task_id}: {e}")
                task.status = "failed"
                task.error = str(e)

            finally:
                self.state = AgentState.IDLE

    def register_task_callback(self, callback: Callable):
        """
        注册任务完成回调

        Args:
            callback: 回调函数
        """
        self._task_callbacks.append(callback)

    async def learn(self, experience: Dict[str, Any]):
        """
        从经验中学习

        Args:
            experience: 经验数据
        """
        # 记录到记忆
        self.memory.add({
            "type": "experience",
            "data": experience
        })

        # 调用子类的学习逻辑
        await self._learn(experience)

    async def _learn(self, experience: Dict[str, Any]):
        """
        具体的学习逻辑（由子类实现）

        Args:
            experience: 经验数据
        """
        pass

    def get_state(self) -> Dict[str, Any]:
        """
        获取Agent状态

        Returns:
            状态字典
        """
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "role": self.role.value,
            "state": self.state.value,
            "task_count": len(self.tasks),
            "memory_size": len(self.memory.memories),
            "config": self.config
        }

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} {self.agent_id} ({self.name})>"
