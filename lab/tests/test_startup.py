"""Testa o contrato do lab mesmo com provedores Compose que mascaram falhas."""

from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import Mock, call, patch

LAB = Path(__file__).resolve().parents[1]


class StartupTests(unittest.TestCase):
    def setUp(self):
        with patch.object(sys, "path", [str(LAB), *sys.path]):
            self.start = runpy.run_path(str(LAB / "lab"))["start_service"]
        self.service = {"containers": ["entrada", "app"]}
        self.compose = Mock(return_value=0)

    def test_broken_podman_session_skips_network_creation(self):
        error = "invalid internal status, try resetting the pause process"
        run = Mock(return_value=Mock(returncode=1, stderr=error))
        report = Mock()
        with patch.dict(self.start.__globals__, ENGINE="podman", fail=report,
                        subprocess=Mock(run=run)), self.assertRaises(SystemExit):
            self.start.__globals__["ensure_network"]()
        run.assert_called_once()
        self.assertIn("reinicie", report.call_args.args[0])
        self.assertIn(error, report.call_args.args[0])

    def test_rebuild_recreates_containers_after_successful_build(self):
        snapshot = Mock(side_effect=["a running", "b running", "c running", "d running"])
        with patch.dict(self.start.__globals__, compose_in=self.compose, container_snapshot=snapshot):
            self.assertTrue(self.start(self.service, rebuild=True))
        self.assertEqual(self.compose.call_args_list, [
            call(self.service, "build"),
            call(self.service, "up", "-d", "--no-build", "--force-recreate"),
        ])

    def test_failed_build_does_not_attempt_to_start(self):
        self.compose.return_value = 1
        with patch.dict(self.start.__globals__, compose_in=self.compose):
            self.assertFalse(self.start(self.service, rebuild=True))
        self.compose.assert_called_once_with(self.service, "build")

    def test_first_build_has_no_containers_to_recreate(self):
        snapshot = Mock(side_effect=["", "", "a running", "b running"])
        with patch.dict(self.start.__globals__, compose_in=self.compose, container_snapshot=snapshot):
            self.assertTrue(self.start(self.service, rebuild=True))
        self.assertEqual(self.compose.call_args, call(self.service, "up", "-d", "--no-build"))

    def test_missing_dependency_is_a_failure_even_if_compose_returns_zero(self):
        snapshot = Mock(side_effect=["a running", ""])
        with patch.dict(self.start.__globals__, compose_in=self.compose, container_snapshot=snapshot, warn=Mock()):
            self.assertFalse(self.start(self.service))

    def test_rebuild_rejects_previous_container_left_running(self):
        snapshot = Mock(side_effect=["a running", "b running", "a running"])
        with patch.dict(self.start.__globals__, compose_in=self.compose, container_snapshot=snapshot, warn=Mock()):
            self.assertFalse(self.start(self.service, rebuild=True))

    def test_gateway_switches_between_local_and_vpn(self):
        cfg = dict(port=8080, vpn_bind="10.8.0.1", vpn_port=80)
        run = Mock(return_value=0)
        state = Mock(return_value="running")
        ips = Mock(return_value={"127.0.0.1"})
        local = "127.0.0.1:8080\n127.0.0.2:8080"
        ports = Mock(side_effect=[local, local, local, "127.0.0.1:8080\n10.8.0.1:80"])
        scope = self.start.__globals__
        with patch.dict(scope, ensure_network=Mock(), sync=Mock(), settings=lambda: cfg,
                        local_ips=ips, container_state=state, out=ports,
                        run=run, warn=Mock(), ENGINE="podman", COMPOSE=["podman", "compose"]):
            state.side_effect = ["created", "running"]
            self.assertEqual(scope["start_gateway"]()["vpn_bind"], "")
            env = run.call_args.kwargs["env"]
            self.assertEqual((env["LAB_VPN_BIND"], env["LAB_VPN_PORT"]), ("127.0.0.2", "8080"))
            self.assertEqual(run.call_count, 2)
            state.side_effect = None
            run.reset_mock()
            scope["start_gateway"]()
            run.assert_not_called()
            ips.return_value.add("10.8.0.1")
            scope["start_gateway"]()
            env = run.call_args.kwargs["env"]
            self.assertEqual((env["LAB_VPN_BIND"], env["LAB_VPN_PORT"]), ("10.8.0.1", "80"))

    def test_gateway_repair_only_touches_confirmed_components(self):
        scope = self.start.__globals__
        checks = [scope["chk"]("erro", key, id=key, conserto=True)
                  for key in ("proxy-sem-resposta", "vpn-desligada", "dns-sem-resposta")]
        gateway, up, down, vpn = Mock(), Mock(), Mock(), Mock()
        with patch.dict(scope, doctor_checks=lambda: checks, start_gateway=gateway,
                        cmd_up=up, cmd_down=down, vpn_apply=vpn, say=Mock(), ok=Mock()):
            scope["cmd_consertar"](["proxy-sem-resposta", "dns-sem-resposta"])
        gateway.assert_called_once_with(force=True, force_dns=True)
        for action in (up, down, vpn):
            action.assert_not_called()

    def test_ports_require_successful_inspection(self):
        scope = self.start.__globals__
        data = Mock(side_effect=["", "{}", '{"80/tcp":[{"HostIp":"192.168.1.2","HostPort":"80"}]}'])
        with patch.dict(scope, out=data):
            self.assertIsNone(scope["exposed_ports"]("app"))
            self.assertEqual(scope["exposed_ports"]("app"), [])
            self.assertEqual(scope["exposed_ports"]("app"), ["80"])

    def test_incomplete_service(self):
        scope = self.start.__globals__
        with patch.dict(scope, container_state=Mock(side_effect=["running", "exited"])):
            self.assertEqual(scope["service_state"](dict(self.service, container="entrada")), "incomplete")

    def test_vpn_bind_failure_retries_once_on_loopback(self):
        scope = self.start.__globals__
        cfg = dict(port=8080, vpn_bind="10.8.0.1", vpn_port=80)
        state = Mock(side_effect=["created", "created", "created", "running"])
        run = Mock(side_effect=[0, 125, 0, 0])
        with patch.dict(scope, ensure_network=Mock(), sync=Mock(), settings=lambda: cfg,
                        local_ips=lambda: {"10.8.0.1"}, container_state=state,
                        out=lambda _: "127.0.0.1:8080\n127.0.0.2:8080", run=run, warn=Mock(),
                        ENGINE="podman", COMPOSE=["podman", "compose"]):
            effective = scope["start_gateway"]()
        self.assertEqual(effective["vpn_bind"], "")
        self.assertEqual(cfg["vpn_bind"], "10.8.0.1")
        self.assertEqual(run.call_args.kwargs["env"]["LAB_VPN_BIND"], "127.0.0.2")
        self.assertEqual(run.call_count, 4)

    def test_gateway_stops_if_unexpected_port_is_published(self):
        scope = self.start.__globals__
        run = Mock(return_value=0)
        with patch.dict(scope, ensure_network=Mock(), sync=Mock(), fail=Mock(),
                        settings=lambda: dict(port=8080, vpn_bind="", vpn_port=80),
                        container_state=Mock(side_effect=["created", "running"]),
                        out=lambda _: "0.0.0.0:8080", run=run, ENGINE="podman",
                        COMPOSE=["podman", "compose"]), self.assertRaises(SystemExit):
            scope["start_gateway"]()
        self.assertEqual(run.call_args.args[0], ["podman", "stop", "lab-gateway"])
