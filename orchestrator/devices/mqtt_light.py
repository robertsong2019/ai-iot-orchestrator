"""
MQTT灯光设备实现
MQTT Light Device Implementation

这是一个基于MQTT协议的灯光设备实现示例
"""

import asyncio
import json
import logging
from typing import Any, Dict, Optional
from datetime import datetime

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from .base import BaseDevice, DeviceType, DeviceCapability, DeviceInfo, DeviceState


logger = logging.getLogger(__name__)


class MqttLightDevice(BaseDevice):
    """
    MQTT灯光设备

    支持的MQTT主题结构：
    - {topic_prefix}/command: 接收命令
    - {topic_prefix}/state: 发布状态
    - {topic_prefix}/attributes: 发布属性
    """

    def __init__(
        self,
        device_info: DeviceInfo,
        mqtt_broker: str = "localhost",
        mqtt_port: int = 1883,
        mqtt_username: Optional[str] = None,
        mqtt_password: Optional[str] = None,
        topic_prefix: str = "home/living_room/light"
    ):
        super().__init__(device_info)

        if mqtt is None:
            raise ImportError("paho-mqtt is required. Install with: pip install paho-mqtt")

        self.mqtt_broker = mqtt_broker
        self.mqtt_port = mqtt_port
        self.mqtt_username = mqtt_username
        self.mqtt_password = mqtt_password
        self.topic_prefix = topic_prefix

        self.client: Optional[mqtt.Client] = None
        self._connected = False
        self._command_response: Optional[Dict[str, Any]] = None
        self._command_event = asyncio.Event()

    async def connect(self) -> bool:
        """连接到MQTT代理和设备"""
        try:
            # 创建MQTT客户端
            self.client = mqtt.Client(
                client_id=f"orchestrator_{self.info.device_id}",
                protocol=mqtt.MQTTv311
            )

            # 设置回调
            self.client.on_connect = self._on_connect
            self.client.on_message = self._on_message
            self.client.on_disconnect = self._on_disconnect

            # 认证
            if self.mqtt_username and self.mqtt_password:
                self.client.username_pw_set(
                    self.mqtt_username,
                    self.mqtt_password
                )

            # 连接到代理
            await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.client.connect(self.mqtt_broker, self.mqtt_port, 60)
            )

            # 启动网络循环
            self.client.loop_start()

            # 等待连接
            for _ in range(50):  # 5秒超时
                if self._connected:
                    break
                await asyncio.sleep(0.1)

            if not self._connected:
                await self._update_status(DeviceState.ERROR, "MQTT connection timeout")
                return False

            # 订阅状态和属性主题
            await self._subscribe()

            # 更新状态
            await self._update_status(DeviceState.ONLINE)

            logger.info(f"Connected to MQTT device: {self.info.name}")
            return True

        except Exception as e:
            logger.error(f"Failed to connect to MQTT device {self.info.name}: {e}")
            await self._update_status(DeviceState.ERROR, str(e))
            return False

    async def disconnect(self) -> bool:
        """断开连接"""
        try:
            if self.client:
                await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self.client.disconnect()
                )
                self.client.loop_stop()
                self.client = None

            self._connected = False
            await self._update_status(DeviceState.OFFLINE)
            return True

        except Exception as e:
            logger.error(f"Error disconnecting MQTT device {self.info.name}: {e}")
            return False

    async def read_property(self, property_name: str) -> Any:
        """读取设备属性"""
        if not self._connected:
            raise ConnectionError(f"Device {self.info.name} is not connected")

        # 检查属性是否存在
        capability = self._get_capability(property_name)
        if not capability:
            raise ValueError(f"Unknown property: {property_name}")

        if not capability.readable:
            raise ValueError(f"Property {property_name} is not readable")

        # 从缓存的状态中读取
        return self.status.properties.get(property_name)

    async def write_property(self, property_name: str, value: Any) -> bool:
        """写入设备属性"""
        if not self._connected:
            raise ConnectionError(f"Device {self.info.name} is not connected")

        # 检查属性是否存在
        capability = self._get_capability(property_name)
        if not capability:
            raise ValueError(f"Unknown property: {property_name}")

        if not capability.writable:
            raise ValueError(f"Property {property_name} is not writable")

        # 验证值
        if capability.type == "number":
            try:
                value = float(value)
                if capability.min_value is not None and value < capability.min_value:
                    raise ValueError(f"Value {value} below minimum {capability.min_value}")
                if capability.max_value is not None and value > capability.max_value:
                    raise ValueError(f"Value {value} above maximum {capability.max_value}")
            except (ValueError, TypeError):
                raise ValueError(f"Invalid number value: {value}")

        elif capability.type == "boolean":
            if isinstance(value, str):
                value = value.lower() in ("true", "on", "1", "yes")

        # 发送命令
        payload = {property_name: value}
        success = await self._send_command(payload)

        if success:
            # 更新本地状态
            self.status.properties[property_name] = value
            await self._notify_callbacks("property_changed", {
                "property": property_name,
                "value": value
            })

        return success

    async def execute_command(self, command: str, params: Dict[str, Any] = None) -> Any:
        """执行设备命令"""
        if not self._connected:
            raise ConnectionError(f"Device {self.info.name} is not connected")

        payload = {"command": command}
        if params:
            payload.update(params)

        success = await self._send_command(payload)
        return success

    async def _send_command(self, payload: Dict[str, Any], timeout: float = 5.0) -> bool:
        """
        发送命令到设备并等待响应

        Args:
            payload: 命令负载
            timeout: 超时时间（秒）

        Returns:
            是否成功
        """
        try:
            # 重置事件和响应
            self._command_event.clear()
            self._command_response = None

            # 发布命令
            topic = f"{self.topic_prefix}/command"
            message = json.dumps(payload)

            await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.client.publish(topic, message, qos=1)
            )

            # 等待响应
            try:
                await asyncio.wait_for(self._command_event.wait(), timeout=timeout)
                return self._command_response.get("success", False)
            except asyncio.TimeoutError:
                logger.warning(f"Command timeout for device {self.info.name}")
                return False

        except Exception as e:
            logger.error(f"Error sending command to {self.info.name}: {e}")
            return False

    async def _subscribe(self):
        """订阅状态和属性主题"""
        topics = [
            f"{self.topic_prefix}/state",
            f"{self.topic_prefix}/attributes"
        ]

        for topic in topics:
            await asyncio.get_event_loop().run_in_executor(
                None,
                lambda t=topic: self.client.subscribe(t, qos=1)
            )

    def _on_connect(self, client, userdata, flags, rc):
        """MQTT连接回调"""
        if rc == 0:
            self._connected = True
            logger.info(f"MQTT connected: {self.info.name}")
        else:
            logger.error(f"MQTT connection failed with code {rc}")

    def _on_disconnect(self, client, userdata, rc):
        """MQTT断开连接回调"""
        self._connected = False
        logger.info(f"MQTT disconnected: {self.info.name}")
        asyncio.create_task(self._update_status(DeviceState.OFFLINE))

    def _on_message(self, client, userdata, msg):
        """MQTT消息接收回调"""
        try:
            topic = msg.topic
            payload = json.loads(msg.payload.decode())

            # 处理状态更新
            if topic.endswith("/state"):
                self.status.properties.update(payload)
                asyncio.create_task(
                    self._notify_callbacks("state_updated", payload)
                )

            # 处理属性更新
            elif topic.endswith("/attributes"):
                self.status.properties.update(payload)
                asyncio.create_task(
                    self._notify_callbacks("attributes_updated", payload)
                )

            # 处理命令响应
            elif topic.endswith("/command/response"):
                self._command_response = payload
                self._command_event.set()

        except Exception as e:
            logger.error(f"Error processing MQTT message: {e}")

    def _get_capability(self, property_name: str) -> Optional[DeviceCapability]:
        """获取属性的能力描述"""
        for cap in self.info.capabilities:
            if cap.name == property_name:
                return cap
        return None


