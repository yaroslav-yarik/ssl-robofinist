"""Read physical multicast only on the field NIC; do not start a decoder."""
import os
from pathlib import Path
import runpy
import socket
import sys

root = Path(os.environ['SSL_PROJECT']) / 'PAcmaCS'
sys.path.insert(0, str(root / 'transnet'))
from common.sockets import SocketReader


def initialize(self):
    self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    self.sock.bind((self.ip, self.port))
    membership = socket.inet_aton(self.ip) + socket.inet_aton(os.environ['SSL_FIELD_INTERFACE_IP'])
    self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
    self.sock.settimeout(self.timeout)


def read(self):
    while True:
        try:
            data, sender = self.sock.recvfrom(self.msg_size)
            if self.port == 10006 and sender[0] != os.environ['SSL_REAL_VISION_SOURCE']:
                continue
            if sender[0] in ('127.0.0.1', '198.18.0.1'):
                continue
            return data
        except socket.timeout:
            continue


SocketReader.__attrs_post_init__ = initialize
SocketReader.read_package = read
os.chdir(root / 'transnet')
sys.argv = ['main.py', '--config', str(root / 'config.yml')]
runpy.run_path(str(root / 'transnet' / 'main.py'), run_name='__main__')
