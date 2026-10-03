import socket
import os
import struct
import time
from typing import Optional

import attr


@attr.s(auto_attribs=True, kw_only=True)
class SocketReader:
    ip: str = "224.5.23.2"
    port: int = 10020
    timeout: Optional[float] = 1.0
    sock: socket.socket = attr.ib(init=False)
    msg_size: int = attr.ib(default=65536, init=False)

    error_flag: bool = False

    def __attrs_post_init__(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((self.ip, self.port))

        mreq = struct.pack("4sl", socket.inet_aton(self.ip), socket.INADDR_ANY)
        self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)

        # Also receive local simulator/referee multicast confined to loopback.
        loopback = struct.pack("4s4s", socket.inet_aton(self.ip), socket.inet_aton("127.0.0.1"))
        try:
            self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, loopback)
        except OSError:
            pass  # Membership may already be on loopback.
        self.sock.settimeout(self.timeout)

    def read_package(self) -> bytes:
        while True:
            try:
                ans, address = self.sock.recvfrom(self.msg_size)
                source = os.environ.get("SSL_VISION_SOURCE_IP", "")
                if (os.environ.get("CTRL") == "SIM" and self.port == 10006
                        and source and address[0] not in (source, "127.0.0.1")):
                    continue
                self.error_flag = False
                return ans
            except (socket.timeout, OSError) as e:
                if not self.error_flag:
                    self.error_flag = True
                    print(f"\033[31m  err in SocketReader: {e}\033[0m")
                    print("  socket_reader info: ip ", self.ip, " port ", self.port)
                    print("\033[33m  reconecting...\033[0m\n")
                time.sleep(0.001)



@attr.s(auto_attribs=True, kw_only=True)
class SocketWriter:
    ip: str = "127.0.0.1"
    port: int = 20011
    sock: socket.socket = attr.ib(init=False)

    def __attrs_post_init__(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 32)

    def send_package(self, msg: bytes) -> None:
        self.sock.sendto(msg, (self.ip, self.port))
