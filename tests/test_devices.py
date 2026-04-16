"""
Device layer tests for AI IoT Orchestrator
测试设备抽象层的功能
"""

import pytest
import asyncio
from datetime import datetime
from orchestrator.devices.base import (
    BaseDevice, DeviceType, DeviceState, DeviceInfo,
    DeviceCapability, DeviceStatus
)


class MockDevice(BaseDevice):
    """Mock device for testing"""

    def __init__(self, device_info: DeviceInfo):
        super().__init__(device_info)
        self._connected = False
        self._properties = {
            "power": False,
            "brightness": 50,
            "color": "#FFFFFF"
        }

    async def connect(self) -> bool:
        self._connected = True
        await self._update_status(DeviceState.ONLINE)
        return True

    async def disconnect(self) -> bool:
        self._connected = False
        await self._update_status(DeviceState.OFFLINE)
        return True

    async def read_property(self, property_name: str) -> any:
        if not self._connected:
            raise ConnectionError("Device not connected")
        if property_name not in self._properties:
            raise ValueError(f"Property {property_name} not found")
        return self._properties[property_name]

    async def write_property(self, property_name: str, value: any) -> bool:
        if not self._connected:
            raise ConnectionError("Device not connected")
        if property_name not in self._properties:
            raise ValueError(f"Property {property_name} not found")
        self._properties[property_name] = value
        return True

    async def execute_command(self, command: str, params: dict = None) -> any:
        if not self._connected:
            raise ConnectionError("Device not connected")
        if command == "toggle":
            self._properties["power"] = not self._properties["power"]
            return {"status": "success", "power": self._properties["power"]}
        return {"status": "unknown_command"}


class TestDeviceInfo:
    """测试设备信息"""

    def test_create_device_info(self):
        info = DeviceInfo(
            device_id="test-001",
            name="Test Device",
            device_type=DeviceType.LIGHT,
            manufacturer="Test Co",
            model="T-1000"
        )
        assert info.device_id == "test-001"
        assert info.name == "Test Device"
        assert info.device_type == DeviceType.LIGHT
        assert info.manufacturer == "Test Co"
        assert info.model == "T-1000"

    def test_device_info_with_capabilities(self):
        capabilities = [
            DeviceCapability(
                name="power",
                type="boolean",
                readable=True,
                writable=True
            ),
            DeviceCapability(
                name="brightness",
                type="number",
                readable=True,
                writable=True,
                min_value=0,
                max_value=100
            )
        ]
        info = DeviceInfo(
            device_id="test-002",
            name="Dimmer",
            device_type=DeviceType.LIGHT,
            capabilities=capabilities
        )
        assert len(info.capabilities) == 2
        assert info.capabilities[0].name == "power"
        assert info.capabilities[1].max_value == 100


class TestDeviceCapability:
    """测试设备能力"""

    def test_capability_basic(self):
        cap = DeviceCapability(
            name="temperature",
            type="number",
            readable=True,
            writable=False,
            unit="°C",
            min_value=-20,
            max_value=50
        )
        assert cap.name == "temperature"
        assert cap.type == "number"
        assert cap.readable is True
        assert cap.writable is False
        assert cap.unit == "°C"
        assert cap.min_value == -20
        assert cap.max_value == 50

    def test_capability_enum(self):
        cap = DeviceCapability(
            name="mode",
            type="enum",
            readable=True,
            writable=True,
            enum_values=["auto", "manual", "off"]
        )
        assert cap.enum_values == ["auto", "manual", "off"]


class TestDeviceStatus:
    """测试设备状态"""

    def test_default_status(self):
        status = DeviceStatus(
            state=DeviceState.DISCOVERING,
            last_seen=datetime.now()
        )
        assert status.state == DeviceState.DISCOVERING
        assert status.properties == []
        assert status.error_message is None

    def test_status_with_properties(self):
        status = DeviceStatus(
            state=DeviceState.ONLINE,
            last_seen=datetime.now(),
            properties={"power": True, "brightness": 80}
        )
        assert status.properties["power"] is True
        assert status.properties["brightness"] == 80


