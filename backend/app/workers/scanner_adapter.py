"""Command-injection & SSRF-safe Scanner Adapter (Nmap / OWASP ZAP mock & report parser)."""

import ipaddress
import re
import xml.etree.ElementTree as ET
from typing import Any

from app.core.exceptions import BadRequestError, ForbiddenError
from app.core.security import utcnow
from app.models.security_ops import AuthorizedScanScope

_DOMAIN_RE = re.compile(r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$")
_SHELL_META_RE = re.compile(r"[;&|`$<>\\!\n\r'\"\t\s]")
_SAFE_NMAP_ARGS = frozenset({"-sV", "-sT", "-T2", "-T3", "--top-ports", "100", "200", "-Pn"})

_BLOCKED_NETWORKS = (
    ipaddress.ip_network("169.254.0.0/16"),   # Cloud metadata / link-local SSRF guard
    ipaddress.ip_network("127.0.0.0/8"),      # Loopback
    ipaddress.ip_network("224.0.0.0/4"),      # Multicast
    ipaddress.ip_network("0.0.0.0/8"),        # Unspecified
)

_CRITICAL_PORTS = frozenset({23, 445, 3389, 5432, 3306, 6379, 27017})
_HIGH_PORTS = frozenset({21, 22, 8080, 8443, 9200})


def validate_scan_target(target: str) -> str:
    """Strictly validates target syntax and blocks shell metacharacters & SSRF ranges."""
    clean = target.strip()
    if not clean or _SHELL_META_RE.search(clean):
        raise BadRequestError("Target contains invalid or unsafe characters")

    try:
        net = ipaddress.ip_network(clean, strict=False)
        for blocked in _BLOCKED_NETWORKS:
            if net.overlaps(blocked):
                raise ForbiddenError(f"Target '{clean}' falls inside a blocked/SSRF network range")
        return str(net)
    except ValueError:
        if _DOMAIN_RE.match(clean):
            if clean.lower() in ("localhost", "metadata.google.internal"):
                raise ForbiddenError(f"Target domain '{clean}' is blocked")
            return clean.lower()
    raise BadRequestError(f"Invalid IP, CIDR, or domain target: '{clean}'")


def assert_target_within_scope(target: str, scope: AuthorizedScanScope) -> None:
    """Verifies scope is active, unexpired, and strictly covers the requested target."""
    now = utcnow()
    if not scope.is_active:
        raise ForbiddenError("Scan scope is not active")
    if now < scope.valid_from or now > scope.valid_until:
        raise ForbiddenError("Scan scope is outside its authorized validity window")

    validated_target = validate_scan_target(target)
    allowed_entries = [e.strip() for e in scope.target_cidr_or_domain.split(",") if e.strip()]
    excluded_entries = [e.strip() for e in (scope.exclusions or "").split(",") if e.strip()]

    for excl in excluded_entries:
        if _matches_entry(validated_target, excl):
            raise ForbiddenError(f"Target '{validated_target}' is explicitly excluded from scope")

    if not any(_matches_entry(validated_target, entry) for entry in allowed_entries):
        raise ForbiddenError(f"Target '{validated_target}' is outside authorized scope '{scope.scope_name}'")


def _matches_entry(target: str, entry: str) -> bool:
    try:
        t_net = ipaddress.ip_network(target, strict=False)
        e_net = ipaddress.ip_network(entry, strict=False)
        return t_net.subnet_of(e_net)
    except ValueError:
        t_dom = target.lower()
        e_dom = entry.lower()
        if e_dom.startswith("*."):
            return t_dom.endswith(e_dom[1:])
        return t_dom == e_dom


def build_safe_nmap_argv(target: str, requested_args: list[str] | None = None) -> list[str]:
    """Builds an argument array ONLY (never shell=True) using an explicit flag allowlist."""
    safe_target = validate_scan_target(target)
    args = requested_args or ["-sV", "-T3", "--top-ports", "100"]
    for flag in args:
        if flag not in _SAFE_NMAP_ARGS:
            raise BadRequestError(f"Disallowed Nmap argument: '{flag}'")
    return ["nmap", *args, safe_target]


def run_mock_scan(scanner_type: str, target: str) -> list[dict[str, Any]]:
    """Deterministic safe mock scanner output for demo/test environments."""
    safe_target = validate_scan_target(target)
    if scanner_type == "owasp_zap":
        return [
            {
                "event_type": "Missing Content-Security-Policy Header",
                "target": safe_target,
                "risk_level": "High",
                "recommended_action": "Add strict Content-Security-Policy header in reverse proxy.",
                "details": {"scanner": "owasp_zap", "mode": "mock", "plugin_id": "10038"},
            },
            {
                "event_type": "Outdated TLS Cipher Suite",
                "target": safe_target,
                "risk_level": "Critical",
                "recommended_action": "Disable legacy CBC/TLS 1.0-1.1 ciphers and enforce TLS 1.3.",
                "details": {"scanner": "owasp_zap", "mode": "mock", "plugin_id": "TLS-001"},
            },
        ]
    return [
        {
            "event_type": "Exposed Admin Port (8080/tcp)",
            "target": f"{safe_target}:8080",
            "risk_level": "High",
            "recommended_action": "Restrict port 8080 to internal admin VLAN or VPN.",
            "details": {"scanner": "nmap", "mode": "mock", "port": 8080, "service": "http-proxy"},
        },
        {
            "event_type": "Database Port Reachable (5432/tcp)",
            "target": f"{safe_target}:5432",
            "risk_level": "Critical",
            "recommended_action": "Block external/app-tier-bypass access to PostgreSQL; isolate in data_net.",
            "details": {"scanner": "nmap", "mode": "mock", "port": 5432, "service": "postgresql"},
        },
    ]


def score_port_risk(port: int) -> str:
    if port in _CRITICAL_PORTS:
        return "Critical"
    if port in _HIGH_PORTS:
        return "High"
    if port in (80, 443):
        return "Low"
    return "Medium"


def parse_nmap_xml_findings(xml_content: str) -> list[dict[str, Any]]:
    """Safely parses Nmap XML output (rejects DOCTYPE/ENTITY to block XXE)."""
    if "<!DOCTYPE" in xml_content.upper() or "<!ENTITY" in xml_content.upper():
        raise BadRequestError("XML DOCTYPE/ENTITY declarations are forbidden (XXE protection)")
    try:
        root = ET.fromstring(xml_content)
    except ET.ParseError as exc:
        raise BadRequestError(f"Invalid Nmap XML format: {exc}") from exc

    findings: list[dict[str, Any]] = []
    for host in root.findall("host"):
        addr_el = host.find("address")
        host_ip = addr_el.attrib.get("addr", "unknown") if addr_el is not None else "unknown"
        for port_el in host.findall("./ports/port"):
            state_el = port_el.find("state")
            if state_el is None or state_el.attrib.get("state") != "open":
                continue
            port_id = int(port_el.attrib.get("portid", "0"))
            service_el = port_el.find("service")
            svc_name = service_el.attrib.get("name", "unknown") if service_el is not None else "unknown"
            risk = score_port_risk(port_id)
            findings.append(
                {
                    "event_type": f"Open Port Detected ({port_id}/{port_el.attrib.get('protocol', 'tcp')} - {svc_name})",
                    "target": f"{host_ip}:{port_id}",
                    "risk_level": risk,
                    "recommended_action": "Verify business justification and restrict via firewall policy.",
                    "details": {"scanner": "nmap_xml_import", "port": port_id, "service": svc_name},
                }
            )
    return findings
