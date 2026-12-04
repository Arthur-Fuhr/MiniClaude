import serial

from miniclaude.serial_link import SerialLink, find_port


class FakePort:
    def __init__(self, device, vid=None):
        self.device = device
        self.vid = vid


def test_find_port_prefers_known_vids():
    ports = [FakePort("COM3", vid=0x8087), FakePort("COM7", vid=0x10C4)]
    assert find_port(ports) == "COM7"


def test_find_port_ch340():
    assert find_port([FakePort("COM9", vid=0x1A86)]) == "COM9"


def test_find_port_none():
    assert find_port([FakePort("COM3", vid=None)]) is None


class FakeSerial:
    instances = []

    def __init__(self, port, baudrate, timeout):
        self.port, self.baudrate = port, baudrate
        self.writes = []
        self.closed = False
        self.fail_next_write = False
        self.incoming = b""
        FakeSerial.instances.append(self)

    def write(self, data):
        if self.fail_next_write:
            raise serial.SerialException("unplugged")
        self.writes.append(data)

    @property
    def in_waiting(self):
        return len(self.incoming)

    def read(self, n):
        out, self.incoming = self.incoming[:n], self.incoming[n:]
        return out

    def close(self):
        self.closed = True


def test_send_survives_unplug():
    FakeSerial.instances = []
    link = SerialLink(port_finder=lambda: "COM7", opener=FakeSerial)
    assert link.send(b"a\n") is True
    FakeSerial.instances[0].fail_next_write = True
    assert link.send(b"b\n") is False
    assert FakeSerial.instances[0].closed
    assert link.send(b"c\n") is True
    assert len(FakeSerial.instances) == 2
    assert FakeSerial.instances[1].writes == [b"c\n"]
    assert FakeSerial.instances[1].baudrate == 115200


def test_send_without_device_returns_false():
    link = SerialLink(port_finder=lambda: None, opener=FakeSerial)
    assert link.send(b"a\n") is False
    assert link.connected is False


def test_open_failure_returns_false():
    def bad_opener(*a, **k):
        raise serial.SerialException("busy")
    link = SerialLink(port_finder=lambda: "COM7", opener=bad_opener)
    assert link.send(b"a\n") is False


def test_read_lines_splits_and_keeps_partial():
    FakeSerial.instances = []
    link = SerialLink(port_finder=lambda: "COM7", opener=FakeSerial)
    link.send(b"x\n")
    FakeSerial.instances[0].incoming = b'{"t":"ack"}\n{"t":"hel'
    assert link.read_lines() == [b'{"t":"ack"}']
    FakeSerial.instances[0].incoming = b'lo"}\n'
    assert link.read_lines() == [b'{"t":"hello"}']


def test_just_connected_flag():
    FakeSerial.instances = []
    link = SerialLink(port_finder=lambda: "COM7", opener=FakeSerial)
    assert link.ensure_connected() is True
    assert link.take_just_connected() is True
    assert link.take_just_connected() is False
