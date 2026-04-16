"""
设备抽象层 - 统一的设备接口
Device Abstraction Layer - Unified Device Interface

这个模块定义了所有IoT设备的基础接口，屏蔽不同协议和厂商的差异。
"""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
import asyncio


class DeviceType(Enum):
    """设备类型枚举"""
    LIGHT = "light"              # 灯光
    SENSOR = "sensor"            # 传感器
    SWITCH = "switch"            # 开关
    THERMOSTAT = "thermostat"    # 温控器
    CAMERA = "camera"            # 摄像头
    LOCK = "lock"                # 门锁
    CURTAIN = "curtain"          # 窗帘
    APPLIANCE = "appliance"      # 家电
    ACTUATOR = "actuator"        # 执行器
    GATEWAY = "gateway"          # 网关
    UNKNOWN = "unknown"          # 未知


class DeviceState(Enum):
    """设备状态枚举"""
    ONLINE = "online"
    OFFLINE = "offline"
    ERROR = "error"
    UPDATING = "updating"
    DISCOVERING = "discovering"


@dataclass
class DeviceCapability:
    """设备能力描述"""
    name: str
    type: str  # boolean, number, string, enum, array
    readable: bool = True
    writable: bool = True
    unit: Optional[str] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    enum_values: Optional[List[str]] = None
    description: str = ""


@dataclass
class DeviceInfo:
    """设备基本信息"""
    device_id: str
    name: str
    device_type: DeviceType
    manufacturer: str = ""
    model: str = ""
    firmware_version: str = ""
    location: str = ""
    capabilities: List[DeviceCapability] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DeviceStatus:
    """设备状态"""
    state: DeviceState
    last_seen: datetime
    properties: Dict[str, Any] = field(default_factory=list)
    error_message: Optional[str] = None


class BaseDevice(ABC):
    """
    设备基类
    所有具体设备实现都必须继承此类
    """

    def __init__(self, device_info: DeviceInfo):
        self.info = device_info
        self.status = DeviceStatus(
            state=DeviceState.DISCOVERING,
            last_seen=datetime.now()
        )
        self._event_callbacks: List[Callable] = []
        self._lock = asyncio.Lock()

    @abstractmethod
    async def connect(self) -> bool:
        """
        连接设备

        Returns:
            bool: 连接是否成功
        """
        pass

    @abstractmethod
    async def disconnect(self) -> bool:
        """
        断开设备连接

        Returns:
            bool: 断开是否成功
        """
        pass

    @abstractmethod
    async def read_property(self, property_name: str) -> Any:
        """
        读取设备属性

        Args:
            property_name: 属性名称

        Returns:
            属性值

        Raises:
            ValueError: 属性不存在或不可读
            ConnectionError: 设备未连接
        """
        pass

    @abstractmethod
    async def write_property(self, property_name: str, value: Any) -> bool:
        """
        写入设备属性

        Args:
            property_name: 属性名称
            value: 属性值

        Returns:
            bool: 写入是否成功

        Raises:
            ValueError: 属性不存在或不可写
            ConnectionError: 设备未连接
        """
        pass

    @abstractmethod
    async def execute_command(self, command: str, params: Dict[str, Any] = None) -> Any:
        """
        执行设备命令

        Args:
            command: 命令名称
            params: 命令参数

        Returns:
            命令执行结果
        """
        pass

    async def get_all_properties(self) -> Dict[str, Any]:
        """
        获取所有可读属性

        Returns:
            所有属性的字典
        """
        properties = {}
        for capability in self.info.capabilities:
            if capability.readable:
                try:
                    properties[capability.name] = await self.read_property(capability.name)
                except Exception as e:
                    properties[capability.name] = f"Error: {str(e)}"
        return properties

    async def set_multiple_properties(self, properties: Dict[str, Any]) -> Dict[str, bool]:
        """
        批量设置属性

        Args:
            properties: 属性名到值的映射

        Returns:
            每个属性设置结果的映射
        """
        results = {}
        for name, value in properties.items():
            try:
                results[name] = await self.write_property(name, value)
            except Exception as e:
                results[name] = False
        return results

    def register_callback(self, callback: Callable):
        """
        注册状态变化回调

        Args:
            callback: 回调函数，签名为 callback(device, event_type, data)
        """
        self._event_callbacks.append(callback)

    def unregister_callback(self, callback: Callable):
        """
        注销状态变化回调

        Args:
            callback: 要注销的回调函数
        """
        if callback in self._event_callbacks:
            self._event_callbacks.remove(callback)

    async def _notify_callbacks(self, event_type: str, data: Any = None):
        """
        通知所有注册的回调

        Args:
            event_type: 事件类型
            data: 事件数据
        """
        for callback in self._event_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(self, event_type, data)
                else:
                    callback(self, event_type, data)
            except Exception as e:
                print(f"Error in callback: {e}")

    async def _update_status(self, state: DeviceState, error_message: str = None):
        """
        更新设备状态

        Args:
            state: 新状态
            error_message: 错误信息（如果有）
        """
        async with self._lock:
            self.status.state = state
            self.status.last_seen = datetime.now()
            self.status.error_message = error_message

            # 通知回调
            await self._notify_callbacks("status_changed", {
                "state": state.value,
                "error": error_message
            })

    def to_dict(self) -> Dict[str, Any]:
        """
        将设备信息转换为字典

        Returns:
            设备信息的字典表示
        """
        return {
            "device_id": self.info.device_id,
            "name": self.info.name,
            "type": self.info.device_type.value,
            "manufacturer": self.info.manufacturer,
            "model": self.info.model,
            "location": self.info.location,
            "state": self.status.state.value,
            "last_seen": self.status.last_seen.isoformat(),
            "properties": self.status.properties,
            "capabilities": [
                {
                    "name": cap.name,
                    "type": cap.type,
                    "readable": cap.readable,
                    "writable": cap.writable,
                    "unit": cap.unit,
                    "min_value": cap.min_value,
                    "max_value": cap.max_value,
                    "enum_values": cap.enum_values,
                    "description": cap.description
                }
                for cap in self.info.capabilities
            ]
        }

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} {self.info.device_id} ({self.info.name})>"
