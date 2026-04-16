"""
环境Agent - 环境监测与智能调节
Environment Agent - Environment Monitoring and Smart Control

负责监测环境参数（温度、湿度、光照等）并智能调节设备
"""

from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
import logging
import statistics

from .base import BaseAgent, AgentRole, AgentTask
from ..devices.base import BaseDevice, DeviceType


logger = logging.getLogger(__name__)


class EnvironmentAgent(BaseAgent):
    """
    环境Agent

    功能：
    1. 持续监测环境参数（温度、湿度、光照等）
    2. 根据用户偏好和环境状态自动调节设备
    3. 学习用户习惯，提供个性化服务
    4. 预测环境变化，提前做好准备
    """

    def __init__(self, agent_id: str, name: str = "Environment Agent", config: Dict[str, Any] = None):
        super().__init__(agent_id, name, AgentRole.ENVIRONMENT, config)

        # 环境偏好
        self.preferences = config.get("preferences", {
            "temperature": {
                "daytime": {"min": 22, "max": 26},
                "nighttime": {"min": 18, "max": 22},
                "away": {"min": 16, "max": 30}
            },
            "humidity": {"min": 40, "max": 60},
            "lighting": {
                "daytime": {"min": 300, "max": 500},  # lux
                "nighttime": {"min": 0, "max": 100}
            }
        })

        # 环境数据缓存
        self.environment_data = {
            "temperature": [],  # 最近N个温度读数
            "humidity": [],     # 最近N个湿度读数
            "light": [],        # 最近N个光照读数
            "motion": []        # 最近N个运动检测
        }
        self.data_window = config.get("data_window", 60)  # 保留最近60个读数

        # 学习到的用户模式
        self.user_patterns = {}

        # 设备注册表
        self.devices: Dict[str, BaseDevice] = {}

    async def on_start(self):
        """启动时的初始化"""
        # 注册消息处理器
        self.register_message_handler("device_update", self._handle_device_update)
        self.register_message_handler("user_presence", self._handle_user_presence)
        self.register_message_handler("preference_update", self._handle_preference_update)

        # 添加定期监测任务
        await self.add_task(
            description="Monitor environment",
            priority=10,
            params={"interval": 60}  # 每60秒监测一次
        )

    async def think(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        思考并决定要执行的动作

        Args:
            context: 上下文信息

        Returns:
            思考结果
        """
        actions = []
        decisions = {}

        # 获取当前环境数据
        env_state = self._get_environment_state()

        # 根据任务类型决定
        task = context.get("task")
        if task and task.description == "Monitor environment":
            # 定期监测任务
            actions.extend(await _monitor_and_adjust(env_state, context))
        else:
            # 其他任务
            actions.extend(await _process_user_request(env_state, context))

        return {
            "actions": actions,
            "decisions": decisions,
            "analysis": self._analyze_environment(env_state)
        }

    async def act(self, actions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        执行动作

        Args:
            actions: 动作列表

        Returns:
            执行结果
        """
        results = []

        for action in actions:
            try:
                result = await self._execute_action(action)
                results.append({
                    "action": action,
                    "success": True,
                    "result": result
                })
            except Exception as e:
                logger.error(f"Failed to execute action {action}: {e}")
                results.append({
                    "action": action,
                    "success": False,
                    "error": str(e)
                })

        return results

    async def _monitor_and_adjust(self, env_state: Dict[str, Any], context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        监测环境并调整

        Args:
            env_state: 环境状态
            context: 上下文

        Returns:
            动作列表
        """
        actions = []

        # 获取当前时间模式
        time_mode = self._get_time_mode()

        # 检查温度
        if "temperature" in env_state:
            temp = env_state["temperature"]["current"]
            temp_range = self.preferences["temperature"][time_mode]

            if temp < temp_range["min"]:
                actions.append({
                    "type": "adjust_temperature",
                    "target": temp_range["min"],
                    "reason": f"Temperature {temp}°C below minimum {temp_range['min']}°C"
                })
            elif temp > temp_range["max"]:
                actions.append({
                    "type": "adjust_temperature",
                    "target": temp_range["max"],
                    "reason": f"Temperature {temp}°C above maximum {temp_range['max']}°C"
                })

        # 检查湿度
        if "humidity" in env_state:
            humidity = env_state["humidity"]["current"]
            humidity_range = self.preferences["humidity"]

            if humidity < humidity_range["min"]:
                actions.append({
                    "type": "adjust_humidity",
                    "target": humidity_range["min"],
                    "reason": f"Humidity {humidity}% below minimum {humidity_range['min']}%"
                })
            elif humidity > humidity_range["max"]:
                actions.append({
                    "type": "adjust_humidity",
                    "target": humidity_range["max"],
                    "reason": f"Humidity {humidity}% above maximum {humidity_range['max']}%"
                })

        # 检查光照
        if "light" in env_state:
            light = env_state["light"]["current"]
            light_range = self.preferences["lighting"][time_mode]

            if light < light_range["min"]:
                actions.append({
                    "type": "adjust_lighting",
                    "target": light_range["min"],
                    "reason": f"Light level {light} lux below minimum {light_range['min']} lux"
                })

        # 学习用户行为模式
        await self._learn_patterns(env_state)

        return actions

    async def _execute_action(self, action: Dict[str, Any]) -> Any:
        """
        执行单个动作

        Args:
            action: 动作描述

        Returns:
            执行结果
        """
        action_type = action["type"]

        if action_type == "adjust_temperature":
            return await self._adjust_temperature(action["target"])
        elif action_type == "adjust_humidity":
            return await self._adjust_humidity(action["target"])
        elif action_type == "adjust_lighting":
            return await self._adjust_lighting(action["target"])
        else:
            logger.warning(f"Unknown action type: {action_type}")
            return None

    async def _adjust_temperature(self, target: float) -> bool:
        """
        调节温度

        Args:
            target: 目标温度

        Returns:
            是否成功
        """
        # 查找温控器设备
        thermostats = self._find_devices_by_type(DeviceType.THERMOSTAT)

        if not thermostats:
            logger.warning("No thermostat devices found")
            return False

        # 控制第一个温控器
        thermostat = thermostats[0]
        try:
            await thermostat.write_property("target_temperature", target)
            logger.info(f"Adjusted thermostat {thermostat.info.name} to {target}°C")
            return True
        except Exception as e:
            logger.error(f"Failed to adjust temperature: {e}")
            return False

    async def _adjust_humidity(self, target: float) -> bool:
        """
        调节湿度

        Args:
            target: 目标湿度

        Returns:
            是否成功
        """
        # 查找加湿器/除湿机设备
        # 这里假设使用空调的湿度控制
        devices = self._find_devices_by_type(DeviceType.THERMOSTAT)

        if not devices:
            logger.warning("No humidity control devices found")
            return False

        # 控制设备
        device = devices[0]
        try:
            await device.write_property("target_humidity", target)
            logger.info(f"Adjusted humidity to {target}%")
            return True
        except Exception as e:
            logger.error(f"Failed to adjust humidity: {e}")
            return False

    async def _adjust_lighting(self, target: float) -> bool:
        """
        调节光照

        Args:
            target: 目标光照度（lux）

        Returns:
            是否成功
        """
        # 查找灯光设备
        lights = self._find_devices_by_type(DeviceType.LIGHT)

        if not lights:
            logger.warning("No light devices found")
            return False

        # 根据目标光照度计算亮度百分比
        # 假设最大光照度为1000 lux
        brightness = min(100, max(0, int((target / 1000) * 100)))

        # 控制所有灯光
        success = True
        for light in lights:
            try:
                await light.write_property("brightness", brightness)
                logger.info(f"Adjusted light {light.info.name} to {brightness}%")
            except Exception as e:
                logger.error(f"Failed to adjust light {light.info.name}: {e}")
                success = False

        return success

    def _find_devices_by_type(self, device_type: DeviceType) -> List[BaseDevice]:
        """
        查找特定类型的设备

        Args:
            device_type: 设备类型

        Returns:
            设备列表
        """
        return [
            device for device in self.devices.values()
            if device.info.device_type == device_type
        ]

    def _get_environment_state(self) -> Dict[str, Any]:
        """
        获取当前环境状态

        Returns:
            环境状态字典
        """
        state = {}

        # 计算平均值
        if self.environment_data["temperature"]:
            temps = self.environment_data["temperature"]
            state["temperature"] = {
                "current": temps[-1],
                "average": statistics.mean(temps),
                "min": min(temps),
                "max": max(temps)
            }

        if self.environment_data["humidity"]:
            humidity = self.environment_data["humidity"]
            state["humidity"] = {
                "current": humidity[-1],
                "average": statistics.mean(humidity),
                "min": min(humidity),
                "max": max(humidity)
            }

        if self.environment_data["light"]:
            lights = self.environment_data["light"]
            state["light"] = {
                "current": lights[-1],
                "average": statistics.mean(lights),
                "min": min(lights),
                "max": max(lights)
            }

        return state

    def _get_time_mode(self) -> str:
        """
        获取当前时间模式

        Returns:
            "daytime", "nighttime", 或 "away"
        """
        hour = datetime.now().hour

        if 6 <= hour < 22:
            return "daytime"
        else:
            return "nighttime"

    async def _learn_patterns(self, env_state: Dict[str, Any]):
        """
        学习用户行为模式

        Args:
            env_state: 环境状态
        """
        # 简单的模式学习：记录不同时间段的偏好
        hour = datetime.now().hour
        time_key = f"{hour:02d}:00"

        if time_key not in self.user_patterns:
            self.user_patterns[time_key] = {
                "temperature_samples": [],
                "humidity_samples": [],
                "light_samples": []
            }

        if "temperature" in env_state:
            self.user_patterns[time_key]["temperature_samples"].append(
                env_state["temperature"]["current"]
            )

        if "humidity" in env_state:
            self.user_patterns[time_key]["humidity_samples"].append(
                env_state["humidity"]["current"]
            )

        if "light" in env_state:
            self.user_patterns[time_key]["light_samples"].append(
                env_state["light"]["current"]
            )

    def _analyze_environment(self, env_state: Dict[str, Any]) -> Dict[str, Any]:
        """
        分析环境状态

        Args:
            env_state: 环境状态

        Returns:
            分析结果
        """
        analysis = {
            "timestamp": datetime.now().isoformat(),
            "status": "normal",
            "alerts": []
        }

        # 检查异常
        if "temperature" in env_state:
            temp = env_state["temperature"]["current"]
            if temp < 15 or temp > 35:
                analysis["status"] = "warning"
                analysis["alerts"].append(f"Abnormal temperature: {temp}°C")

        if "humidity" in env_state:
            humidity = env_state["humidity"]["current"]
            if humidity < 20 or humidity > 80:
                analysis["status"] = "warning"
                analysis["alerts"].append(f"Abnormal humidity: {humidity}%")

        return analysis

    async def _handle_device_update(self, message):
        """处理设备更新消息"""
        device_data = message.content
        device_id = device_data.get("device_id")

        if device_id and device_data.get("device"):
            self.devices[device_id] = device_data["device"]
            logger.info(f"Registered device: {device_id}")

    async def _handle_user_presence(self, message):
        """处理用户在场消息"""
        presence = message.content.get("presence", "away")
        # 可以根据用户在场状态调整策略
        logger.info(f"User presence changed to: {presence}")

    async def _handle_preference_update(self, message):
        """处理偏好更新消息"""
        new_preferences = message.content.get("preferences", {})
        self.preferences.update(new_preferences)
        logger.info("Preferences updated")

    async def _learn(self, experience: Dict[str, Any]):
        """从经验中学习"""
        # 实现具体的学习逻辑
        # 例如：强化学习、行为模式识别等
        pass

    def register_device(self, device: BaseDevice):
        """
        注册设备

        Args:
            device: 设备对象
        """
        self.devices[device.info.device_id] = device
        logger.info(f"Registered device {device.info.name} with {self.name}")
