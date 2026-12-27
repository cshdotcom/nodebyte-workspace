"""配额继承与合并模块。

对外只暴露 ``policy`` 里的解析函数，避免调用方绕过规则自己写 if。
"""

from nodebyte.quota.policy import (
    BOOLEAN_FIELDS,
    LIST_FIELDS,
    NUMERIC_FIELDS,
    SCOPES,
    Effective,
    PolicyLayer,
    known_fields,
    resolve,
    validate_user_override,
)

__all__ = [
    'BOOLEAN_FIELDS',
    'LIST_FIELDS',
    'NUMERIC_FIELDS',
    'SCOPES',
    'Effective',
    'PolicyLayer',
    'known_fields',
    'resolve',
    'validate_user_override',
]
