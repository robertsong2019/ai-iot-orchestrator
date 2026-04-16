"""
Agent layer tests for AI IoT Orchestrator
测试 Agent 抽象层的功能
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from orchestrator.agents.base import (
    BaseAgent, AgentRole, AgentState, AgentTask,
    AgentMessage, AgentMemory
)


class MockAgent(BaseAgent):
    """Mock agent for testing"""

    def __init__(self, agent_id: str, name: str, role: AgentRole, config: dict = None):
        super().__init__(agent_id, name, role, config)
        self.think_results = []
        self.act_results = []
        self._started = False
        self._stopped = False

    async def think(self, context: dict) -> dict:
        """Mock think implementation"""
        result = {
            "actions": [{"type": "mock_action", "data": "test"}],
            "decisions": {"decision": "test"},
            "messages": []
        }
        self.think_results.append(result)
        return result

    async def act(self, actions: list) -> list:
        """Mock act implementation"""
        results = [{"action": a, "status": "success"} for a in actions]
        self.act_results.extend(results)
        return results

    async def on_start(self):
        """Override on_start"""
        self._started = True

    async def on_stop(self):
        """Override on_stop"""
        self._stopped = True


class TestAgentRole:
    """测试 Agent 角色枚举"""

    def test_all_roles_defined(self):
        roles = [
            AgentRole.COORDINATOR,
            AgentRole.PLANNER,
            AgentRole.LEARNER,
            AgentRole.ENVIRONMENT,
            AgentRole.DEVICE,
            AgentRole.ENERGY,
            AgentRole.SECURITY,
            AgentRole.HEALTH,
            AgentRole.CUSTOM
        ]
        assert len(roles) == 9

    def test_role_values(self):
        assert AgentRole.COORDINATOR.value == "coordinator"
        assert AgentRole.PLANNER.value == "planner"
        assert AgentRole.ENVIRONMENT.value == "environment"


class TestAgentState:
    """测试 Agent 状态枚举"""

    def test_all_states_defined(self):
        states = [
            AgentState.IDLE,
            AgentState.THINKING,
            AgentState.ACTING,
            AgentState.WAITING,
            AgentState.ERROR
        ]
        assert len(states) == 5

    def test_state_values(self):
        assert AgentState.IDLE.value == "idle"
        assert AgentState.THINKING.value == "thinking"
        assert AgentState.ACTING.value == "acting"


class TestAgentTask:
    """测试 Agent 任务"""

    def test_create_task(self):
        task = AgentTask(
            task_id="task-001",
            description="Test task"
        )
        assert task.task_id == "task-001"
        assert task.description == "Test task"
        assert task.priority == 0
        assert task.status == "pending"
        assert task.result is None

    def test_task_with_priority(self):
        task = AgentTask(
            task_id="task-002",
            description="High priority task",
            priority=10
        )
        assert task.priority == 10

    def test_task_with_deadline(self):
        deadline = datetime.now() + timedelta(hours=1)
        task = AgentTask(
            task_id="task-003",
            description="Task with deadline",
            deadline=deadline
        )
        assert task.deadline == deadline

    def test_task_with_params(self):
        task = AgentTask(
            task_id="task-004",
            description="Task with params",
            params={"param1": "value1", "param2": 42}
        )
        assert task.params["param1"] == "value1"
        assert task.params["param2"] == 42


class TestAgentMessage:
    """测试 Agent 消息"""

    def test_create_message(self):
        message = AgentMessage(
            sender="agent-001",
            receiver="agent-002",
            message_type="test",
            content={"data": "test"}
        )
        assert message.sender == "agent-001"
        assert message.receiver == "agent-002"
        assert message.message_type == "test"
        assert message.content["data"] == "test"

    def test_message_with_reply_to(self):
        message = AgentMessage(
            sender="agent-001",
            receiver="agent-002",
            message_type="reply",
            content={"answer": "test"},
            reply_to="msg-001"
        )
        assert message.reply_to == "msg-001"


class TestAgentMemory:
    """测试 Agent 记忆"""

    def test_add_memory(self):
        memory = AgentMemory()
        memory.add({"type": "test", "content": "test content"})
        assert len(memory.memories) == 1
        assert memory.memories[0]["type"] == "test"

    def test_memory_has_timestamp(self):
        memory = AgentMemory()
        memory.add({"type": "test"})
        assert "timestamp" in memory.memories[0]

    def test_search_memory(self):
        memory = AgentMemory()
        memory.add({"type": "test", "content": "AI technology trends"})
        memory.add({"type": "test", "content": "Machine learning advances"})

        results = memory.search("AI")
        assert len(results) == 1
        assert "AI technology" in results[0]["content"]

    def test_search_memory_limit(self):
        memory = AgentMemory()
        for i in range(5):
            memory.add({"type": "test", "content": f"Test content {i}"})

        results = memory.search("Test", limit=2)
        assert len(results) == 2

    def test_get_recent_memories(self):
        memory = AgentMemory()
        for i in range(15):
            memory.add({"type": "test", "value": i})

        recent = memory.get_recent(10)
        assert len(recent) == 10
        # Should get last 10 items
        assert recent[0]["value"] == 5
        assert recent[9]["value"] == 14

    def test_memory_max_size(self):
        memory = AgentMemory(max_size=5)
        for i in range(10):
            memory.add({"type": "test", "value": i})

        assert len(memory.memories) == 5
        # Should keep last 5 items
        assert memory.memories[0]["value"] == 5
        assert memory.memories[4]["value"] == 9


class TestBaseAgent:
    """测试 BaseAgent 基类"""

    @pytest.fixture
    def agent(self):
        return MockAgent(
            agent_id="agent-001",
            name="Test Agent",
            role=AgentRole.COORDINATOR,
            config={"test_param": "test_value"}
        )

    def test_agent_initialization(self, agent):
        assert agent.agent_id == "agent-001"
        assert agent.name == "Test Agent"
        assert agent.role == AgentRole.COORDINATOR
        assert agent.config["test_param"] == "test_value"
        assert agent.state == AgentState.IDLE
        assert len(agent.tasks) == 0
        assert len(agent.memory.memories) == 0

    def test_agent_state(self, agent):
        state = agent.get_state()
        assert state["agent_id"] == "agent-001"
        assert state["name"] == "Test Agent"
        assert state["role"] == "coordinator"
        assert state["state"] == "idle"

    def test_repr(self, agent):
        repr_str = repr(agent)
        assert "MockAgent" in repr_str
        assert "agent-001" in repr_str
        assert "Test Agent" in repr_str

    @pytest.mark.asyncio
    async def test_start_agent(self, agent):
        await agent.start()
        assert agent._running is True
        assert agent._started is True

    @pytest.mark.asyncio
    async def test_stop_agent(self, agent):
        await agent.start()
        await agent.stop()
        assert agent._running is False
        assert agent._stopped is True

    @pytest.mark.asyncio
    async def test_double_start(self, agent):
        await agent.start()
        await agent.start()  # Should not raise
        assert agent._running is True

    @pytest.mark.asyncio
    async def test_double_stop(self, agent):
        await agent.start()
        await agent.stop()
        await agent.stop()  # Should not raise
        assert agent._running is False

    @pytest.mark.asyncio
    async def test_think(self, agent):
        context = {"test": "data"}
        result = await agent.think(context)
        assert "actions" in result
        assert "decisions" in result
        assert len(agent.think_results) == 1

    @pytest.mark.asyncio
    async def test_act(self, agent):
        actions = [{"type": "test"}]
        results = await agent.act(actions)
        assert len(results) == 1
        assert results[0]["status"] == "success"
        assert len(agent.act_results) == 1


class TestAgentTasks:
    """测试 Agent 任务管理"""

    @pytest.fixture
    def agent(self):
        return MockAgent(
            agent_id="agent-001",
            name="Test Agent",
            role=AgentRole.PLANNER
        )

    @pytest.mark.asyncio
    async def test_add_task(self, agent):
        task = await agent.add_task("Test task description")
        assert task.task_id is not None
        assert task.description == "Test task description"
        assert task.status == "pending"
        assert len(agent.tasks) == 1

    @pytest.mark.asyncio
    async def test_add_task_with_priority(self, agent):
        await agent.add_task("Low priority", priority=1)
        await agent.add_task("High priority", priority=10)

        assert agent.tasks[0].priority == 10  # High priority first
        assert agent.tasks[1].priority == 1   # Low priority second

    @pytest.mark.asyncio
    async def test_add_task_with_deadline(self, agent):
        deadline = datetime.now() + timedelta(hours=2)
        task = await agent.add_task(
            "Task with deadline",
            deadline=deadline
        )
        assert task.deadline == deadline

    @pytest.mark.asyncio
    async def test_process_tasks(self, agent):
        await agent.start()  # Agent needs to be running for task processing
        await agent.add_task("Test task 1")
        await agent.add_task("Test task 2")

        context = {"test": "context"}
        await agent.process_tasks(context)

        assert len(agent.tasks) == 0  # All tasks processed
        assert len(agent.think_results) == 2
        assert len(agent.act_results) == 2
        await agent.stop()

    @pytest.mark.asyncio
    async def test_process_expired_task(self, agent):
        await agent.start()  # Agent needs to be running
        # Create an expired task
        deadline = datetime.now() - timedelta(hours=1)
        task = await agent.add_task("Expired task", deadline=deadline)

        context = {}
        await agent.process_tasks(context)

        # Task should be marked as expired
        assert task.status == "expired"
        assert "Deadline exceeded" in task.error
        await agent.stop()

    @pytest.mark.asyncio
    async def test_task_callback(self, agent):
        await agent.start()  # Agent needs to be running
        callback_called = []

        async def task_callback(task):
            callback_called.append(task.task_id)

        agent.register_task_callback(task_callback)
        await agent.add_task("Callback test task")

        context = {}
        await agent.process_tasks(context)

        assert len(callback_called) == 1
        await agent.stop()


class TestAgentMessages:
    """测试 Agent 消息处理"""

    @pytest.fixture
    def agent(self):
        return MockAgent(
            agent_id="agent-001",
            name="Test Agent",
            role=AgentRole.COORDINATOR
        )

    @pytest.mark.asyncio
    async def test_receive_message(self, agent):
        message = AgentMessage(
            sender="agent-002",
            receiver="agent-001",
            message_type="test",
            content={"data": "test"}
        )
        await agent.receive_message(message)

        # Message should be in queue
        assert not agent.message_queue.empty()

    @pytest.mark.asyncio
    async def test_register_message_handler(self, agent):
        await agent.start()  # Agent needs to be running for message processing
        handler_called = []

        async def handler(message):
            handler_called.append(message.message_type)

        agent.register_message_handler("test", handler)

        message = AgentMessage(
            sender="agent-002",
            receiver="agent-001",
            message_type="test",
            content={}
        )
        await agent.receive_message(message)

        # Wait a bit for message processing
        await asyncio.sleep(0.2)

        assert len(handler_called) == 1
        assert handler_called[0] == "test"
        await agent.stop()

    @pytest.mark.asyncio
    async def test_message_handler_not_found(self, agent):
        # Should not raise error
        message = AgentMessage(
            sender="agent-002",
            receiver="agent-001",
            message_type="unknown_type",
            content={}
        )
        await agent.receive_message(message)
        await asyncio.sleep(0.1)
        # Just verify it doesn't crash


class TestAgentLearning:
    """测试 Agent 学习功能"""

    @pytest.fixture
    def agent(self):
        return MockAgent(
            agent_id="agent-001",
            name="Test Agent",
            role=AgentRole.LEARNER
        )

    @pytest.mark.asyncio
    async def test_learn(self, agent):
        experience = {
            "action": "test_action",
            "result": "success",
            "context": {}
        }
        await agent.learn(experience)

        # Experience should be in memory
        memories = agent.memory.memories
        assert len(memories) == 1
        assert memories[0]["type"] == "experience"


class TestAgentEdgeCases:
    """测试 Agent 边界情况"""

    @pytest.fixture
    def agent(self):
        return MockAgent(
            agent_id="agent-001",
            name="Test Agent",
            role=AgentRole.COORDINATOR
        )

    @pytest.mark.asyncio
    async def test_process_no_tasks(self, agent):
        context = {}
        await agent.process_tasks(context)
        # Should not raise
        assert len(agent.tasks) == 0

    @pytest.mark.asyncio
    async def test_process_task_with_error(self, agent):
        await agent.start()  # Agent needs to be running
        # Override think to raise error
        original_think = agent.think

        async def failing_think(context):
            raise Exception("Test error")

        agent.think = failing_think

        await agent.add_task("Failing task")
        context = {}
        await agent.process_tasks(context)

        # Task should be marked as failed
        assert len(agent.tasks) == 0  # Task removed after processing
        await agent.stop()

    @pytest.mark.asyncio
    async def test_multiple_message_handlers(self, agent):
        await agent.start()  # Agent needs to be running
        handlers_called = []

        async def handler1(message):
            handlers_called.append("handler1")

        async def handler2(message):
            handlers_called.append("handler2")

        agent.register_message_handler("test", handler1)
        agent.register_message_handler("test", handler2)  # Overwrites

        message = AgentMessage(
            sender="agent-002",
            receiver="agent-001",
            message_type="test",
            content={}
        )
        await agent.receive_message(message)
        await asyncio.sleep(0.2)

        # Only handler2 should be called (overwrites handler1)
        assert len(handlers_called) == 1
        assert handlers_called[0] == "handler2"
        await agent.stop()
