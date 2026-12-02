"""Small hook manager; each call goes through pre and post/error handling."""
from hooks.execution_hooks import ToolHooks

class HookManager(ToolHooks):
    pass
