"""Says yes to BlueZ, the Bluetooth of Linux, when it asks somebody whether to pair with the base station.

Only for adapters of this computer, and only while a base station is being paired. BlueZ may do it without asking, which was not found out, and
it may ask an agent that other software has registered and that nobody sees on a server. This one answers for that one station and refuses everybody else.
"""

from contextlib import asynccontextmanager
import logging

from bleak.backends.bluezdbus.utils import get_dbus_authenticator
from dbus_fast import BusType, DBusError, Message, MessageType
from dbus_fast.aio import MessageBus
from dbus_fast.service import ServiceInterface, dbus_method

_LOGGER = logging.getLogger(__name__)
PATH = "/org/chefiq_local/agent"


class Agent(ServiceInterface):
    def __init__(self, address):
        super().__init__("org.bluez.Agent1")
        self._device = "/dev_" + address.replace(":", "_")

    def _only_ours(self, device):
        if not device.endswith(self._device):
            raise DBusError("org.bluez.Error.Rejected", "This one is not being paired")

    @dbus_method()
    def Release(self):
        pass

    @dbus_method()
    def Cancel(self):
        pass

    @dbus_method()
    def RequestAuthorization(self, device: "o"):   # noqa: F821
        self._only_ours(device)

    @dbus_method()
    def RequestConfirmation(self, device: "o", passkey: "u"):   # noqa: F821
        self._only_ours(device)

    @dbus_method()
    def AuthorizeService(self, device: "o", uuid: "s"):   # noqa: F821
        self._only_ours(device)


@asynccontextmanager
async def agreeing(address):
    """BlueZ asks the agent that was made the usual one last. If there is no BlueZ, or it wants none, it is tried without."""
    bus = MessageBus(bus_type=BusType.SYSTEM, auth=get_dbus_authenticator())

    async def tell(member, signature, *words):
        reply = await bus.call(Message(destination="org.bluez", path="/org/bluez", interface="org.bluez.AgentManager1", member=member, signature=signature, body=list(words)))
        if reply.message_type is MessageType.ERROR:
            raise DBusError(reply.error_name, str(reply.body))
    try:
        await bus.connect()
        bus.export(PATH, Agent(address))
        await tell("RegisterAgent", "os", PATH, "NoInputNoOutput")
        await tell("RequestDefaultAgent", "o", PATH)
    except (DBusError, OSError, EOFError) as err:
        _LOGGER.debug("Pairing without an agent of our own: %s", err)
    try:
        yield
    finally:
        bus.disconnect()   # with that BlueZ forgets the agent
