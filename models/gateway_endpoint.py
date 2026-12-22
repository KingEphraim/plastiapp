"""Validation for the user-configurable gateway host (`lbendpoint`).

The server posts its xKey to this host, so it must only ever be a known
gateway. Exact hostnames are matched rather than a domain suffix or pattern.
"""

DEFAULT_GATEWAY_HOSTS = frozenset({
    'x1.cardknox.com',
    'x2.cardknox.com',
    'b1.cardknox.com',
})


class InvalidGatewayEndpoint(ValueError):
    """Raised when an lbendpoint is not an allowed gateway host."""


def _normalize(host):
    return host.strip().lower() if isinstance(host, str) else None


def resolve_gateway_endpoint(value, config):
    """Return the allowed gateway host for `value`, or raise.

    An unset value falls back to config['lbendpoint']. Hosts set by the server
    operator in config ('lbendpoint' and the optional 'allowed_lbendpoints'
    list) are trusted in addition to the defaults.
    """
    default = _normalize(config['lbendpoint'])
    if value is None or _normalize(value) == '':
        return default

    allowed = DEFAULT_GATEWAY_HOSTS | {default}
    allowed |= {_normalize(h) for h in config.get('allowed_lbendpoints', [])}

    host = _normalize(value)
    if not host or host not in allowed:
        raise InvalidGatewayEndpoint('LB Endpoint is not an allowed gateway host.')
    return host
