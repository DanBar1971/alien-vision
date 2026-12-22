"""Patch only the pinned Frigate auth path for dedicated MCP keys.

No new listener, no auth_request bypass, no native admin token creation.
The MCP handler independently verifies the same key and exact original URI.
"""
import ast
from pathlib import Path


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected upstream auth anchor: " + old[:80])
    return source.replace(old,new,1)


def patch_auth(source):
    source=replace(source,
        '        "/config/schema.json",\n',
        '        "/config/schema.json",\n        # Independently authorized, exact MCP RPC endpoint only.\n        "/alien-vision/mcp",\n')
    source=replace(source,
        '    original_url = request.headers.get("x-original-url")\n    frigate_config = request.app.frigate_config\n',
        '''    original_url = request.headers.get("x-original-url")
    frigate_config = request.app.frigate_config

    # Dedicated MCP keys cannot authenticate any native route, including
    # settings, media, other APIs, or the updater. Never grant admin role.
    authorization = request.headers.get("authorization", "")
    if authorization.startswith("Bearer avmcp_"):
        from frigate.api import av_mcp
        if (os.environ.get("ALIEN_VISION_STANDALONE") == "1"
                and auth_config.enabled
                and av_mcp.key_authorized(authorization, original_url,
                                          request.headers.get("x-original-method"))):
            success_response.headers["remote-user"] = av_mcp.KEY_ROLE
            success_response.headers["remote-role"] = av_mcp.KEY_ROLE
            return success_response
        return fail_response
''')
    ast.parse(source)
    return source


if __name__=="__main__":
    path=Path("/opt/frigate/frigate/api/auth.py")
    path.write_text(patch_auth(path.read_text()))
