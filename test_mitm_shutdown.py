"""Closing the chat proxy while Riot Client is still connected must not hang."""

import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from core.mitm import RiotMitmService
from core.startup_coordinator import AppStartupCoordinator


class MitmShutdownTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        certificate = patch('core.mitm.get_localhost_server_ssl_context', return_value=None)
        certificate.start()
        self.addCleanup(certificate.stop)

    async def test_stop_with_live_chat_connection(self):
        """Plain local sockets stand in for Riot's chat server and Riot Client."""
        upstream_writers = []

        async def upstream(reader, writer):
            upstream_writers.append(writer)
            while data := await reader.read(100):
                writer.write(data)
                await writer.drain()

        riot = await asyncio.start_server(upstream, '127.0.0.1', 0)
        riot_port = riot.sockets[0].getsockname()[1]
        connect = asyncio.open_connection

        async def plain_connect(host, port, **_):
            return await connect('127.0.0.1', port)

        service = RiotMitmService(http_port=0, xmpp_port=0)
        await service.start()
        service.config_mitm.upstream_chat_host = 'chat.example.invalid'
        service.config_mitm.upstream_chat_port = riot_port
        with patch('core.XMPPMitm.asyncio.open_connection', plain_connect):
            reader, writer = await connect('127.0.0.1', service.xmpp_port)
            writer.write(b'<iq/>')
            self.assertEqual(await asyncio.wait_for(reader.read(100), 3), b'<iq/>')

        # Some Python builds drop clients themselves here; don't let that hide a hang.
        close_clients = patch.object(asyncio.base_events.Server, 'close_clients', lambda _: None, create=True)
        close_clients.start()
        self.addCleanup(close_clients.stop)
        stopping = asyncio.create_task(service.stop())
        done, _ = await asyncio.wait({stopping}, timeout=1.5)
        writer.close()
        for upstream_writer in upstream_writers:
            upstream_writer.close()
        riot.close()
        self.assertTrue(done, 'stop() hung while a chat connection was open')
        self.assertFalse(service._started)

    async def test_missing_riot_client_does_not_close_the_running_game(self):
        coordinator = AppStartupCoordinator()
        service = coordinator.mitm_service
        service.kill_game_processes = AsyncMock()
        with patch.object(type(service.riot_client_path), 'exists', return_value=False):
            self.assertFalse(await coordinator.restart_riot_client())
        service.kill_game_processes.assert_not_awaited()
        self.assertFalse(coordinator.party_detection_enabled)
        self.assertIn('not found', coordinator.last_status)


if __name__ == '__main__':
    unittest.main()
