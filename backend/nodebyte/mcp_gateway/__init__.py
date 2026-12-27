"""第三方 MCP 网关：默认策略、能力开关、结果落盘。

对外只暴露三样东西：策略（policy）、能力（capabilities）、落盘（spool）。
"""

from nodebyte.mcp_gateway.capabilities import (
    CapabilityDenied,
    Capabilities,
    assert_can_create,
    resolve_capabilities,
)
from nodebyte.mcp_gateway.policy import McpDefaults, McpPolicyError
from nodebyte.mcp_gateway.spool import (
    SpoolError,
    cleanup,
    list_spooled,
    should_offload,
    spool,
    wrap_result,
)

__all__ = [
    'Capabilities',
    'CapabilityDenied',
    'McpDefaults',
    'McpPolicyError',
    'SpoolError',
    'assert_can_create',
    'cleanup',
    'list_spooled',
    'resolve_capabilities',
    'should_offload',
    'spool',
    'wrap_result',
]