class TestMockDevice:
    """测试 Mock 设备"""

    @pytest.fixture
    def device_info(self):
        return DeviceInfo(
            device_id="mock-001",
            name="Mock Light",
            device_type=DeviceType.LIGHT,
            capabilities=[
                DeviceCapability(name="power", type="boolean"),
                DeviceCapability(name="brightness", type="number"),
                DeviceCapability(name="color", type="string")
            ]
        )

    @pytest.fixture
    def device(self, device_info):
        return MockDevice(device_info)

    def test_device_initialization(self, device):
        assert device.info.device_id == "mock-001"
        assert device.info.name == "Mock Light"
        assert device.status.state == DeviceState.DISCOVERING

    @pytest.mark.asyncio
    async def test_connect_device(self, device):
        result = await device.connect()
        assert result is True
        assert device.status.state == DeviceState.ONLINE
        assert device._connected is True

    @pytest.mark.asyncio
    async def test_disconnect_device(self, device):
        await device.connect()
        result = await device.disconnect()
        assert result is True
        assert device.status.state == DeviceState.OFFLINE
        assert device._connected is False

    @pytest.mark.asyncio
    async def test_read_property(self, device):
        await device.connect()
        power = await device.read_property("power")
        assert power is False
        brightness = await device.read_property("brightness")
        assert brightness == 50

    @pytest.mark.asyncio
    async def test_read_property_not_connected(self, device):
        with pytest.raises(ConnectionError):
            await device.read_property("power")

    @pytest.mark.asyncio
    async def test_read_property_not_found(self, device):
        await device.connect()
        with pytest.raises(ValueError, match="not found"):
            await device.read_property("unknown_property")

    @pytest.mark.asyncio
    async def test_write_property(self, device):
        await device.connect()
        result = await device.write_property("power", True)
        assert result is True
        power = await device.read_property("power")
        assert power is True

    @pytest.mark.asyncio
    async def test_write_property_not_connected(self, device):
        with pytest.raises(ConnectionError):
            await device.write_property("power", True)

    @pytest.mark.asyncio
    async def test_write_property_not_found(self, device):
        await device.connect()
        with pytest.raises(ValueError, match="not found"):
            await device.write_property("unknown_property", True)

    @pytest.mark.asyncio
    async def test_execute_command(self, device):
        await device.connect()
        result = await device.execute_command("toggle")
        assert result["status"] == "success"
        assert result["power"] is True

    @pytest.mark.asyncio
    async def test_execute_command_not_connected(self, device):
        with pytest.raises(ConnectionError):
            await device.execute_command("toggle")

    @pytest.mark.asyncio
    async def test_get_all_properties(self, device):
        await device.connect()
        properties = await device.get_all_properties()
        assert "power" in properties
        assert "brightness" in properties
        assert "color" in properties

    @pytest.mark.asyncio
    async def test_set_multiple_properties(self, device):
        await device.connect()
        results = await device.set_multiple_properties({
            "power": True,
            "brightness": 75
        })
        assert results["power"] is True
        assert results["brightness"] is True

    @pytest.mark.asyncio
    async def test_set_multiple_properties_partial_failure(self, device):
        await device.connect()
        results = await device.set_multiple_properties({
            "power": True,
            "unknown": "value"
        })
        assert results["power"] is True
        assert results["unknown"] is False

    def test_to_dict(self, device):
        device_dict = device.to_dict()
        assert device_dict["device_id"] == "mock-001"
        assert device_dict["name"] == "Mock Light"
        assert device_dict["type"] == "light"
        assert "state" in device_dict
        assert "capabilities" in device_dict

    def test_repr(self, device):
        repr_str = repr(device)
        assert "MockDevice" in repr_str
        assert "mock-001" in repr_str
        assert "Mock Light" in repr_str


class TestDeviceCallbacks:
    """测试设备回调机制"""

    @pytest.fixture
    def device(self):
        info = DeviceInfo(
            device_id="callback-test-001",
            name="Callback Test Device",
            device_type=DeviceType.SWITCH
        )
        return MockDevice(info)

    @pytest.mark.asyncio
    async def test_register_callback(self, device):
        events = []

        def callback(device, event_type, data):
            events.append({"type": event_type, "data": data})

        device.register_callback(callback)
        await device.connect()

        assert len(events) > 0
        assert events[0]["type"] == "status_changed"

    @pytest.mark.asyncio
    async def test_unregister_callback(self, device):
        events = []

        def callback(device, event_type, data):
            events.append(event_type)

        device.register_callback(callback)
        device.unregister_callback(callback)
        await device.connect()

        # Callback should not be called after unregistering
        assert len(events) == 0

    @pytest.mark.asyncio
    async def test_multiple_callbacks(self, device):
        events1 = []
        events2 = []

        def callback1(device, event_type, data):
            events1.append(event_type)

        def callback2(device, event_type, data):
            events2.append(event_type)

        device.register_callback(callback1)
        device.register_callback(callback2)
        await device.connect()

        assert len(events1) > 0
        assert len(events2) > 0


class TestDeviceEdgeCases:
    """测试设备边界情况"""

    @pytest.fixture
    def device(self):
        info = DeviceInfo(
            device_id="edge-test-001",
            name="Edge Test Device",
            device_type=DeviceType.LIGHT
        )
        return MockDevice(info)

    @pytest.mark.asyncio
    async def test_double_connect(self, device):
        await device.connect()
        result = await device.connect()
        assert result is True

    @pytest.mark.asyncio
    async def test_double_disconnect(self, device):
        await device.connect()
        await device.disconnect()
        result = await device.disconnect()
        assert result is True

    @pytest.mark.asyncio
    async def test_unknown_command(self, device):
        await device.connect()
        result = await device.execute_command("unknown")
        assert result["status"] == "unknown_command"