def create_mqtt_light(
    device_id: str,
    name: str,
    mqtt_broker: str = "localhost",
    mqtt_port: int = 1883,
    topic_prefix: str = None,
    **kwargs
) -> MqttLightDevice:
    """
    创建MQTT灯光设备的工厂函数

    Args:
        device_id: 设备ID
        name: 设备名称
        mqtt_broker: MQTT代理地址
        mqtt_port: MQTT代理端口
        topic_prefix: MQTT主题前缀（默认为 home/{device_id}）
        **kwargs: 其他参数

    Returns:
        MqttLightDevice实例
    """
    if topic_prefix is None:
        topic_prefix = f"home/{device_id}"

    # 定义设备信息
    device_info = DeviceInfo(
        device_id=device_id,
        name=name,
        device_type=DeviceType.LIGHT,
        manufacturer="Generic",
        model="MQTT Light",
        capabilities=[
            DeviceCapability(
                name="state",
                type="boolean",
                readable=True,
                writable=True,
                description="开关状态"
            ),
            DeviceCapability(
                name="brightness",
                type="number",
                readable=True,
                writable=True,
                unit="%",
                min_value=0,
                max_value=100,
                description="亮度"
            ),
            DeviceCapability(
                name="color",
                type="string",
                readable=True,
                writable=True,
                description="颜色（HEX格式）"
            ),
            DeviceCapability(
                name="color_temp",
                type="number",
                readable=True,
                writable=True,
                unit="K",
                min_value=2000,
                max_value=9000,
                description="色温"
            )
        ]
    )

    return MqttLightDevice(
        device_info=device_info,
        mqtt_broker=mqtt_broker,
        mqtt_port=mqtt_port,
        topic_prefix=topic_prefix,
        **kwargs
    )
