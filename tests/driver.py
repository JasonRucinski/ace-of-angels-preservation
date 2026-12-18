"""A synthetic-client driver for an in-process server (tests.support.Run); shared by suites."""
import select
import socket
import struct
import time

from tests.support import KEY, SyntheticClient, job_request, read_reply, request


class Driver:
    def __init__(self, test, run):
        self.test, self.run, self.clients = test, run, []
        test.addCleanup(lambda: [c.sock.close() for c in self.clients])

    def pump(self, until, timeout=10):
        deadline = time.monotonic() + timeout
        while not until():
            self.test.assertLess(time.monotonic(), deadline, "server response missing")
            ready, _, _ = select.select([c.sock for c in self.clients], [], [], 0.02)
            for client in self.clients:
                if client.sock in ready:
                    client.handle(*client.sock.recvfrom(1024))
                client.resend()

    def login(self, run=None, with_listing=False):
        run = run or self.run
        station, arena = run.address("station"), run.address("arena")
        client = SyntheticClient(KEY)
        self.clients.append(client)
        client.send(station, 10, request())
        self.pump(lambda: station[1] in client.acks)
        ack = client.acks[station[1]]
        self.test.assertEqual(struct.unpack_from("<I", ack, 6)[0], 0)
        with socket.create_connection(run.address("tcp"), timeout=3) as connection:
            connection.sendall(job_request(identity=struct.unpack_from("<I", ack, 136)[0]))
            listing = read_reply(connection)
        client.send(arena, 10, request()[:31] + ack[13:])
        self.pump(lambda: arena[1] in client.acks)
        arena_ack = client.acks[arena[1]]
        self.test.assertEqual(struct.unpack_from("<I", arena_ack, 6)[0], 0)
        client.slot = struct.unpack_from("<I", arena_ack, 2)[0] & 0xFF
        return (client, listing) if with_listing else client
